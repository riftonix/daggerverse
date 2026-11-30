# Buildpacks Application Image Design

## Glossary and References

### References

- [`helm-shared` publication workflow](https://github.com/riftonix/helm-shared/blob/master/.github/workflows/publish.yaml) and [`helm-ci.publish_chart`](../../../scenarios/helm-ci/src/helm_ci/main.py#L247): provider-owned triggers and scenario-owned publication followed by Git tagging.
- [Kelm's `version.go`](https://github.com/riftonix/kelm/blob/master/internal/version/version.go) and [pull request CI](https://github.com/riftonix/kelm/blob/master/.github/workflows/ci.yaml): version source and existing `verify-app` invocation.

## Context

### Existing Technical Constraints

`go-ci` already calls `modules/go.validate_package` to resolve one executable in the root module. Its `verify-app` test fixture has a nested `cmd/app` and an embedded `message.txt`, so the same fixture can distinguish a runnable application image from an image containing only the builder or a binary copied from the wrong directory.

Dagger v0.21.11 exposes the `registry_service` input on `Container.from_` and `Container.publish`. It lets the engine use a Dagger service as the registry endpoint for a specific pull or push.

## Goals / Non-Goals

### Goals

Use the builder's lifecycle for detection and image construction, Dagger for OCI publication, and `modules/git` for release tagging. Keep verification and build-only use available independently of release operations.

### Non-Goals

One image on the current build platform is sufficient. The release does not create GitHub Releases or a `latest` image tag. `go-ci` does not inspect CI environment variables, compute diffs, or select applications to publish.

## Component Changes

### Buildpacks module

Use the pinned, Renovate-managed `paketobuildpacks/builder-jammy-base` builder (Ubuntu 22.04 stack, Go buildpack included) by default. Allow replacement using `image_registry`, `image_repository`, and `image_tag` (`buildpacks_` prefix in `go-ci`). Prepare the full source at `/workspace`, with writable workspace and layers directories for the builder's CNB user. Accept an optional Dagger `Directory` of build-time environment files mounted at `/platform/env`; both operations use the same inputs.

### Go CI scenario

Reuse `validate_package` and pass its normalized path to the [Paketo Go Build buildpack](https://github.com/paketo-buildpacks/go-build#bp_go_targets) as the `BP_GO_TARGETS` platform environment file. Pass the full module root as `source`; changing the build context to `cmd/app` would lose `go.mod` and sibling packages. Alternate builders for `go-ci` must honor this setting. For publication, retain `.git` in the checkout passed to `modules/git` and exclude it from the source sent to the builder. Keep Git and registry credentials out of the build context and platform environment.

Expose `git_image_registry`, `git_image_repository`, `git_image_tag`, and `git_container_user_id`, passing them to `modules/git` as in `helm-ci`. Use its pinned runtime defaults. Only publication needs the Git runtime and repository metadata.

## Technical Contracts

### APIs

`publish-image` operates on the same root `source` and package selection as `build-image`. Required inputs are `package`, `version_file` (a path relative to `source`), and `image_repository` (a fully qualified image repository, with no tag, digest, or URL scheme). An optional `git_tag_prefix` scopes the Git tag as `<prefix>/v<version>`; the default is `v<version>`. Validate the resulting Git tag as a ref name before publishing. The image always uses `v<version>` as its tag. Kelm passes `./cmd/kelm`, `internal/version/version.go`, and `ghcr.io/riftonix/kelm`, without a Git tag prefix.

Read the literal string from a top-level `const Current = "..."` declaration in the selected file. Support the standalone declaration used by Kelm. Reject an unreadable or out-of-tree path, a missing or ambiguous declaration, and a value that is not unprefixed SemVer or cannot be represented as an OCI tag without changing it. For example, reject build metadata containing `+`. Do not execute application code to obtain the version.

Accept `registry_login` and `registry_password` as an optional pair, with `registry_password` as a `dagger.Secret`. Derive the authentication address from the registry host and optional port unless `registry_address` is supplied. Accept `git_token` as a separate optional `dagger.Secret` with `git_host`, `git_username`, and `git_remote` defaults of `github.com`, `x-access-token`, and `origin`. The result is a text summary: `published: <image-ref-with-digest>` and `release tag: <tag>`, or `skipped: release tag already exists` and the tag.

### External Integrations

`helm-shared` starts on pushes to `master` touching `charts/**` or `libs/**`, diffs the before and after commits with `get-changed-components`, and calls `publish-chart` once per changed chart. Kelm has one application. Its separate `.github/workflows/publish.yaml` needs a `push` trigger for `master` with `paths: [internal/version/version.go]`, one job, and no changed-component discovery or matrix.

Check out the pushed SHA with `fetch-depth: 0` and `persist-credentials: false`. Set up a compatible Dagger CLI and pin the scenario to a released `scenarios/go-ci/vX.Y.Z` tag. Run `verify-app` against that checkout before calling `publish-image` for `./cmd/kelm`. Grant `contents: write` and `packages: write`; pass the workflow's `GITHUB_TOKEN` as the two Dagger secrets for Git and GHCR, and `github.actor` as the registry login. Serialize publication jobs without cancelling an in-progress release. The existing pull request checks keep their read-only permissions.

`verify-app` runs before the publication call in Kelm, including on a push whose version has already been released. The skip inside `publish-image` avoids the Buildpacks build and both pushes. The file filter triggers on any change to the file; `Current` determines the release identity, and the remote Git tag determines whether it has already been published.

## Interfaces

### Command-Line Interface

The CI adapter invokes `publish-image` once for each application it selects. The scenario runs the following sequence:

1. Validate the selected Go package and publication inputs, read `Current`, and derive the image reference and Git tag.
2. Configure Git authentication with `with_https_token_auth` when a token is supplied. Refresh the selected remote's tags on each release attempt before checking the release tag. Use the Git module's fetch and lookup operations so a local-only or cached tag cannot satisfy the check and a fetch failure stops publication. For example, use `with_fetched_refs` with the explicit `+refs/tags/*:refs/tags/*` refspec and pruning in the module's isolated checkout, then evaluate the fetch before `has_tag` so a fetch error is not mistaken for a missing tag.
3. If the release Git tag exists on the remote, return the skip result before building an image or authenticating to the registry.
4. Call `build-image` for the selected package, attach `Container.with_registry_auth` to the resulting container if requested, and await `Container.publish` for the derived image reference.
5. After OCI publication succeeds, call `ensure_pushed_tag` for the same checkout and remote. The tag marks the `HEAD` that was built. Return the published reference with its digest and the Git tag only after both operations succeed.

## Error Handling

### Retry and Recovery

Invalid inputs and Git lookup failures stop the release before image publication. A build or OCI push failure prevents Git tag creation. If OCI publication succeeds but Git tagging fails, the call fails and reports the published image reference and the Git error. Retry from the same checkout. If the tag reached the remote, the retry skips; if it did not, the retry can publish the same versioned image reference again before tagging. The remote Git tag is the completion marker and is never force-pushed.

## Decisions

### Decision: Run the CNB lifecycle supplied by the builder

Invoke `/cnb/lifecycle/detector` for `detect`. For `build`, invoke `/cnb/lifecycle/creator`, which already performs detection. The creator uses CNB Platform API `0.13` to export the image to an ephemeral `registry:2` service (`with_service_binding`, `-insecure-registry`). Pull the result directly with `Container.from_(..., registry_service=registry)` and evaluate the container before stopping the registry. Use a `localhost` image reference so Dagger uses HTTP for this private service without engine configuration. The pull preserves the CNB launcher, image configuration and layers without a tarball or a separate registry client.

### Decision: Compose the release from the build-only API

`build` and `build-image` return the core `dagger.Container` type. Callers can still chain `publish --address=<image-ref>`, optionally preceded by `with-registry-auth`. `publish-image` adds the version and Git tag workflow on top of that same build and publication path. Keeping it at the scenario level lets clients use Buildpacks without Git or a Go version file.

### Decision: Keep verification and release triggers with the caller

The caller can use the existing `verify-app` as a gate without changing the meaning of `build-image` or embedding provider-specific checks in `publish-image`. `verify-app` remains usable on a plain source directory.

## Risks / Trade-offs

- Each `build` uses an ephemeral OCI registry and a fresh internal image reference so a cached creator exec cannot leave that registry empty. Neither reference is part of the public API.
- The contract test runs the pulled image's default process and publishes the same image to a separate test registry. It compares the reported digest with the digest resolved by the published tag.
- OCI and Git are separate systems. Serialize callers that publish to the same image and Git tag. Existing Git tags are treated as completed releases even if the corresponding image was deleted; restoration requires a separate operation.

## Migration Plan

### Rollout

1. Verify the Buildpacks module and the Go CI scenario, then release a new `scenarios/go-ci` tag containing the local dependencies.
2. Add the downstream Kelm workflow pinned to that release. Verify that an unrelated change does not trigger it, a new `Current` publishes the expected image and Git tag on the same commit, and rerunning that release skips publication.

### Backward Compatibility

Existing `verify-app` calls and Kelm's pull request CI keep their current behavior.

### Rollback

Disable or revert the Kelm publication workflow to stop automatic releases. This does not remove images or Git tags already published.
