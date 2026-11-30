# Go CI Scenario Delta Specification

## ADDED Requirements

### Requirement: Select Go release destinations explicitly

The system SHALL use `image_repository` and `github_repository` to select the destinations for `publish`. At least one destination SHALL be supplied. An OCI destination SHALL be a fully qualified repository without a URL scheme, tag, or digest. A GitHub destination SHALL identify the selected Git remote's repository as `owner/repo`.

#### Scenario: Publish only an OCI image

- **WHEN** the caller supplies only `image_repository` as a destination
- **THEN** the scenario publishes a versioned image and ensures the release tag without using the GitHub Releases API.

#### Scenario: Publish only a binary

- **WHEN** the caller supplies only `github_repository` as a destination
- **THEN** the scenario publishes the executable and checksum as GitHub Release assets and ensures the release tag without running Buildpacks or contacting an OCI registry.

#### Scenario: Publish both artifacts

- **WHEN** the caller supplies both destinations
- **THEN** the image and the downloadable executable are published from the same checkout under one version and release tag.

#### Scenario: Reject missing or inconsistent destinations

- **WHEN** the caller supplies no destination, supplies an invalid destination, or names a GitHub repository that does not match the selected Git remote
- **THEN** publication fails with a destination diagnostic before building artifacts or making remote changes.

### Requirement: Publish an executable and checksum in GitHub Releases

The system SHALL build the executable through `modules/go.build` and make it and its SHA-256 checksum downloadable from the GitHub Release for the derived Git tag. The scenario SHALL require a GitHub token secret for this destination. Publication credentials SHALL NOT be passed to the build.

#### Scenario: Download the binary and verify its checksum

- **WHEN** publication to GitHub succeeds for the selected package
- **THEN** the published release contains the Linux AMD64 executable and a checksum file that verifies the exact downloaded bytes.

#### Scenario: Reject missing GitHub credentials

- **WHEN** `github_repository` is supplied without `github_token`
- **THEN** the call fails with a credentials diagnostic before building or publishing artifacts.

### Requirement: Resume a release for the same commit

The system SHALL resume unfinished requested destinations for the same checkout commit. A missing or unfinished destination SHALL NOT be treated as complete. An existing artifact that conflicts with the release SHALL be reported rather than overwritten.

#### Scenario: Add a destination to an image-only release

- **GIVEN** a matching Git tag exists after an image-only release
- **WHEN** the caller requests GitHub Release assets for the same checkout and version
- **THEN** the scenario publishes the missing assets using the existing Git tag.

#### Scenario: Recover after the image has been pushed

- **GIVEN** the matching OCI image exists and the release is incomplete
- **WHEN** the caller retries both destinations from the same checkout
- **THEN** the scenario reuses the image and finishes the outstanding GitHub Release or Git tag work.

#### Scenario: Recover after the tag has been pushed

- **GIVEN** the matching Git tag exists and the requested GitHub Release is still a draft
- **WHEN** the caller retries publication from the same checkout
- **THEN** the scenario verifies or completes the required assets and makes the release visible.

#### Scenario: Reject conflicting published artifacts

- **WHEN** an existing image or asset at a requested destination is inconsistent with the release
- **THEN** the call fails with the affected reference and the conflict, leaving the existing artifact in place.

## MODIFIED Requirements

### Requirement: Follow the Daggerverse component standard

The system SHALL implement `go-ci` as a provider-neutral Dagger scenario under `scenarios/`, composing `modules/go`, `modules/buildpacks`, and `modules/git` as local dependencies. CI-provider adapters SHALL own event triggers and checkout policy. The scenario SHALL expose `verify-app`, `build-image`, and `publish` without exposing dependency-owned types.

#### Scenario: Locate the Go CI component and its runtime inputs

- **WHEN** a contributor inspects the Go CI implementation
- **THEN** `scenarios/go-ci` contains its own `dagger.json`, Python SDK source and project metadata, and a README with CLI examples
- **AND** the primary input is a Dagger `Directory` named `source`
- **AND** it supplies pinned runtime images with separate tool-prefixed registry, repository, and tag overrides, plus container user overrides for Go and Git
- **AND** the scenario delegates individual Go operations and executable compilation to `modules/go`, image construction to `modules/buildpacks`, and release tag operations to `modules/git`.

#### Scenario: Run Go CI contract tests

- **WHEN** a contributor or repository CI runs `make tests scenario go-ci`
- **THEN** it invokes `all` in the neighboring Dagger test module under `scenarios/go-ci/tests` without requiring caller inputs
- **AND** the test module exercises the scenario's public API through a local Dagger dependency.

### Requirement: Derive the release version from a Go file

The system SHALL expose `publish` for one executable package in a repository checkout. It SHALL read a single top-level `const Current = "..."` string literal from the caller-selected `version_file` within `source`. The version SHALL be unprefixed SemVer and fit the release tag syntax without conversion. The same version SHALL be used for all requested destinations.

#### Scenario: Use the same version for the image and Git tag

- **GIVEN** the version file declares `const Current = "0.1.4"` and `image_repository` is `ghcr.io/riftonix/kelm`
- **WHEN** the caller invokes `publish`
- **THEN** the image destination is `ghcr.io/riftonix/kelm:v0.1.4` and the Git release tag is `v0.1.4`
- **AND** if a GitHub destination was also requested, its release uses the same Git tag.

#### Scenario: Scope the Git release tag

- **GIVEN** the version is `0.1.4` and the caller supplies `git_tag_prefix=kelm`
- **WHEN** the caller invokes `publish`
- **THEN** the Git release tag is `kelm/v0.1.4` and any requested image tag remains `v0.1.4`.

#### Scenario: Reject invalid release inputs

- **GIVEN** the selected package, destination, or resulting tag is invalid, or the version file is missing, outside `source`, or lacks exactly one supported version declaration with a valid value
- **WHEN** the caller invokes `publish`
- **THEN** it fails with a diagnostic for the invalid input before building or publishing artifacts.

#### Scenario: Reject uncommitted changes

- **WHEN** the caller invokes `publish` with a dirty checkout
- **THEN** the call fails before building or publishing artifacts so release metadata identifies the source that was built.

### Requirement: Skip versions with an existing remote release tag

The system SHALL check the selected remote's release tag before building or publishing artifacts. A tag pointing to another commit or an uncheckable remote SHALL fail publication. A matching tag SHALL cause a skip only when all requested destinations are already complete.

#### Scenario: Skip a repeated release or an edit that preserves the version

- **GIVEN** the remote tag already points at the selected commit and all requested artifacts are complete
- **WHEN** the caller invokes `publish` for that checkout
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

The system SHALL push a new Git release tag at the built checkout's `HEAD` after any requested image push and GitHub asset uploads succeed. It SHALL finalize a GitHub Release only after verifying the remote tag. The result SHALL identify the Git tag and the references for the requested destinations, including the image digest when applicable.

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
- **THEN** the call fails with the build or registry diagnostic and does not push a Git tag or finalize a GitHub Release.

#### Scenario: Report a partial release when the Git tag push fails

- **GIVEN** the requested artifacts have been pushed or uploaded
- **WHEN** creating or pushing the Git tag fails
- **THEN** the call fails with the available artifact references and the Git diagnostic
- **AND** any GitHub Release remains a draft and retrying the same checkout can finish the release.

#### Scenario: Report a GitHub Release failure

- **WHEN** uploading a required asset or finalizing a GitHub Release fails
- **THEN** the call reports the failed step and references already created
- **AND** an upload failure does not push a new tag, while a finalization failure leaves the tag available for retry.
