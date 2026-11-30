# Publish Go Release Artifacts

## Why

### Current Solution

`go-ci` verifies a selected Go application. In `v0.3.0`, `publish` pushes a versioned OCI image and ensures a matching Git tag. The Buildpacks module returns a runnable container, and the scenario adds release labels and pushes it. `modules/go.build` already returns the compiled executable, but `go-ci` has no working GitHub Release destination.

### Business Problems

Kelm needs downloadable executables alongside the image for the same version. A Git tag can exist while the binaries are still missing, so a retry must be able to upload them for an existing tag. Stable image publication also needs a way to advance the OCI `latest` tag without doing so for every build.

## What Changes

### Scope

- Complete the transition from `go-ci.publish-image` to `go-ci.publish`, introduced in the released scenario. Select OCI publication, GitHub Release asset publication, or both through the supplied destinations. Use one version, checkout commit, and release tag per call.
- Add opt-in `--make-latest` to `go-ci publish` to publish a new image under both its version tag and `latest` using Dagger.
- Build Linux AMD64 and ARM64 executables without CGO through `modules/go.build`. Use a thin `modules/jreleaser` wrapper to publish both files and a SHA-256 checksum list in one GitHub Release. Run JReleaser after confirming the Git tag. Allow it to replace same-name assets on retry. Keep verification a summary-only operation.
- Document migration and the Kelm workflow pattern using both destinations.

### Non-Goals

- Separate `build-binary` or `publish-release` public functions, or a compatibility alias for `publish-image`.
- Configurable release binary platforms, cross-compilation with CGO, changes to the `build-image` contract, or promotion of an already published versioned image.
- Scenario-managed GitHub Release drafts or comparison of previously uploaded asset checksums.

## Capabilities

### New Capabilities

- `jreleaser-module`: Run the JReleaser CLI against a Git checkout and a list of prebuilt release files.

### Modified Capabilities

- `go-module`: Return the executable from the existing `build` operation and support an explicit target for cross-compilation without CGO.
- `buildpacks-module`: Clarify that callers can publish one built container to multiple destinations using Dagger's registry authentication and publication operations.
- `go-ci-scenario`: Publish one or both release artifacts through a single command, with opt-in `latest` tagging and destination-aware retries.

## Impact

- New `modules/jreleaser` dependency, plus changes to `modules/go` and `scenarios/go-ci` public APIs, Dagger contract tests, and README examples.
- The Kelm release workflow keeps verification on the same checkout and package, then requests both destinations and opts into `latest` for stable image publication.
- GitHub Releases joins the selected Git remote and OCI registry as a release destination. GitHub access is needed only when publishing release assets or when the selected Git remote itself requires it.
