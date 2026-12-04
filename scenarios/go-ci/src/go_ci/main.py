"""Dagger workflows for Go application verification, image builds, and releases."""

from typing import Annotated, Self
from urllib.parse import quote
from uuid import uuid4

import dagger
from dagger import Doc, dag, function, object_type

from go_ci.github import release_config
from go_ci.registry import PACKAGE_LABEL, REVISION_LABEL, find_release_image
from go_ci.release import (
    ImageDestination,
    ReleaseVersion,
    github_repository_from_remote,
    normalize_version_file,
    parse_release_version,
)

DEFAULT_GO_IMAGE_REGISTRY = "docker.io"
DEFAULT_GO_IMAGE_REPOSITORY = "library/golang"
# renovate: datasource=docker depName=library/golang
DEFAULT_GO_IMAGE_TAG = "1.27.4"
DEFAULT_GO_CONTAINER_USER_ID = "65532"

DEFAULT_BUILDPACKS_IMAGE_REGISTRY = "docker.io"
DEFAULT_BUILDPACKS_IMAGE_REPOSITORY = "paketobuildpacks/builder-jammy-base"
# renovate: datasource=docker depName=paketobuildpacks/builder-jammy-base
DEFAULT_BUILDPACKS_IMAGE_TAG = "0.4.702"

DEFAULT_GIT_IMAGE_REGISTRY = "docker.io"
DEFAULT_GIT_IMAGE_REPOSITORY = "alpine/git"
# renovate: datasource=docker depName=alpine/git
DEFAULT_GIT_IMAGE_TAG = "v2.54.1"
DEFAULT_GIT_CONTAINER_USER_ID = "65532"

DEFAULT_JRELEASER_IMAGE_REGISTRY = "docker.io"
DEFAULT_JRELEASER_IMAGE_REPOSITORY = "jreleaser/jreleaser-slim"
# renovate: datasource=docker depName=jreleaser/jreleaser-slim
DEFAULT_JRELEASER_IMAGE_TAG = "v1.27.0"

TAG_REFSPEC = "+refs/tags/*:refs/tags/*"
BINARY_TARGETS = ("linux/amd64", "linux/arm64")


