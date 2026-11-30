# Publish Go Release Artifacts Design

## Glossary and References

### References

- [Buildpacks image release design](../archive/2026-11-30-add-buildpacks-app-images/design.md)
- [GitHub Releases REST API](https://docs.github.com/en/rest/releases/releases)
- [GitHub release assets REST API](https://docs.github.com/en/rest/releases/assets)

## Context

`go.build` already validates one executable package and writes it inside the Go runtime. `verify-app` waits for it as the final check. `go-ci` already has Buildpacks image construction, separate registry and Git authentication, and a fresh Git fetch per release attempt. Its current completion check uses the Git tag alone and cannot represent two independent publication destinations.

## Goals / Non-Goals

- Reuse the current Go, Buildpacks, and Git boundaries while making the scenario responsible for publication order and recovery.
- Keep the existing Go execution settings for direct `go.build` and `verify-app`. Support one initial binary release target, `linux/amd64`, without adding a cross-compilation matrix.

## Architecture and Component Boundaries

`modules/go.build` compiles into its existing temporary output location, evaluates the build using the current diagnostics path, and returns a `dagger.File` from that same container snapshot. `verify-app` evaluates the call and discards the file. The Git module remains responsible for inspecting refs and pushing tags. The scenario owns release planning, OCI publication and GitHub release coordination; isolate GitHub REST calls from the orchestration logic.

## Technical Contracts

### APIs

`go-ci.publish` requires `package`, `version_file`, and at least one of `image_repository` or `github_repository`. Keep the existing image, registry and Git parameters, including `git_tag_prefix`, and add `github_repository` in `owner/repo` form and `github_token` as a `dagger.Secret`. For a GitHub release, verify the selected Git remote resolves to the named GitHub repository, accepting equivalent HTTPS and SSH remote forms. GitHub API credentials are independent of Git push and OCI credentials; a CI workflow with suitable permissions can supply the same token explicitly to multiple parameters.

Compile the release executable by calling `go.build` with a Go runtime on `linux/amd64`; scope platform selection to the release binary path so direct `go.build` retains its existing default platform and CGO/linker behavior. Use the final segment of the normalized package directory as the binary name, or the final segment of the module path in `go.mod` for a root package. Append `-linux-amd64` to form the binary asset name, then append `.sha256` to the binary asset name to form the checksum asset name. Generate the checksum from the same `dagger.File` sent to GitHub, in `sha256sum` format using the binary asset filename.

Return a text summary with the tag, the image reference including digest if selected, and the GitHub Release URL if selected. Include available references in partial failure diagnostics, together with the failed step. Exclude secret values from output and keep all release credentials outside build containers and inputs.

### External Integrations

Use GitHub's Release and asset REST operations for lookup, draft creation, upload, and finalization. Identify drafts by exact tag, including when an authenticated draft is absent from the ordinary release-by-tag response. Set `target_commitish` to the release commit when creating a draft. Finalize only after verifying the Git tag, so GitHub does not implicitly create it. Reuse an existing release for the same tag. Verify required asset digests using GitHub's asset digest where present, or downloaded bytes otherwise. Check staged assets against the built files before pushing the tag. A published release with matching, complete assets needs no upload; missing assets can be added if GitHub permits it. Surface GitHub policy and permission errors without deleting a release or replacing a conflicting asset.

## Interfaces

### Command-Line Interface

The caller adds one or both destinations after `publish`. For Kelm, pass `./cmd/kelm`, `internal/version/version.go`, `ghcr.io/riftonix/kelm`, and `riftonix/kelm`. Continue to call `verify-app` first on the same checkout. Use `contents: write` for the Git tag and GitHub Release and `packages: write` for GHCR. Keep the existing pull request verification separate from publication.

### Internal Interfaces

1. Validate destinations and credentials, normalize the package, and resolve one version and `HEAD` from a clean checkout. Look up the exact remote release ref and peel annotated tags to their commit. Reject a conflicting tag before publishing anything. Use an isolated Git checkout to keep local-only tags out of the decision.
2. Inspect only requested destinations. Resolve the OCI tag and inspect its release identity; distinguish an absent manifest from authentication, transport or other lookup errors. For images produced by `publish`, record the revision and normalized package in the image config using `org.opencontainers.image.revision` and a Daggerverse package label. A matching image can be reused with its digest, including on a retry before Git tagging.
3. Inspect the GitHub Release, if requested. A published release is complete when its binary and checksum agree and the release tag points at the selected commit. A draft or a missing asset is incomplete. When completing an asset set, verify the draft's target when applicable and compare existing asset digests with the files built from this checkout before reusing uploads. Treat a conflicting asset as an error.
4. Build and publish any missing image. Build the requested executable through `go.build` when needed, then upload missing files to the draft or existing release. Keep `build-image` and Dagger `Container.publish` as the image path; image release metadata is added only by `go-ci.publish`.
5. Push the tag non-forcibly using the Git module if it is missing, then recheck that it resolves to the expected commit. Finally publish a prepared draft. If the matching tag and all selected destinations were already complete at lookup, return a skip summary without a build or write.

## Error Handling

### Retry and Recovery

Keep `publish` uncached at the Dagger function level, and force fresh remote metadata for both Git and OCI lookups. Treat a genuine missing tag, image, release, or asset as outstanding work. Other lookup failures stop the call. After image publication, a downstream failure leaves the image available; a failure after pushing the tag leaves the draft available. Retry from the same checkout. Keep existing artifacts and tags on failure. On an upload conflict, read the current asset and accept it only if it matches the expected bytes.

## Decisions

### Decision: Return the executable from `go.build`

Use the existing build operation as the file-producing primitive. A separate public binary function in either module or scenario would duplicate a compilation contract. No caller gets an exported host file unless it explicitly requests an export.

### Decision: One coordinator with independent destination checks

Use `publish` for image-only, GitHub-only, and combined releases. A Git tag commits the version to a source revision, but the requested artifact state determines whether work is complete. This lets a caller add GitHub assets to an earlier image-only release and avoids re-pushing a matching image after a partial failure.

## Risks / Trade-offs

- Registry, Git, and GitHub writes are independent. Serialize publication to the same version in the caller's CI. Never force-push a tag, and reject a remote tag whose commit changes between lookup and finalization.
- Some existing OCI releases lack provenance identifying both commit and package. A legacy image without enough evidence to establish a match is a conflict when OCI is requested. For a legacy image-only release with a matching Git tag, GitHub assets can be added by selecting only `github_repository`.
- Version extraction retains the existing standalone Go declaration parser and its accepted limitation around declaration-like text in block comments.

## Migration Plan

### Rollout

Document the new call patterns, then release the updated `go-ci` scenario and the Go module API. Switch release callers from `publish-image` to `publish` when they update the scenario pin. Use both destinations in the Kelm publication workflow pattern. Existing release tags stay immutable.

### Backward Compatibility

`verify-app` and `build-image` retain their interfaces. `publish-image` is removed without an alias. Direct `go.build` callers now receive a `dagger.File`; generated clients must be refreshed and the operation must still be evaluated when used only as a compile check.

### Rollback

Keep previous scenario pins available for image-only releases. Disable the combined workflow before reverting if it has left an incomplete release; the rollback does not remove existing images, tags, drafts, or assets.
