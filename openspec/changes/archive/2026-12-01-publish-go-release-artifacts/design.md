# Publish Go Release Artifacts Design

## Glossary and References

### References

- [Buildpacks image release design](../2026-11-30-add-buildpacks-app-images/design.md)
- [JReleaser Docker images](https://jreleaser.org/guide/latest/tools/jreleaser-docker.html)
- [JReleaser GitHub release configuration](https://jreleaser.org/guide/latest/reference/release/github.html)
- [JReleaser checksum configuration](https://jreleaser.org/guide/latest/reference/checksum.html)

## Context

In `go-ci` `v0.3.0`, `go.build` returns an evaluated binary file, and `verify-app` discards the file. Image publication checks both the remote Git tag and the versioned image, then builds and pushes an image only if it is missing. `modules/buildpacks.build` exports to a temporary registry and imports the result as a Dagger container. The scenario adds release labels and pushes that container with Dagger. The GitHub destination arguments exist, but GitHub publication is not implemented.

## Goals / Non-Goals

### Goals

- Keep the scenario responsible for version selection, publication order, and recovery. Reuse the existing Buildpacks image build and Go executable build.

### Non-Goals

- Change the default platform, CGO, or linker settings of `go.build` when no target is specified, or change `verify-app` or the OCI image platform. Keep the release target list internal to `go-ci` for this change.

## Architecture and Component Boundaries

`modules/go.build` returns the compiled `dagger.File`. `modules/buildpacks` constructs a runnable `dagger.Container`, which `go-ci` publishes with Dagger's native registry operations. The Git module remains responsible for inspecting refs and pushing tags. `go-ci` supplies the selected package and release identity and coordinates the destinations. `modules/jreleaser` runs the CLI for GitHub publication and leaves compilation to the Go module.

## Component Changes

### Go CI scenario

Build the image once through `build-image` and add the release labels before publication. Apply registry credentials with `Container.with_registry_auth` when supplied. If `make_latest` is enabled, publish the same container again after the versioned push succeeds. For Kelm `0.2.1`, the push sequence is:

```python
await image.publish("ghcr.io/riftonix/kelm:0.2.1")
if make_latest:
    await image.publish("ghcr.io/riftonix/kelm:latest")
```

Derive both references from the normalized repository at runtime and pass the same `registry_service` to both calls when supplied. Keep the versioned reference returned by the first call for the release result and diagnostics.

### Go module

Add optional `target_platform` to `go.build`. For `linux/amd64` or `linux/arm64`, pass `GOOS=linux`, the corresponding `GOARCH`, and `CGO_ENABLED=0` to both package validation and compilation on the existing Go runtime. This does not run the target executable or require emulation to cross-compile it. Keep the existing environment when the target is omitted.

For a GitHub Release, `go-ci` calls `go.build` once per target in its fixed list: `linux/amd64` and `linux/arm64`. Use the last segment of the normalized package directory as the binary name, or the last segment of the module path in `go.mod` for the root package. Append `-linux-amd64` or `-linux-arm64` as applicable. Report the target if compilation fails.

### JReleaser module

Accept the Git checkout as `source` in the module constructor. Select the runtime image through `image_registry`, `image_repository`, and `image_tag` constructor parameters, using Renovate-managed defaults for `docker.io/jreleaser/jreleaser-slim:v1.27.0`. `go-ci` forwards its checkout and the corresponding `jreleaser_image_*` parameters. Expose one uncached `make_release` operation accepting `files: list[dagger.File]`, a JSON configuration file, and `git_token` as a Dagger secret. Mount the checkout and configuration in an isolated workspace and mount the files under their supplied names in a documented artifact directory. Run `jreleaser release` once on `linux/amd64`. The CLI packages existing binaries without executing them, so its runtime platform is independent of the binary targets. Read the enabled provider from the JSON `release` section and inject the token only as that provider's secret variable, such as `JRELEASER_GITHUB_TOKEN`. Surface the CLI diagnostic on failure. `go-ci` prepares the GitHub release configuration and passes `github_token` as the module's `git_token`.

## Technical Contracts

### APIs

`go-ci.publish` requires `package`, `version_file`, and at least one of `image_repository` or `github_repository`. Keep the existing image, registry, and Git parameters, including `git_tag_prefix`. Add `make_latest` as a boolean defaulting to `false` and require an OCI destination when it is enabled. For a GitHub release, verify the selected Git remote resolves to `github_repository` in `owner/repo` form, accepting equivalent HTTPS and SSH remote forms. GitHub API credentials are independent of Git push and OCI credentials; a CI workflow with suitable permissions can supply the same token explicitly to multiple parameters.

Return a text summary with the Git tag, the image reference including digest if selected, and the GitHub Release URL if selected. Include available references in partial failure diagnostics, together with the failed step. Keep secret values out of buildpack and Go build inputs and out of output.

### External Integrations

Configure JReleaser with the selected GitHub repository, the derived version and exact `release.github.tagName`, `release.github.skipTag: true`, and both prebuilt binaries under `files.artifacts`. Include one generated SHA-256 checksum list for both binaries; use the default JReleaser output format. Enable `release.github.update` for `ASSETS` and keep `overwrite` disabled so the existing release is updated in place. Disable snapshot detection so versions ending in `-SNAPSHOT` still use their derived tag and the normal asset update policy. Configure an ordinary published release and leave notes generation, milestone and issue updates, signing, and other destinations out of the flow. `go-ci` does not read or compare previously published checksums. If repository policy prevents replacing an asset, report the CLI error.

## Interfaces

### Command-Line Interface

The caller adds one or both destinations after `publish`. For Kelm, pass `./cmd/kelm`, `internal/version/version.go`, `ghcr.io/riftonix/kelm`, and `riftonix/kelm`. Continue to call `verify-app` first on the same checkout. Add `--make-latest` to the stable release call. Use `contents: write` for the Git tag and GitHub Release and `packages: write` for GHCR. Keep the existing pull request verification separate from publication.

### Internal Interfaces

1. Validate destinations and credentials, normalize the package, and resolve one version and `HEAD` from a clean checkout. Look up the exact remote release ref and peel annotated tags to their commit. Reject a conflicting tag before publishing anything. Use an isolated Git checkout to keep local-only tags out of the decision.
2. For an OCI destination, resolve the versioned tag. Distinguish a missing manifest from an authentication, transport, or other lookup error. Require matching `org.opencontainers.image.revision` and Daggerverse package labels to reuse an image by digest. For image-only calls with a matching image and remote tag, return a skip summary.
3. For a GitHub destination, build both executables and prepare the release configuration. Use the Git remote's default branch for both JReleaser branch inputs so the CLI uses an existing branch, including when CI checks out a detached commit.
4. Build and push a missing OCI image with the release labels. Push the Git tag non-forcibly if it is missing and verify that it resolves to the expected commit.
5. Run `modules/jreleaser.make_release` once for the GitHub destination with the verified tag and both files. Keep Git tag creation in `go-ci`; the CLI receives a release tag that already exists remotely. A retry runs the GitHub step again even when the remote tag and OCI image already exist.

## Error Handling

### Retry and Recovery

Keep `go-ci.publish` uncached and force fresh remote metadata for Git and OCI lookups. Treat a missing Git tag or versioned image as outstanding work; other lookup failures stop the call. If the push to `latest` fails after the versioned push succeeds, report the versioned reference and the registry error without pushing a new Git tag or starting GitHub publication. A retry that finds the matching versioned image does not repair `latest`. If JReleaser fails, the verified Git tag and any published OCI tags remain. Rerun from the same checkout to publish both binaries and their checksum list again.

## Decisions

### Decision: Return the executable from `go.build`

Use the existing build operation as the file-producing primitive. A separate public binary function in either module or scenario would duplicate a compilation contract. No caller gets an exported host file unless it explicitly requests an export.

### Decision: Let JReleaser publish after Git tag verification

Use `publish` for image-only, GitHub-only, and combined releases. Run JReleaser only after verifying the Git tag instead of managing a draft with a separate upload and finalization sequence. This lets the scenario use one CLI call for GitHub publication and add assets to an earlier image-only release without re-pushing its image.

### Decision: Publish latest with a second Dagger push

`Container.publish` accepts one destination per call. Reusing the built container for both pushes avoids a second application build and keeps registry authentication on the existing Dagger path. The registry replaces the previous mapping when `latest` is pushed; neither Git nor GitHub controls that mapping.

## Risks / Trade-offs

- Registry, Git, and GitHub writes are independent. Serialize releases sharing a repository and `latest` in the caller's CI. Never force-push a Git tag, and verify its remote commit immediately before the GitHub publication step.
- A GitHub Release may be visible while assets are still uploading. An interrupted upload or replacement may leave the release visible with missing files until a retry. GitHub's immutable release policy can prevent replacing existing assets.
- An application that requires CGO cannot use this binary release path unless it also builds with CGO disabled. Normal verification and image publication retain their existing build settings.
- Some existing OCI releases lack provenance identifying both commit and package. A legacy image without enough evidence to establish a match is a conflict when OCI is requested. For a legacy image-only release with a matching Git tag, GitHub assets can be added by selecting only `github_repository`.
- Version extraction retains the existing standalone Go declaration parser and its accepted limitation around declaration-like text in block comments.

## Migration Plan

### Rollout

Document the combined `go-ci` call, then release the updated scenario with its local module dependencies. Switch any remaining `publish-image` callers to `publish`. Update the Kelm workflow pin and use both destinations and `--make-latest` for stable releases. Keep existing Git release tags in place.

### Backward Compatibility

`verify-app` and `build-image` retain their interfaces. `publish-image` is removed without an alias. Direct `go.build` callers now receive a `dagger.File`; generated clients must be refreshed and the operation must still be evaluated when used only as a compile check.

### Rollback

Keep previous scenario pins available for image-only releases. Reverting the workflow does not remove existing images, tags, GitHub Releases, or assets.
