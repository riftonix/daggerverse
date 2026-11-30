"""Run the JReleaser CLI with prebuilt assets."""

import json
from typing import Annotated, Self
from uuid import uuid4

import dagger
from dagger import Doc, dag, function, object_type

DEFAULT_IMAGE_REGISTRY = "docker.io"
DEFAULT_IMAGE_REPOSITORY = "jreleaser/jreleaser-slim"
# renovate: datasource=docker depName=jreleaser/jreleaser-slim
DEFAULT_IMAGE_TAG = "v1.27.0"
WORKSPACE = "/workspace"
CONFIG = "/release-config.json"
ARTIFACTS = "/release-assets"
OUTPUT = "/release-output"
API_ALIAS = "release-api"
RELEASE_PROVIDERS = ("github", "gitlab", "gitea", "forgejo", "codeberg", "generic")


@object_type
class Jreleaser:
    """Run JReleaser for a checkout and prebuilt release files."""

    source: dagger.Directory
    image: str

    @classmethod
    def create(
        cls,
        source: Annotated[dagger.Directory, Doc("Git checkout for the release")],
        image_registry: Annotated[str, Doc("JReleaser runtime image registry")] = DEFAULT_IMAGE_REGISTRY,
        image_repository: Annotated[str, Doc("JReleaser runtime image repository")] = DEFAULT_IMAGE_REPOSITORY,
        image_tag: Annotated[str, Doc("JReleaser runtime image tag")] = DEFAULT_IMAGE_TAG,
    ) -> Self:
        """Select the checkout and image used to run JReleaser."""
        return cls(source=source, image=f"{image_registry}/{image_repository}:{image_tag}")

    @function(cache="never")
    async def make_release(
        self,
        config: Annotated[dagger.File, Doc("JReleaser JSON configuration")],
        files: Annotated[list[dagger.File], Doc("Prebuilt files with distinct names, staged under /release-assets")],
        git_token: Annotated[dagger.Secret, Doc("Token for the release provider selected in the configuration")],
        git_remote: Annotated[str, Doc("Git remote for JReleaser to inspect")] = "origin",
        api_service: Annotated[
            dagger.Service | None, Doc("Optional release provider API service bound as release-api")
        ] = None,
    ) -> None:
        """Execute a single uncached release command."""
        token_variable = _release_token_variable(await config.contents())
        container = (
            dag.container(platform=dagger.Platform("linux/amd64"))
            .from_(self.image)
            .with_directory(WORKSPACE, self.source)
            .with_mounted_file(CONFIG, config)
            .with_mounted_directory(ARTIFACTS, dag.directory().with_files(".", files), read_only=True)
            .with_workdir(WORKSPACE)
            .with_env_variable("JRELEASER_DEFAULT_GIT_REMOTE", git_remote)
            .with_env_variable("JRELEASER_ATTEMPT", uuid4().hex)
            .with_secret_variable(token_variable, git_token)
        )
        if api_service is not None:
            container = container.with_service_binding(API_ALIAS, api_service)
        command = [
            "jreleaser",
            "release",
            "--basedir",
            WORKSPACE,
            "--config-file",
            CONFIG,
            "--output-directory",
            OUTPUT,
        ]
        try:
            await container.with_exec(command).sync()
        except dagger.ExecError as error:
            diagnostic = "\n".join(part for part in (error.stdout.strip(), error.stderr.strip()) if part)
            raise RuntimeError(f"JReleaser failed:\n{diagnostic or error}") from None


def _release_token_variable(contents: str) -> str:
    try:
        config = json.loads(contents)
    except json.JSONDecodeError as error:
        raise ValueError(f"invalid JReleaser JSON configuration at line {error.lineno}, column {error.colno}") from None
    release = config.get("release") if isinstance(config, dict) else None
    providers = []
    if isinstance(release, dict):
        for name in RELEASE_PROVIDERS:
            settings = release.get(name)
            if isinstance(settings, dict) and settings.get("enabled", True):
                providers.append(name)
    if len(providers) != 1:
        raise ValueError(f"configure exactly one enabled JReleaser release provider: {', '.join(RELEASE_PROVIDERS)}")
    return f"JRELEASER_{providers[0].upper()}_TOKEN"
