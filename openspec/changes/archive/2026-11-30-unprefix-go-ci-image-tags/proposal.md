# Unprefix Go CI Image Tags

## Why

### Current Solution

`go-ci` reads an unprefixed SemVer value such as `0.2.0` from the selected Go version file, then prepends `v` when deriving both the OCI image tag and the Git release tag. A Kelm release therefore publishes `ghcr.io/riftonix/kelm:v0.2.0` and creates the Git tag `v0.2.0`.

### Business Problems

Kelm previously published unprefixed image tags such as `0.1.4`. The new prefix changes the image reference that consumers construct from the application version.

## What Changes

### Scope

- **BREAKING:** Derive new OCI image tags as `<version>` rather than `v<version>`, so version `0.2.0` publishes as `<image-repository>:0.2.0`.
- Keep Git release tags unchanged: `v<version>` by default and `<prefix>/v<version>` when `git_tag_prefix` is supplied.
- Update release contract tests and documentation to distinguish the OCI tag from the Git release tag.

### Non-Goals

- Retagging, deleting, or migrating images that were already published with a `v` prefix.
- Changing the version file format, Git release tag format, publication order, or release completion rules.
- Adding a caller-configurable OCI tag prefix or changing unrelated `go-ci` APIs.

## Capabilities

### New Capabilities

None

### Modified Capabilities

- `go-ci-scenario`: Use the unprefixed application SemVer for OCI image tags while retaining the existing Git release tag format.

## Impact

### Systems and Components

The change affects release version derivation in `scenarios/go-ci`, its Dagger contract tests, and the scenario documentation. It also affects downstream image references when a released scenario version containing the change is adopted.

### Operational Impact

The new format takes effect when a downstream workflow adopts a scenario release containing this change. Existing image references remain available, and consumers that construct new references using `v` will need to update them.
