"""Resolve the OCI image associated with a release."""

import re

import dagger

REVISION_LABEL = "org.opencontainers.image.revision"
PACKAGE_LABEL = "io.riftonix.daggerverse.go-ci.package"


async def find_release_image(
    registry: dagger.Container,
    ref: str,
    commit: str,
    package: str,
    service: dagger.Service | None,
) -> str | None:
    image = registry.from_(ref, registry_service=service)
    try:
        resolved = await image.image_ref()
    except dagger.QueryError as error:
        # Dagger 0.21.11 reports a missing tag as containerd's exact ref-specific 404.
        escaped_ref = re.escape(ref)
        not_found = (
            rf'failed to resolve image "{escaped_ref}" \(platform: "[^"]+"\): {escaped_ref}: not found'
            r"(?: \[traceparent:[0-9a-f-]+\])?"
        )
        if re.fullmatch(not_found, error.error.message):
            return None
        raise

    revision = await image.label(REVISION_LABEL)
    built_package = await image.label(PACKAGE_LABEL)
    if (revision, built_package) != (commit, package):
        raise ValueError(
            f"image {resolved} conflicts with this release: expected revision {commit} and package {package!r}, "
            f"found revision {revision!r} and package {built_package!r}"
        )
    return resolved
