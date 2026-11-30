"""Dagger workflows for Go application verification, image builds, and releases."""

from typing import Annotated, Self
from uuid import uuid4

import dagger
from dagger import Doc, dag, function, object_type

from go_ci.registry import PACKAGE_LABEL, REVISION_LABEL, find_release_image
from go_ci.release import (
    ImageDestination,
    ReleaseVersion,
    normalize_version_file,
    parse_release_version,
    validate_github_repository,
)

DEFAULT_GO_IMAGE_REGISTRY = "docker.io"
DEFAULT_GO_IMAGE_REPOSITORY = "library/golang"
# renovate: datasource=docker depName=library/golang
DEFAULT_GO_IMAGE_TAG = "1.27.4"
DEFAULT_GO_CONTAINER_USER_ID = "65532"

DEFAULT_BUILDPACKS_IMAGE_REGISTRY = "docker.io"
DEFAULT_BUILDPACKS_IMAGE_REPOSITORY = "paketobuildpacks/builder-jammy-base"
# renovate: datasource=docker depName=paketobuildpacks/builder-jammy-base
DEFAULT_BUILDPACKS_IMAGE_TAG = "0.4.701"

DEFAULT_GIT_IMAGE_REGISTRY = "docker.io"
DEFAULT_GIT_IMAGE_REPOSITORY = "alpine/git"
# renovate: datasource=docker depName=alpine/git
DEFAULT_GIT_IMAGE_TAG = "v2.54.1"
DEFAULT_GIT_CONTAINER_USER_ID = "65532"

TAG_REFSPEC = "+refs/tags/*:refs/tags/*"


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
        git_token: Annotated[dagger.Secret | None, Doc("Optional Git HTTPS token")] = None,
        git_host: Annotated[str, Doc("Git HTTPS host used for authentication")] = "github.com",
        git_username: Annotated[str, Doc("Git HTTPS username used for authentication")] = "x-access-token",
        git_remote: Annotated[str, Doc("Git remote used for release tag lookup and publication")] = "origin",
        registry_service: Annotated[
            dagger.Service | None, Doc("Optional OCI registry service for local publication")
        ] = None,
        github_repository: Annotated[str | None, Doc("GitHub release destination, currently unsupported")] = None,
        github_token: Annotated[dagger.Secret | None, Doc("GitHub Releases API token")] = None,
    ) -> str:
        """Publish a versioned application image and mark the completed release with a Git tag."""
        if github_repository is not None:
            validate_github_repository(github_repository)
            if github_token is None:
                raise ValueError("github_token is required with github_repository")
            raise ValueError("GitHub Release publication is not supported yet")
        if image_repository is None:
            raise ValueError("at least one publication destination is required: image_repository or github_repository")
        if github_token is not None:
            raise ValueError("github_repository is required with github_token")
        if bool(registry_login) != bool(registry_password):
            raise ValueError("registry_login and registry_password must be supplied together")
        if not git_remote.strip() or git_remote.startswith("-"):
            raise ValueError("git_remote must be a Git remote name")

        package = await self._go().validate_package(package=package)
        version = await self._release_version(version_file, git_tag_prefix)
        destination = ImageDestination.create(image_repository, version.image_tag)

        git = self._git(git_token, git_host, git_username)
        if not await git.has_clean_worktree():
            raise ValueError("publication requires a clean Git checkout")
        git = git.with_fetched_refs(remote=git_remote, refspecs=[TAG_REFSPEC], prune=True)
        commit = (await git.get_head_sha()).strip()
        tag_ref = f"refs/tags/{version.git_tag}"
        tag_exists = version.git_tag in await git.get_tags(pattern=version.git_tag)
        if tag_exists:
            _check_tag_commit(tag_ref, await git.ensure_ref(ref=f"{tag_ref}^{{commit}}"), commit)

        # Dagger caches tag resolution by query within a session.
        registry = dag.container().with_env_variable("DAGGER_OCI_LOOKUP_ID", uuid4().hex)
        if registry_login and registry_password is not None:
            registry = registry.with_registry_auth(
                registry_address or destination.registry_host, registry_login, registry_password
            )
        published = await find_release_image(registry, destination.ref, commit, package, registry_service)
        if published is not None and tag_exists:
            return f"skipped: image and release tag already exist\nimage: {published}\nrelease tag: {version.git_tag}"

        if published is None:
            published = await self._publish_release_image(package, commit, destination.ref, registry_service)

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
            raise RuntimeError(
                f"image published as {published}, but release tag {version.git_tag} failed:\n{_diagnostic(error)}"
            ) from None
        return f"published: {published}\nrelease tag: {version.git_tag}"

    async def _publish_release_image(self, package: str, commit: str, ref: str, service: dagger.Service | None) -> str:
        image = await self.build_image(package=package)
        image = image.with_label(REVISION_LABEL, commit).with_label(PACKAGE_LABEL, package)
        return await image.publish(ref, registry_service=service)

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
