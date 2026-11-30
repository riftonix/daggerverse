# Build application images with Cloud Native Buildpacks

## Why

### Current Solution

`go-ci` verifies a Go executable. The Kelm GitHub Actions workflow calls it on pull requests, and Kelm declares its application version in `internal/version/version.go`.

### Business Problems

A caller that wants to ship a runnable image needs a separate image build and release workflow. Kelm needs to publish a versioned image when its version file changes, with a Git tag marking a completed release as in `helm-ci`.

## What Changes

### Scope

- Add `modules/buildpacks` for standalone detection and application image builds. Return a Dagger container so callers can run or publish that same image.
- Add `build-image` to `go-ci` for one selected Go package. Keep `verify-app` independent of image builds and registry credentials.
- Add `publish-image` to release one Go application using the version declared in a caller-selected Go file. Use the release Git tag to skip completed releases.
- List `go-ci` in the root README's Scenarios section with a description and repository URL in the existing format; list `buildpacks` under Modules.

### Non-Goals

- Build multi-platform images, package buildpacks, or manage builders.
- Detect changed files or discover applications inside `go-ci`. The Kelm workflow is a downstream integration planned against the released scenario.

## Capabilities

### New Capabilities

- `buildpacks-module`: Detect compatible source, build an application image and publish it through the returned container.

### Modified Capabilities

- `go-ci-scenario`: Extend verification with explicit image builds and versioned releases.

## Impact

### Systems and Components

`scenarios/go-ci` gains local dependencies on `modules/buildpacks` and `modules/git`. Existing `verify-app` callers do not need to change.

### Operational Impact

Kelm's downstream publication workflow will select when to release and supply the OCI destination and credentials. It will publish the versioned image to GHCR and record the release in the Kelm Git repository.
