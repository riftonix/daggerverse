# Go CI Scenario Delta Specification

## ADDED Requirements

### Requirement: Select Go release destinations explicitly

The system SHALL use `image_repository` and `github_repository` to select the destinations for `publish`. At least one destination SHALL be supplied. An OCI destination SHALL be a fully qualified repository without a URL scheme, tag, or digest. A GitHub destination SHALL identify the selected Git remote's repository as `owner/repo`.

#### Scenario: Publish only an OCI image

- **WHEN** the caller supplies only `image_repository` as a destination
- **THEN** the scenario publishes a versioned image and ensures the release tag without using the GitHub Releases API.

#### Scenario: Publish only a binary

- **WHEN** the caller supplies only `github_repository` as a destination
- **THEN** the scenario publishes the executables and checksum as GitHub Release assets and ensures the release tag without building or publishing an application image.

#### Scenario: Publish both artifacts

- **WHEN** the caller supplies both destinations
- **THEN** the image and the downloadable executables are published from the same checkout under one version and release tag.

#### Scenario: Reject missing or inconsistent destinations

- **WHEN** the caller supplies no destination, supplies an invalid destination, or names a GitHub repository that does not match the selected Git remote
- **THEN** publication fails with a destination diagnostic before building artifacts or making remote changes.

### Requirement: Optionally publish a new release image as latest

The system SHALL leave the OCI `latest` tag unchanged by default. When `make_latest` is true and the versioned image is absent, it SHALL publish the versioned image first, then publish the same built image as `latest` in the same repository without rebuilding it. For a matching existing versioned image, it SHALL reuse the image without inspecting or changing `latest`.

#### Scenario: Advance latest on a new image publication

- **GIVEN** the versioned image is absent and `latest` points to an older version
- **WHEN** the caller uses `publish --make-latest` with an image destination
- **THEN** the versioned tag and `latest` resolve to the same new image digest
- **AND** the older image remains available under its version tag.

#### Scenario: Leave latest unchanged by default

- **WHEN** the caller publishes a new image without `--make-latest`
- **THEN** the existing `latest` mapping remains unchanged, or `latest` remains absent if it did not exist.

#### Scenario: Reuse an image without advancing latest

- **GIVEN** the versioned image already exists and matches the checkout and package
- **WHEN** the caller uses `publish --make-latest`
- **THEN** the scenario reuses the existing image without rebuilding it, leaves `latest` unchanged, and completes any remaining requested release work.

#### Scenario: Reject make-latest without an image destination

- **WHEN** the caller supplies `--make-latest` without `--image-repository`
- **THEN** the call fails with a destination diagnostic before building or publishing artifacts.

#### Scenario: Keep latest after a later release failure

- **GIVEN** both image pushes with `--make-latest` succeeded
- **WHEN** a subsequent Git or GitHub Release operation fails
- **THEN** the call reports the failure and does not roll back either OCI tag.

#### Scenario: Report failure to publish latest after the versioned push

- **GIVEN** the versioned push with `--make-latest` succeeded
- **WHEN** the registry rejects the push to `latest`
- **THEN** the call fails with the published versioned reference and the registry diagnostic
- **AND** it leaves the versioned image in place without pushing a new Git tag or starting GitHub Release publication.

### Requirement: Publish Linux executables and checksums in GitHub Releases

For a GitHub destination, the system SHALL build the selected executable for `linux/amd64` and `linux/arm64` without CGO. It SHALL publish the two binaries and a shared SHA-256 checksum file in one GitHub Release for the derived Git tag. It SHALL require a GitHub token secret and keep publication credentials out of the builds.

#### Scenario: Download binaries for both architectures

- **WHEN** publication to GitHub succeeds for the selected package
- **THEN** the published release contains `<name>-linux-amd64` and `<name>-linux-arm64` executables for their respective architectures, and one checksum file with SHA-256 entries for both downloads.

#### Scenario: Stop if one target fails to build

- **WHEN** compilation fails for either release binary target
- **THEN** the call fails with the target and Go build diagnostic without pushing a new Git tag or starting GitHub Release publication.

