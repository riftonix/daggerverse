"""Parse and validate versioned Go release inputs."""

import posixpath
import re
from dataclasses import dataclass

_VERSION_DECLARATION = re.compile(
    r'^const[ \t]+Current[ \t]*=[ \t]*"([^"\r\n]*)"[ \t]*$',
    re.MULTILINE,
)
_SEMVER = re.compile(
    r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?"
)
_OCI_TAG = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")
_REPOSITORY_HOST = re.compile(r"(?:localhost|[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)(?::[0-9]+)?")
_REPOSITORY_COMPONENT = re.compile(r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*")
_GITHUB_REPOSITORY = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+")
_GITHUB_REMOTE = re.compile(
    r"(?:https://github\.com(?::443)?/|ssh://git@github\.com(?::22)?/|git@github\.com:)([^/?#]+/[^/?#]+)/?",
    re.IGNORECASE,
)
_GIT_REF_FORBIDDEN = re.compile(r"[\x00-\x20\x7f~^:?*\[\\]")


@dataclass(frozen=True)
class ReleaseVersion:
    """Tags for the OCI image and Git release."""

    image_tag: str
    git_tag: str


@dataclass(frozen=True)
class ImageDestination:
    """Versioned image reference and its registry host."""

    ref: str
    registry_host: str

    @classmethod
    def create(cls, repository: str, tag: str) -> "ImageDestination":
        if not _OCI_TAG.fullmatch(tag):
            raise ValueError(f"version {tag!r} cannot be represented as an OCI tag without changing it")
        host = _parse_image_repository(repository)
        if host in ("docker.io", "index.docker.io"):
            host = "docker.io"
            path = repository.split("/", 1)[1]
            if "/" not in path:
                path = f"library/{path}"
            repository = f"{host}/{path}"
        return cls(ref=f"{repository}:{tag}", registry_host=host)


def validate_github_repository(repository: str) -> None:
    if not _GITHUB_REPOSITORY.fullmatch(repository) or repository.rsplit("/", 1)[1] in (".", ".."):
        raise ValueError(f"invalid github_repository {repository!r}; expected owner/repo")


def check_github_remote(repository: str, remote: str, url: str) -> None:
    """Ensure the Git destination and GitHub release refer to the same repository."""
    match = _GITHUB_REMOTE.fullmatch(url.strip())
    if match is None or match[1].lower() not in (repository.lower(), f"{repository.lower()}.git"):
        raise ValueError(f"Git remote {remote!r} does not match github_repository {repository!r}")


def normalize_version_file(version_file: str) -> str:
    """Return a safe file path relative to the source root."""
    normalized = posixpath.normpath(version_file)
    if (
        not version_file.strip()
        or version_file.startswith("/")
        or normalized in (".", "..")
        or normalized.startswith("../")
        or "\0" in version_file
    ):
        raise ValueError(f"invalid version_file {version_file!r}; expected a file path relative to source")
    return normalized


def parse_release_version(contents: str, git_tag_prefix: str | None) -> ReleaseVersion:
    """Derive release tags from a Go version declaration."""
    declarations = list(_VERSION_DECLARATION.finditer(contents))
    if len(declarations) != 1:
        raise ValueError(
            'version file must contain exactly one standalone top-level declaration: const Current = "..."'
        )

    version = declarations[0].group(1)
    if not _SEMVER.fullmatch(version):
        raise ValueError(f"invalid version {version!r}; expected unprefixed SemVer")

    git_tag = f"v{version}"
    if git_tag_prefix:
        git_tag = f"{git_tag_prefix}/{git_tag}"
    _validate_git_tag(git_tag)
    return ReleaseVersion(image_tag=version, git_tag=git_tag)


def _parse_image_repository(image_repository: str) -> str:
    if (
        not image_repository
        or image_repository != image_repository.strip()
        or "://" in image_repository
        or "@" in image_repository
        or any(character.isspace() for character in image_repository)
    ):
        raise ValueError(
            f"invalid image_repository {image_repository!r}; expected a fully qualified repository without a tag or digest"
        )

    parts = image_repository.split("/")
    if len(parts) < 2 or any(not part for part in parts):
        raise ValueError(f"invalid image_repository {image_repository!r}; expected registry host and repository path")

    host = parts[0]
    hostname = host.split(":", 1)[0]
    if not _REPOSITORY_HOST.fullmatch(host) or (hostname != "localhost" and "." not in hostname and ":" not in host):
        raise ValueError(f"invalid image_repository {image_repository!r}; registry host must be fully qualified")

    if len(image_repository) > 255 or any(not _REPOSITORY_COMPONENT.fullmatch(part) for part in parts[1:]):
        raise ValueError(
            f"invalid image_repository {image_repository!r}; expected a lowercase repository without a tag or digest"
        )
    return host


def _validate_git_tag(git_tag: str) -> None:
    components = git_tag.split("/")
    invalid = (
        not git_tag
        or git_tag == "@"
        or git_tag.startswith(("/", "-"))
        or git_tag.endswith(("/", "."))
        or ".." in git_tag
        or "@{" in git_tag
        or _GIT_REF_FORBIDDEN.search(git_tag) is not None
        or any(not component or component.startswith(".") or component.endswith(".lock") for component in components)
    )
    if invalid:
        raise ValueError(f"invalid Git release tag {git_tag!r}")