@object_type
class GoCi:
    """Verify a Go application, build its image, and publish versioned releases."""

    source: dagger.Directory
    go_image_registry: str
    go_image_repository: str
    go_image_tag: str
    go_container_user_id: str
    buildpacks_image_registry: str
    buildpacks_image_repository: str
    buildpacks_image_tag: str
    git_image_registry: str
    git_image_repository: str
    git_image_tag: str
    git_container_user_id: str
    jreleaser_image_registry: str
    jreleaser_image_repository: str
    jreleaser_image_tag: str

    @classmethod
    def create(
        cls,
        source: Annotated[dagger.Directory, Doc("Source directory containing the root go.mod")],
        go_image_registry: Annotated[str, Doc("Go runtime image registry")] = DEFAULT_GO_IMAGE_REGISTRY,
        go_image_repository: Annotated[str, Doc("Go runtime image repository")] = DEFAULT_GO_IMAGE_REPOSITORY,
        go_image_tag: Annotated[str, Doc("Go runtime image tag")] = DEFAULT_GO_IMAGE_TAG,
        go_container_user_id: Annotated[str, Doc("Numeric UID for Go commands")] = DEFAULT_GO_CONTAINER_USER_ID,
        buildpacks_image_registry: Annotated[
            str, Doc("CNB builder image registry")
        ] = DEFAULT_BUILDPACKS_IMAGE_REGISTRY,
        buildpacks_image_repository: Annotated[
            str, Doc("CNB builder image repository")
        ] = DEFAULT_BUILDPACKS_IMAGE_REPOSITORY,
        buildpacks_image_tag: Annotated[str, Doc("CNB builder image tag")] = DEFAULT_BUILDPACKS_IMAGE_TAG,
        git_image_registry: Annotated[str, Doc("Git image registry for release tagging")] = DEFAULT_GIT_IMAGE_REGISTRY,
        git_image_repository: Annotated[
            str, Doc("Git image repository for release tagging")
        ] = DEFAULT_GIT_IMAGE_REPOSITORY,
        git_image_tag: Annotated[str, Doc("Git image tag for release tagging")] = DEFAULT_GIT_IMAGE_TAG,
        git_container_user_id: Annotated[
            str, Doc("Numeric UID for Git release operations")
        ] = DEFAULT_GIT_CONTAINER_USER_ID,
        jreleaser_image_registry: Annotated[
            str, Doc("JReleaser runtime image registry")
        ] = DEFAULT_JRELEASER_IMAGE_REGISTRY,
        jreleaser_image_repository: Annotated[
            str, Doc("JReleaser runtime image repository")
        ] = DEFAULT_JRELEASER_IMAGE_REPOSITORY,
        jreleaser_image_tag: Annotated[str, Doc("JReleaser runtime image tag")] = DEFAULT_JRELEASER_IMAGE_TAG,
    ) -> Self:
        """Select the source, tool runtimes, execution users, and CNB builder."""
        return cls(
            source=source,
            go_image_registry=go_image_registry,
            go_image_repository=go_image_repository,
            go_image_tag=go_image_tag,
            go_container_user_id=go_container_user_id,
            buildpacks_image_registry=buildpacks_image_registry,
            buildpacks_image_repository=buildpacks_image_repository,
            buildpacks_image_tag=buildpacks_image_tag,
            git_image_registry=git_image_registry,
            git_image_repository=git_image_repository,
            git_image_tag=git_image_tag,
            git_container_user_id=git_container_user_id,
            jreleaser_image_registry=jreleaser_image_registry,
            jreleaser_image_repository=jreleaser_image_repository,
            jreleaser_image_tag=jreleaser_image_tag,
        )

    @function
    async def verify_app(
        self,
        package: Annotated[str, Doc("One main package directory relative to the module root")],
    ) -> str:
        """Check formatting, test the root module, and compile an application without exporting it."""
        go = self._go()
        package = await go.validate_package(package=package)
        await go.check_format()
        await go.test()
        await go.build(package=package).sync()

        image = f"{self.go_image_registry}/{self.go_image_repository}:{self.go_image_tag}"
        return f"Verified {package} using {image}: gofmt, go test ./..., go build passed."

    @function
    async def build_image(
        self,
        package: Annotated[str, Doc("One main package directory relative to the module root")],
    ) -> dagger.Container:
        """Build the selected application into a runnable image without publishing it."""
        package = await self._go().validate_package(package=package)
        buildpacks_config = dag.directory().with_new_file("BP_GO_TARGETS", package)
        return await (
            dag.buildpacks(
                source=self.source.without_directory(".git"),
                image_registry=self.buildpacks_image_registry,
                image_repository=self.buildpacks_image_repository,
                image_tag=self.buildpacks_image_tag,
                buildpacks_config=buildpacks_config,
            )
            .build()
            .sync()
        )

    @function(cache="never")
    async def publish(
        self,
        package: Annotated[str, Doc("One main package directory relative to the module root")],
        version_file: Annotated[str, Doc("Go version file path relative to source")],
        image_repository: Annotated[
            str | None, Doc("Fully qualified OCI image repository without a tag, digest, or URL scheme")
        ] = None,
        git_tag_prefix: Annotated[str | None, Doc("Optional prefix for the Git release tag")] = None,
        registry_login: Annotated[str | None, Doc("Optional OCI registry username")] = None,
        registry_password: Annotated[dagger.Secret | None, Doc("Optional OCI registry password or token")] = None,
        registry_address: Annotated[
            str | None, Doc("Optional registry authentication address; defaults to the image registry host")
        ] = None,
        git_token: Annotated[dagger.Secret | None, Doc("Git HTTPS token, also required for GitHub Releases")] = None,
        git_host: Annotated[str, Doc("Git HTTPS host used for authentication")] = "github.com",
        git_username: Annotated[str, Doc("Git HTTPS username used for authentication")] = "x-access-token",
        git_remote: Annotated[str, Doc("Git remote used for release tag lookup and publication")] = "origin",
        registry_service: Annotated[
            dagger.Service | None, Doc("Optional OCI registry service for local publication")
        ] = None,
        git_system: Annotated[
            str | None, Doc("Set to github to publish binaries to the selected Git remote's repository")
        ] = None,
        make_latest: Annotated[bool, Doc("Also publish a newly built image as latest")] = False,
    ) -> str:
        """Publish a versioned image, Linux binaries in GitHub Releases, or both."""
        if git_system is not None and git_system != "github":
            raise ValueError(f"unsupported git_system {git_system!r}; expected github")
        if git_system == "github" and git_token is None:
            raise ValueError("git_token is required with git_system=github")
        if make_latest and image_repository is None:
            raise ValueError("make_latest requires image_repository")
        if image_repository is None and git_system is None:
            raise ValueError("at least one publication destination is required: image_repository or git_system=github")
        if bool(registry_login) != bool(registry_password):
            raise ValueError("registry_login and registry_password must be supplied together")
        if not git_remote.strip() or git_remote.startswith("-"):
            raise ValueError("git_remote must be a Git remote name")

        version = await self._release_version(version_file, git_tag_prefix)
        destination = (
            ImageDestination.create(image_repository, version.image_tag) if image_repository is not None else None
        )

        git = self._git(git_token, git_host, git_username)
        if not await git.has_clean_worktree():
            raise ValueError("publication requires a clean Git checkout")
        github_repository = None
        if git_system == "github":
            github_repository = github_repository_from_remote(git_remote, await git.get_remote_url(remote=git_remote))
            push_urls = (
                await git.container()
                .with_exec(["git", "remote", "get-url", "--push", "--all", "--", git_remote])
                .stdout()
            )
            for url in push_urls.splitlines():
                push_repository = github_repository_from_remote(git_remote, url)
                if push_repository.lower() != github_repository.lower():
                    raise ValueError(
                        f"Git remote {git_remote!r} fetch and push URLs must point to the same GitHub repository"
                    )
        git = git.with_fetched_refs(remote=git_remote, refspecs=[TAG_REFSPEC], prune=True)
        commit = (await git.get_head_sha()).strip()
        tag_ref = f"refs/tags/{version.git_tag}"
        tag_exists = version.git_tag in await git.get_tags(pattern=version.git_tag)
        if tag_exists:
            _check_tag_commit(tag_ref, await git.ensure_ref(ref=f"{tag_ref}^{{commit}}"), commit)

        published = None
        if destination is not None:
            package = await self._go().validate_package(package=package)
            # Dagger caches tag resolution by query within a session.
            registry = dag.container().with_env_variable("DAGGER_OCI_LOOKUP_ID", uuid4().hex)
            if registry_login and registry_password is not None:
                registry = registry.with_registry_auth(
                    registry_address or destination.registry_host, registry_login, registry_password
                )
            published = await find_release_image(registry, destination.ref, commit, package, registry_service)
            if published is not None and tag_exists and github_repository is None:
                return (
                    f"skipped: image and release tag already exist\nimage: {published}\nrelease tag: {version.git_tag}"
                )

        files: dict[str, dagger.File] = {}
        config = None
        if github_repository is not None:
            files = await self._build_release_binaries(package)
            branch = (await git.get_default_branch(remote=git_remote)).strip()
            if not branch:
                raise ValueError(f"Git remote {git_remote!r} has no default branch for JReleaser")
            config = release_config(github_repository, version, branch, list(files))

        if destination is not None and published is None:
            published = await self._publish_release_image(
                package, commit, destination.ref, registry_service, make_latest
            )

        try:
            if not tag_exists:
                git = git.create_tag(tag=version.git_tag).push_tag(tag=tag_ref, remote=git_remote)
            # Read the push result in the same snapshot, including for a filesystem remote.
            output = await (
                git.container()
                .with_env_variable("DAGGER_TAG_LOOKUP_ID", uuid4().hex)
                .with_exec(["git", "ls-remote", "--tags", "--", git_remote, tag_ref, f"{tag_ref}^{{}}"])
                .stdout()
            )
            refs = {ref: sha for sha, ref in (line.split("\t", 1) for line in output.splitlines())}
            _check_tag_commit(tag_ref, refs.get(f"{tag_ref}^{{}}", refs.get(tag_ref)), commit)
        except (dagger.QueryError, ValueError) as error:
            prefix = f"image published as {published}, but " if published is not None else ""
            raise RuntimeError(f"{prefix}release tag {version.git_tag} failed:\n{_diagnostic(error)}") from None

        summary = [f"published: {published}"] if published is not None else []
        summary.append(f"release tag: {version.git_tag}")
        if github_repository is not None and git_token is not None and config is not None:
            url = f"https://github.com/{github_repository}/releases/tag/{quote(version.git_tag, safe='/')}"
            try:
                await dag.jreleaser(
                    source=self.source,
                    image_registry=self.jreleaser_image_registry,
                    image_repository=self.jreleaser_image_repository,
                    image_tag=self.jreleaser_image_tag,
                ).make_release(
                    config=config,
                    files=list(files.values()),
                    git_token=git_token,
                    git_remote=git_remote,
                )
            except dagger.QueryError as error:
                details = "\n".join(summary)
                raise RuntimeError(
                    f"GitHub Release publication failed for {url}:\n{_diagnostic(error)}\n{details}"
                ) from None
            summary.append(f"GitHub Release: {url}")
        return "\n".join(summary)

    async def _build_release_binaries(self, package: str) -> dict[str, dagger.File]:
        go = self._go()
        files: dict[str, dagger.File] = {}
        name = None
        for platform in BINARY_TARGETS:
            try:
                if name is None:
                    package = await go.validate_package(package=package, target_platform=platform)
                    name = (await go.module_path() if package == "." else package).rsplit("/", 1)[-1]
                filename = f"{name}-{platform.replace('/', '-')}"
                binary = await go.build(package=package, target_platform=platform).with_name(filename).sync()
            except dagger.QueryError as error:
                raise ValueError(f"binary build for {platform} failed:\n{_diagnostic(error)}") from None
            files[filename] = binary
        return files

    async def _publish_release_image(
        self, package: str, commit: str, ref: str, service: dagger.Service | None, make_latest: bool
    ) -> str:
        image = await self.build_image(package=package)
        image = image.with_label(REVISION_LABEL, commit).with_label(PACKAGE_LABEL, package)
        published = await image.publish(ref, registry_service=service)
        if make_latest:
            latest = f"{ref.rsplit(':', 1)[0]}:latest"
            try:
                await image.publish(latest, registry_service=service)
            except dagger.QueryError as error:
                raise RuntimeError(
                    f"image published as {published}, but publication to {latest} failed:\n{_diagnostic(error)}"
                ) from None
        return published

    async def _release_version(self, version_file: str, git_tag_prefix: str | None) -> ReleaseVersion:
        version_file = normalize_version_file(version_file)
        try:
            contents = await self.source.file(version_file).contents()
        except dagger.QueryError as error:
            raise ValueError(f"unable to read version file {version_file!r}: {error}") from None
        return parse_release_version(contents, git_tag_prefix)

    def _git(self, token: dagger.Secret | None, host: str, username: str):
        # Use a fresh Git snapshot so Dagger also re-executes the remote fetch.
        git = dag.git(
            source=self.source.with_new_file(".git/dagger-release-attempt", uuid4().hex),
            image_registry=self.git_image_registry,
            image_repository=self.git_image_repository,
            image_tag=self.git_image_tag,
            container_user_id=self.git_container_user_id,
        )
        if token is not None:
            git = git.with_https_token_auth(host=host, token=token, username=username)
        return git

    def _go(self):
        return dag.go(
            source=self.source,
            image_registry=self.go_image_registry,
            image_repository=self.go_image_repository,
            image_tag=self.go_image_tag,
            container_user_id=self.go_container_user_id,
        )


def _check_tag_commit(ref: str, actual: str | None, expected: str) -> None:
    if actual is None:
        raise ValueError(f"release tag {ref} is missing from the Git remote")
    if actual != expected:
        raise ValueError(f"release tag {ref} points to {actual}, expected commit {expected}")


def _diagnostic(error: Exception) -> str:
    if isinstance(error, dagger.ExecError):
        output = "\n".join(part for part in (error.stdout.strip(), error.stderr.strip()) if part)
        return output or str(error)
    return str(error)