#### Scenario: Reject missing GitHub credentials

- **WHEN** `github_repository` is supplied without `github_token`
- **THEN** the call fails with a credentials diagnostic before building or publishing artifacts.

### Requirement: Resume a release for the same commit

The system SHALL allow retrying the requested destinations for the same checkout commit. It SHALL reuse a matching OCI image and reject a conflicting one. For GitHub Releases it SHALL retry publication and allow replacing same-name assets without comparing previously uploaded checksums, subject to GitHub repository policy.

#### Scenario: Add a destination to an image-only release

- **GIVEN** a matching Git tag exists after an image-only release
- **WHEN** the caller requests GitHub Release assets for the same checkout and version
- **THEN** the scenario publishes the missing assets using the existing Git tag.

#### Scenario: Recover after the image has been pushed

- **GIVEN** the matching OCI image exists and the release is incomplete
- **WHEN** the caller retries both destinations from the same checkout
- **THEN** the scenario reuses the image and finishes the outstanding GitHub Release or Git tag work.

#### Scenario: Recover after a partial GitHub upload

- **GIVEN** the matching Git tag exists and an earlier GitHub Release attempt uploaded only part of the asset set
- **WHEN** the caller retries publication from the same checkout
- **THEN** JReleaser uploads both binaries and the checksum file to the release, replacing any same-name asset when GitHub allows it.

#### Scenario: Reject a conflicting published image

- **WHEN** the existing versioned image is inconsistent with the release
- **THEN** the call fails with the affected reference and the conflict, leaving the existing artifact in place.

## MODIFIED Requirements

### Requirement: Follow the Daggerverse component standard

The system SHALL implement `go-ci` as a provider-neutral Dagger scenario under `scenarios/`, composing `modules/go`, `modules/buildpacks`, `modules/git`, and `modules/jreleaser` as local dependencies. CI-provider adapters SHALL own event triggers and checkout policy. The scenario SHALL expose `verify-app`, `build-image`, and `publish` without exposing dependency-owned types.

#### Scenario: Locate the Go CI component and its runtime inputs

- **WHEN** a contributor inspects the Go CI implementation
- **THEN** `scenarios/go-ci` contains its own `dagger.json`, Python SDK source and project metadata, and a README with CLI examples
- **AND** the primary input is a Dagger `Directory` named `source`
- **AND** it supplies pinned runtime images with separate tool-prefixed registry, repository, and tag overrides, plus container user overrides for Go and Git
- **AND** the scenario delegates individual Go operations and executable compilation to `modules/go`, image construction to `modules/buildpacks`, release tag operations to `modules/git`, and GitHub Release publication to `modules/jreleaser`.

#### Scenario: Run Go CI contract tests

- **WHEN** a contributor or repository CI runs `make tests scenario go-ci`
- **THEN** it invokes `all` in the neighboring Dagger test module under `scenarios/go-ci/tests` without requiring caller inputs
- **AND** the test module exercises the scenario's public API through a local Dagger dependency.

### Requirement: Derive the release version from a Go file

The system SHALL expose `publish` for one executable package in a repository checkout. It SHALL read unprefixed SemVer from a single top-level `const Current = "..."` string literal in `version_file` within `source`. It SHALL use the version verbatim for the OCI version tag, when requested, and use `v<version>` or `<git_tag_prefix>/v<version>` as the Git tag and GitHub Release tag.

#### Scenario: Use the same version for the image and Git tag

- **GIVEN** the version file declares `const Current = "0.1.4"` and `image_repository` is `ghcr.io/riftonix/kelm`
- **WHEN** the caller invokes `publish`
- **THEN** the image destination is `ghcr.io/riftonix/kelm:0.1.4` and the Git release tag is `v0.1.4`
- **AND** if a GitHub destination was also requested, its release uses the same Git tag.

#### Scenario: Scope the Git release tag

- **GIVEN** the version is `0.1.4` and the caller supplies `git_tag_prefix=kelm`
- **WHEN** the caller invokes `publish`
- **THEN** the Git release tag is `kelm/v0.1.4` and any requested versioned image tag remains `0.1.4`.

