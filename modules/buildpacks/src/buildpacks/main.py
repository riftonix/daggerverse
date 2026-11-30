"""Run a builder's Cloud Native Buildpacks lifecycle."""

from typing import Annotated, Self
from uuid import uuid4

import dagger
from dagger import Doc, dag, function, object_type

DEFAULT_IMAGE_REGISTRY = "docker.io"
DEFAULT_IMAGE_REPOSITORY = "paketobuildpacks/builder-jammy-base"
# renovate: datasource=docker depName=paketobuildpacks/builder-jammy-base
DEFAULT_IMAGE_TAG = "0.4.701"
# renovate: datasource=docker depName=library/registry versioning=regex:^(?<compatibility>2)\.(?<minor>\d+)\.(?<patch>\d+)$
REGISTRY_IMAGE_TAG = "2.8.3"

WORKSPACE = "/workspace"
LAYERS = "/layers"
PLATFORM = "/platform"
PLATFORM_API = "0.13"
REGISTRY_PORT = 5000
REGISTRY_ALIAS = "buildpacks-registry"


@object_type
class Buildpacks:
    """Detect and build an application image without a Dockerfile."""

    source: dagger.Directory
    image: str
    buildpacks_config: dagger.Directory | None

    @classmethod
    def create(
        cls,
        source: Annotated[dagger.Directory, Doc("Application source directory")],
        image_registry: Annotated[str, Doc("CNB builder image registry")] = DEFAULT_IMAGE_REGISTRY,
        image_repository: Annotated[str, Doc("CNB builder image repository")] = DEFAULT_IMAGE_REPOSITORY,
        image_tag: Annotated[str, Doc("CNB builder image tag")] = DEFAULT_IMAGE_TAG,
        buildpacks_config: Annotated[
            dagger.Directory | None,
            Doc("Buildpacks configuration directory with one environment file per variable"),
        ] = None,
    ) -> Self:
        """Select the application source, builder, and optional Buildpacks configuration."""
        return cls(
            source=source,
            image=f"{image_registry}/{image_repository}:{image_tag}",
            buildpacks_config=buildpacks_config,
        )

    @function
    async def detect(self) -> str:
        """Return the detector log, failing if no buildpack group matches."""
        return await _run_lifecycle(await self._builder(), "detector")

    @function
    async def build(self) -> dagger.Container:
        """Build a runnable image for explicit publication by the caller."""
        builder = await self._builder()
        # A fresh image reference prevents reuse of a creator exec that only filled an old registry.
        image_name = f"app:{uuid4().hex}"
        registry = await (
            dag.container()
            .from_(f"docker.io/library/registry:{REGISTRY_IMAGE_TAG}")
            .with_env_variable("DAGGER_BUILDPACKS_IMAGE", image_name)
            .with_exposed_port(REGISTRY_PORT)
            .as_service(use_entrypoint=True)
            .start()
        )
        try:
            endpoint = f"{REGISTRY_ALIAS}:{REGISTRY_PORT}"
            await _run_lifecycle(
                builder.with_service_binding(REGISTRY_ALIAS, registry),
                "creator",
                f"-insecure-registry={endpoint}",
                f"{endpoint}/{image_name}",
            )

            # Dagger uses HTTP for localhost and routes this pull to the bound service.
            return await (
                dag.container().from_(f"localhost:{REGISTRY_PORT}/{image_name}", registry_service=registry).sync()
            )
        finally:
            await registry.stop()

    async def _builder(self) -> dagger.Container:
        builder = dag.container().from_(self.image)
        uid = await builder.env_variable("CNB_USER_ID")
        gid = await builder.env_variable("CNB_GROUP_ID")
        if not uid or not gid:
            raise ValueError("CNB builder must set CNB_USER_ID and CNB_GROUP_ID")

        owner = f"{uid}:{gid}"
        builder = (
            builder.with_user(owner)
            .with_mounted_directory(WORKSPACE, self.source, owner=owner)
            .with_mounted_directory(LAYERS, dag.directory(), owner=owner)
            .with_workdir(WORKSPACE)
            .with_env_variable("CNB_PLATFORM_API", PLATFORM_API)
        )
        if self.buildpacks_config is not None:
            builder = builder.with_mounted_directory(
                f"{PLATFORM}/env",
                self.buildpacks_config,
                owner=owner,
                read_only=True,
            )
        return builder


async def _run_lifecycle(builder: dagger.Container, phase: str, *args: str) -> str:
    command = [f"/cnb/lifecycle/{phase}", f"-app={WORKSPACE}", f"-layers={LAYERS}", f"-platform={PLATFORM}", *args]
    try:
        return await builder.with_exec(command).combined_output()
    except dagger.ExecError as error:
        output = "\n".join(log for log in (error.stdout.strip(), error.stderr.strip()) if log)
        raise RuntimeError(f"CNB {phase} failed:\n{output or error}") from None
