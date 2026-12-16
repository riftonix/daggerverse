from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import PurePosixPath

import dagger

from .cli import GitCli
from .paths import normalize_path


class Components:
    """Component discovery operations for the Git Dagger facade."""

    def __init__(self, git: GitCli) -> None:
        self.git = git

    async def get_components(self, component_roots: list[str]) -> list[str]:
        normalized_roots = [normalize_path(root) for root in component_roots]
        components: set[str] = set()

        for root in normalized_roots:
            if has_glob_meta(root):
                components.update(await self._get_matching_directories(root))
            elif await self._is_directory(root):
                components.add(root)

        return sorted(components)

    async def get_changed_components(
        self,
        base_ref: str,
        head_ref: str,
        component_roots: list[str],
        shared_paths: list[str] | None,
        single_component: bool | None,
        component_files: list[str] | None = None,
    ) -> list[str]:
        normalized_component_files = normalize_component_files(component_files)
        changed_files = await self._get_changed_files(base_ref=base_ref, head_ref=head_ref)
        normalized_shared_paths = [normalize_path(path) for path in shared_paths or []]

        if single_component:
            if any(
                path_matches_root(path, shared_path)
                for path in changed_files
                for shared_path in normalized_shared_paths
            ):
                return ["."]

            matching_roots = [normalize_path(root) for root in component_roots]
            for path in changed_files:
                if not any(path_matches_root(path, root) for root in matching_roots):
                    continue
                if not normalized_component_files or path_matches_component_files(
                    path=path,
                    component=".",
                    component_files=normalized_component_files,
                ):
                    return ["."]
            return []

        components = await self.get_components(component_roots=component_roots)
        if not components:
            return []

        if any(
            path_matches_root(path, shared_path) for path in changed_files for shared_path in normalized_shared_paths
        ):
            return components

        if not normalized_component_files:
            changed_components = {
                component
                for component in components
                if any(path_matches_root(path, component) for path in changed_files)
            }
            return sorted(changed_components)

        changed_components = {
            component
            for component in components
            if any(
                path_matches_component_files(
                    path=path,
                    component=component,
                    component_files=normalized_component_files,
                )
                for path in changed_files
            )
        }
        return sorted(changed_components)

    async def _get_matching_directories(self, pattern: str) -> list[str]:
        output = await self.git.container().with_exec(["git", "ls-files", "-z", "--", pattern]).stdout()
        files = [path for path in output.split("\0") if path]
        return sorted(
            {matching_component_root(path, pattern) for path in files if matching_component_root(path, pattern)}
        )

    async def _is_directory(self, path: str) -> bool:
        if path == ".":
            return True

        cmd = ["sh", "-c", 'test -d "$1"', "is-directory", path]
        try:
            await self.git.container().with_exec(cmd).sync()
            return True
        except dagger.ExecError:
            return False

    async def _get_changed_files(self, base_ref: str, head_ref: str) -> list[str]:
        # Report a move as a deletion and an addition so both components are selected.
        cmd = ["git", "diff", "--name-only", "-z", "--no-renames", base_ref, head_ref, "--"]
        output = await self.git.container().with_exec(cmd).stdout()
        return [path for path in output.split("\0") if path]


def has_glob_meta(pattern: str) -> bool:
    return any(char in pattern for char in "*?[")


def matching_component_root(path: str, pattern: str) -> str | None:
    pattern_parts = normalize_path(pattern).split("/")
    path_parts = normalize_path(path).split("/")

    if len(path_parts) < len(pattern_parts):
        return None

    for pattern_part, path_part in zip(pattern_parts, path_parts, strict=False):
        if has_glob_meta(pattern_part):
            if not fnmatchcase(path_part, pattern_part):
                return None
            continue
        if path_part != pattern_part:
            return None

    return "/".join(path_parts[: len(pattern_parts)])


def path_matches_root(path: str, root: str) -> bool:
    normalized_path = normalize_path(path)
    normalized_root = normalize_path(root)
    if normalized_root == ".":
        return True
    return normalized_path == normalized_root or normalized_path.startswith(f"{normalized_root}/")


def normalize_component_files(component_files: list[str] | None) -> list[str]:
    if not component_files:
        return []
    return [validate_component_file_pattern(pattern) for pattern in component_files]


def validate_component_file_pattern(pattern: str) -> str:
    if "\0" in pattern:
        raise ValueError(f"component_files entry must not contain NUL bytes: {pattern!r}")
    if not pattern or not pattern.strip():
        raise ValueError("component_files entry must not be empty")
    if pattern.startswith("/"):
        raise ValueError(f"component_files entry must be relative (no leading '/'): {pattern!r}")
    if pattern.endswith("/"):
        raise ValueError(f"component_files entry must not have a trailing '/': {pattern!r}")
    if "//" in pattern:
        raise ValueError(f"component_files entry must not contain empty path segments ('//'): {pattern!r}")

    normalized = pattern
    while normalized.startswith("./"):
        normalized = normalized.removeprefix("./")

    if not normalized or not normalized.strip():
        raise ValueError(f"component_files entry must not be empty: {pattern!r}")
    if normalized == ".":
        raise ValueError(f"component_files entry must not be '.': {pattern!r}")

    segments = normalized.split("/")
    if any(segment == "" for segment in segments):
        raise ValueError(f"component_files entry must not contain empty path segments: {pattern!r}")
    if any(segment == ".." for segment in segments):
        raise ValueError(f"component_files entry must not contain '..' segments: {pattern!r}")

    return normalized


def component_relative_path(path: str, component: str) -> str | None:
    normalized_path = normalize_path(path)
    normalized_component = normalize_path(component)
    if normalized_path == ".":
        return None
    if normalized_component == ".":
        return normalized_path
    prefix = f"{normalized_component}/"
    if not normalized_path.startswith(prefix):
        return None
    relative_path = normalized_path.removeprefix(prefix)
    return relative_path or None


def path_matches_component_files(path: str, component: str, component_files: list[str]) -> bool:
    relative_path = component_relative_path(path=path, component=component)
    if relative_path is None:
        return False
    posix_path = PurePosixPath(relative_path)
    return any(posix_path.full_match(pattern) for pattern in component_files)