#### Scenario: Reject invalid release inputs

- **GIVEN** the selected package, destination, or resulting tag is invalid, or the version file is missing, outside `source`, or lacks exactly one supported version declaration with valid SemVer
- **WHEN** the caller invokes `publish`
- **THEN** it fails with a diagnostic for the invalid input before building or publishing artifacts.

#### Scenario: Reject a version that cannot be an OCI tag

- **GIVEN** the version is valid SemVer but cannot be represented unchanged as an OCI tag, such as `0.1.4+build.1`
- **WHEN** the caller requests OCI publication
- **THEN** the call fails with an image tag diagnostic before building or publishing artifacts.

#### Scenario: Reject uncommitted changes

- **WHEN** the caller invokes `publish` with a dirty checkout
- **THEN** the call fails before building or publishing artifacts so release metadata identifies the source that was built.

### Requirement: Skip versions with an existing remote release tag

The system SHALL check the selected remote's release tag before building or publishing artifacts. A tag pointing to another commit or an uncheckable remote SHALL fail publication. A matching tag SHALL cause a skip for an image-only call when the versioned image also matches. A matching tag SHALL NOT cause GitHub Release publication to be skipped.

#### Scenario: Skip a repeated release or an edit that preserves the version

- **GIVEN** the remote tag and the versioned image already match the selected checkout
- **WHEN** the caller invokes `publish` for the image destination only
- **THEN** the call reports that the release was skipped and names the existing tag without rebuilding or republishing the artifacts.

#### Scenario: Reject a version already released from another commit

- **GIVEN** an edit preserves `Current` on a different commit and the remote tag names the earlier commit
- **WHEN** the caller invokes `publish` for the edited checkout
- **THEN** publication stops with a tag conflict before building or publishing artifacts.

#### Scenario: Ignore a local-only release tag

- **GIVEN** the checkout has a tag that is absent from the selected remote
- **WHEN** the caller invokes `publish` for that release version
- **THEN** the local tag does not cause a skip.

#### Scenario: Fail when the remote cannot be checked

- **GIVEN** checking the selected Git remote fails
- **WHEN** the caller invokes `publish`
- **THEN** it fails with a Git diagnostic before building or publishing artifacts.

### Requirement: Publish the image before pushing the release tag

The system SHALL push a new Git release tag at the built checkout's `HEAD` after the requested builds and image pushes succeed. It SHALL verify the remote tag before running GitHub Release publication. It SHALL keep Git and GitHub credentials outside the image build and publication steps. The result SHALL identify the Git tag and the references for the requested destinations, including the image digest when applicable.

#### Scenario: Publish a new release

- **GIVEN** the remote does not contain the release tag and the caller has the required permissions
- **WHEN** the caller invokes `publish` from the checkout to release
- **THEN** the selected destinations contain the requested artifacts and the remote Git tag resolves to the checked-out commit
- **AND** the result includes each published reference and the Git tag.

#### Scenario: Reject incomplete registry authentication

- **GIVEN** an image destination is requested and the caller supplies either the registry login or the registry password without the other
- **WHEN** the caller invokes `publish`
- **THEN** it fails with a credentials diagnostic before building or publishing artifacts.

#### Scenario: Stop on a build or registry failure

- **GIVEN** the release is new
- **WHEN** a requested artifact build fails or the registry rejects the image push
- **THEN** the call fails with the build or registry diagnostic and does not push a Git tag or start GitHub Release publication.

#### Scenario: Report a partial release when the Git tag push fails

- **GIVEN** the requested artifacts have been built and any requested image pushes have succeeded
- **WHEN** creating or pushing the Git tag fails
- **THEN** the call fails with the available artifact references and the Git diagnostic
- **AND** GitHub Release publication does not start and retrying the same checkout can finish the release.

#### Scenario: Report a GitHub Release failure

- **WHEN** JReleaser fails to publish the GitHub Release or upload a required asset
- **THEN** the call reports the failed step and references already created
- **AND** the verified Git tag and any published OCI image remain available, and any GitHub Release already made visible may remain visible with missing assets until retry.
