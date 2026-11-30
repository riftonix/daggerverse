# Publish Go Release Artifacts

## Why

### Current Solution

`go-ci` verifies a selected Go application and can publish a versioned OCI image. `modules/go.build` compiles the application for verification but does not return the executable. `go-ci.publish-image` uses the remote Git tag as its completion marker.

### Business Problems

Kelm needs a downloadable executable alongside the image for the same version. Publishing them as independent releases would let the image publisher create a tag before the binary is available, causing a later run to mistake a partial release for a completed one.

## What Changes

### Scope

- **BREAKING:** Replace `go-ci.publish-image` with `go-ci.publish`. Select OCI publication, GitHub Release asset publication, or both through the supplied destinations. Use one version, checkout commit, and release tag per call.
- **BREAKING:** Keep the name and existing package input of `modules/go.build`; return the compiled executable as a `dagger.File`. Keep verification a summary-only operation.
- Publish the executable and its SHA-256 checksum as GitHub Release assets. Check the requested destinations on retry so a matching Git tag does not block an unfinished release.
- Document migration and the Kelm workflow pattern using both destinations.

### Non-Goals

- Separate `build-binary` or `publish-release` public functions, or a compatibility alias for `publish-image`.
- A multi-platform binary matrix or changes to the `build-image` contract.

## Capabilities

### New Capabilities

None

### Modified Capabilities

- `go-module`: Return the executable from the existing `build` operation.
- `go-ci-scenario`: Publish one or both release artifacts through a single command, with destination-aware completion and retry behavior.

## Impact

- `modules/go` and `scenarios/go-ci` public APIs, Dagger contract tests, and README examples.
- CI release callers migrate to `publish`; the Kelm pattern still verifies the same checkout and package before publishing.
- GitHub Releases joins the selected Git remote and OCI registry as a release destination. GitHub access is needed only when publishing release assets or when the selected Git remote itself requires it.
