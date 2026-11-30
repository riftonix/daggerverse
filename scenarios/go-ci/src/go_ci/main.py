"""Dagger workflows for Go application verification, image builds, and releases."""

from typing import Annotated, Self
from uuid import uuid4

import dagger
from dagger import Doc, dag, function, object_type

from go_ci.release import ReleasePlan, normalize_version_file, parse_release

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
        await go.build(package=package)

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
    async def publish_image(
        self,
        package: Annotated[str, Doc("One main package directory relative to the module root")],
        version_file: Annotated[str, Doc("Go version file path relative to source")],
        image_repository: Annotated[
            str, Doc("Fully qualified OCI image repository without a tag, digest, or URL scheme")
        ],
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
    ) -> str:
        """Publish a versioned application image and mark the completed release with a Git tag."""
        package = await self._go().validate_package(package=package)
        if bool(registry_login) != bool(registry_password):
            raise ValueError("registry_login and registry_password must be supplied together")

        plan = await self._release_plan(version_file, image_repository, git_tag_prefix)
        git = self._git(git_token, git_host, git_username)
        git = git.with_fetched_refs(remote=git_remote, refspecs=[TAG_REFSPEC], prune=True)
        # Evaluate fetch before has_tag, which treats every show-ref ExecError as a missing tag.
        await git.get_head_sha()
        if await git.has_tag(plan.git_tag):
            return f"skipped: release tag already exists\nrelease tag: {plan.git_tag}"

        image = await self.build_image(package=package)
        if registry_login is not None and registry_password is not None:
            image = image.with_registry_auth(
                registry_address or plan.registry_host,
                registry_login,
                registry_password,
            )
        published = await image.publish(plan.image_ref, registry_service=registry_service)

        try:
            await git.ensure_pushed_tag(tag=plan.git_tag, remote=git_remote)
        except Exception as error:
            raise RuntimeError(
                f"image published as {published}, but release tag {plan.git_tag} failed:\n{_diagnostic(error)}"
            ) from None
        return f"published: {published}\nrelease tag: {plan.git_tag}"

    async def _release_plan(
        self,
        version_file: str,
        image_repository: str,
        git_tag_prefix: str | None,
    ) -> ReleasePlan:
        version_file = normalize_version_file(version_file)
        try:
            contents = await self.source.file(version_file).contents()
        except dagger.QueryError as error:
            raise ValueError(f"unable to read version file {version_file!r}: {error}") from None
        return parse_release(contents, image_repository, git_tag_prefix)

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


def _diagnostic(error: Exception) -> str:
    if isinstance(error, dagger.ExecError):
        output = "\n".join(part for part in (error.stdout.strip(), error.stderr.strip()) if part)
        return output or str(error)
    return str(error)
