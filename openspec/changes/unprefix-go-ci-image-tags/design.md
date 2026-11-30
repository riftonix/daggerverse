# Unprefix Go CI Image Tags Design

## Context

`publish` already uses `ReleaseVersion.image_tag` for OCI lookup and publication and `ReleaseVersion.git_tag` for Git. The two values share a `v` prefix only because `parse_release_version` derives the Git tag from the image tag. A change in the OCI destination affects retries because `publish` checks the exact image reference before deciding whether the release is complete.

## Goals / Non-Goals

### Goals

- Keep version derivation in `release.py` and reuse the current publication and validation paths.

### Non-Goals

- Add a second registry lookup, publish an alias, or introduce a new CLI flag.

## Decisions

### Decision: Derive each tag directly from the application version

Populate `ReleaseVersion.image_tag` with the parsed version and build the Git tag independently with its existing `v` and optional scope. Keep the OCI syntax check in `ImageDestination.create` and make its diagnostic report the full value: slicing off the first character would now remove part of the actual version. Deriving both tags from one prefixed value would keep OCI naming coupled to the Git convention. A configurable prefix would add another naming mode for callers and tests to maintain.

### Decision: Check only the destination selected by the new format

Keep the current exact-reference lookup, image identity checks, and Git tag conflict checks. A fallback to `v<version>` could report a release complete even though the unprefixed reference is missing. If the Git tag points to the expected commit and the unprefixed image is absent, the existing recovery path can publish the missing image without moving the Git tag.

## Risks / Trade-offs

- The open [`publish-go-release-artifacts` delta](../publish-go-release-artifacts/specs/go-ci-scenario/spec.md) also replaces `Derive the release version from a Go file`. The current baseline still describes `publish-image`, while that delta covers the transition to `publish` and GitHub Release assets. Keep the transition in the release-artifacts change. Before applying both deltas to the baseline, reconcile the full requirement in whichever change is synced second so it preserves both the publication API and the unprefixed OCI tag format.

## Migration Plan

### Rollout

Release the change under a new `scenarios/go-ci` tag. Downstream release workflows adopt the new format by updating their pin; update image references used by their consumers as part of that adoption.

### Backward Compatibility

Published OCI tags are left in place. An explicit `publish` call using the updated scenario on an earlier release checkout can publish the unprefixed reference if it is missing and the existing Git tag matches. Updating the scenario pin alone does not republish Kelm's `0.2.0`: the existing workflow is triggered by changes to `internal/version/version.go` on `master`.

### Rollback

Restore the previous scenario pin to resume `v`-prefixed OCI publication. Any image references already published under either format remain available.
