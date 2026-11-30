# go-ci-scenario Specification

## Purpose
Provide portable verification, image builds, and versioned OCI releases for applications in a repository with one Go module at its root. Verification can run independently of release operations.

## Requirements

### Requirement: Follow the Daggerverse component standard

The system SHALL implement `go-ci` as a provider-neutral Dagger scenario under `scenarios/`, composing `modules/go`, `modules/buildpacks`, and `modules/git` as local dependencies. CI-provider adapters SHALL own event triggers and checkout policy. The scenario SHALL expose `verify-app`, `build-image`, and `publish-image` without exposing dependency-owned types.

#### Scenario: Locate the Go CI component and its runtime inputs

- **WHEN** a contributor inspects the Go CI implementation
- **THEN** `scenarios/go-ci` contains its own `dagger.json`, Python SDK source and project metadata, and a README with CLI examples
- **AND** the primary input is a Dagger `Directory` named `source`
- **AND** it supplies pinned runtime images with separate tool-prefixed registry, repository, and tag overrides, plus container user overrides for Go and Git
- **AND** the scenario delegates individual Go operations to `modules/go`, image construction to `modules/buildpacks`, and release tag operations to `modules/git`.

#### Scenario: Run Go CI contract tests

- **WHEN** a contributor or repository CI runs `make tests scenario go-ci`
- **THEN** it invokes `all` in the neighboring Dagger test module under `scenarios/go-ci/tests` without requiring caller inputs
- **AND** the test module exercises the scenario's public API through a local Dagger dependency.

### Requirement: Verify one Go application

The system SHALL expose `verify-app` from `scenarios/go-ci`. The caller SHALL supply the root module as a Dagger `Directory` named `source` and one module-relative `package` that resolves to a Go `main` package. Verification SHALL check formatting of project Go files outside Git metadata and vendored dependencies, run `go test ./...` in the root module, and compile the requested application using the selected Go runtime's normal CGO and linker settings without adding strip flags or exporting the binary. A successful call SHALL return a verification summary; a failed check SHALL fail the call and identify the failing step.

#### Scenario: Verify a valid application

- **GIVEN** `source` contains a root `go.mod`, formatted Go source, and a buildable `main` package at `./cmd/app`
- **WHEN** the caller invokes `verify-app` with `package=./cmd/app`
- **THEN** the scenario runs all three checks and reports success only if they all pass
- **AND** it reads any project files needed by the application or tests, including files used by `go:embed`

#### Scenario: Reject a source without a root Go module

- **GIVEN** `source` does not contain a root `go.mod`
- **WHEN** the caller invokes `verify-app`
- **THEN** the call fails with a diagnostic that identifies the missing root `go.mod` rather than searching for a nested module

#### Scenario: Reject a package that is not one local executable

- **WHEN** `package` refers outside `source`, expands to multiple packages, or selects a package that is missing or is not `main`
- **THEN** the call fails with a package diagnostic rather than reporting that an application was compiled

#### Scenario: Report unformatted source without rewriting it

- **GIVEN** at least one project Go source file is not formatted according to `gofmt`
- **WHEN** the caller invokes `verify-app`
- **THEN** the formatting check fails and lists the unformatted paths
- **AND** it leaves the input directory unchanged

#### Scenario: Propagate a test or build failure

- **GIVEN** formatting passes
- **WHEN** a test anywhere in the root module fails, or the selected application fails to compile after the tests pass
- **THEN** the call fails and reports the failing step with Go diagnostics

### Requirement: Select the verification runtime explicitly

The system SHALL provide a pinned public Go runtime image by default and accept `go_image_registry`, `go_image_repository`, `go_image_tag`, and `go_container_user_id` overrides. All verification steps SHALL use the selected runtime and user without automatically downloading a different Go toolchain or enabling workspace mode.

#### Scenario: Override the default runtime image

- **WHEN** the caller supplies a compatible alternate image registry, repository, or tag
- **THEN** verification uses that selection for formatting, testing, and building

#### Scenario: Override the Go container user

- **WHEN** a caller sets `go_container_user_id` to a supported numeric UID
- **THEN** all Go checks run as that UID and can use the module cache, build cache, and temporary build output

#### Scenario: Reject an insufficient Go version

- **GIVEN** the selected image contains a Go version below the minimum required by the root `go.mod`
- **WHEN** the caller invokes `verify-app`
- **THEN** verification fails with a toolchain diagnostic and does not download another Go version

### Requirement: Verify without release side effects

The system SHALL run `verify-app` without requiring release credentials, a CNB builder, Git metadata, CI-provider variables, or component discovery. Verification SHALL NOT build or publish an image, publish a binary, modify the input tree, or create Git tags or releases.

#### Scenario: Verify a plain source directory

- **GIVEN** a valid Go application directory without `.git`, release credentials, or CI-provider state
- **WHEN** the caller invokes `verify-app` locally or from CI with that directory
- **THEN** the call applies the same verification checks and returns only a verification summary on success.

### Requirement: Adopt Go CI in the Kafgres workflow

The system SHALL run `verify-app` once for pull requests targeting `master` in `riftonix/kafgres`. The workflow SHALL pass its repository root and application package to a released `go-ci` scenario. The existing `CI Passed` status SHALL report success only if verification succeeds.

#### Scenario: Verify the Kafgres application

- **GIVEN** a pull request targets `master` in `kafgres`
- **WHEN** its GitHub Actions CI workflow runs
- **THEN** it calls the released scenario once with `source=.` and `package=./cmd/kafgres`
- **AND** `CI Passed` fails if verification fails, is cancelled, or is skipped
- **AND** the workflow requires only read access to repository contents and no publication credentials

#### Scenario: Update only the Go CI scenario release pin

- **GIVEN** the Kafgres workflow pins `@scenarios/go-ci/vX.Y.Z`
- **WHEN** Renovate finds a newer compatible version from Git tags in `riftonix/daggerverse`
- **THEN** it considers only tags under `scenarios/go-ci/v`
- **AND** it replaces the version while preserving the `@scenarios/go-ci/v` prefix

### Requirement: Build an image for the selected Go application

The system SHALL expose `build-image(package)` using the same root `source` and single executable package selection as `verify-app`. It SHALL return a `dagger.Container` whose default process runs the selected application and which the caller can explicitly publish.

#### Scenario: Build a nested executable from the root module

- **GIVEN** a root Go module with an executable at `./cmd/app` that uses an embedded file
- **WHEN** the caller invokes `build-image` with `package=./cmd/app` and starts the result
- **THEN** the selected executable runs with its embedded content intact and no image has been pushed.

#### Scenario: Reject an invalid image target

- **GIVEN** a package selection that `verify-app` would reject as an invalid executable target
- **WHEN** the caller invokes `build-image` with that selection
- **THEN** the call fails with the package or root module diagnostic before producing an image.

### Requirement: Derive the release version from a Go file

The system SHALL read a single top-level `const Current = "..."` string literal from the caller-selected `version_file` within `source` for versioned publication of one executable package. The value SHALL be unprefixed SemVer. For OCI publication, the caller SHALL provide an image repository without a tag or digest, and the system SHALL use the version verbatim as the image tag if it fits OCI tag syntax. The Git release tag SHALL be `v<version>` or `<git_tag_prefix>/v<version>`.

#### Scenario: Use the same version for the image and Git tag

- **GIVEN** the version file declares `const Current = "0.1.4"` and `image_repository` is `ghcr.io/riftonix/kelm`
- **WHEN** the caller requests versioned publication
- **THEN** the image destination is `ghcr.io/riftonix/kelm:0.1.4` and the Git release tag is `v0.1.4`.

#### Scenario: Scope the Git release tag

- **GIVEN** the version is `0.1.4` and the caller supplies `git_tag_prefix=kelm` and an image repository
- **WHEN** the caller requests versioned publication
- **THEN** the Git release tag is `kelm/v0.1.4` and the image tag is `0.1.4`.

#### Scenario: Reject invalid release inputs

- **GIVEN** the selected package, image repository, or resulting Git tag is invalid, or the version file is missing, outside `source`, lacks exactly one supported version declaration, or declares a value that is invalid SemVer or cannot be represented as an OCI tag
- **WHEN** the caller requests versioned OCI publication
- **THEN** the call fails with a diagnostic for the invalid input before building an image or pushing to either destination.

### Requirement: Skip versions with an existing remote release tag

The system SHALL check the selected Git remote for the derived release tag before building an image. An existing remote tag SHALL cause a successful skip; a remote lookup failure SHALL stop publication with a diagnostic.

#### Scenario: Skip a repeated release or an edit that preserves the version

- **GIVEN** the selected Git remote already contains the tag for `Current`
- **WHEN** the caller invokes `publish-image`, including after an edit that leaves `Current` unchanged
- **THEN** it reports that the release was skipped and names the existing tag
- **AND** it does not build an image, authenticate to the registry, or push to either destination.

#### Scenario: Ignore a local-only release tag

- **GIVEN** the checkout has a tag that is absent from the selected remote
- **WHEN** the caller invokes `publish-image` for that release version
- **THEN** the local tag does not cause a skip.

#### Scenario: Fail when the remote cannot be checked

- **GIVEN** checking the selected Git remote fails
- **WHEN** the caller invokes `publish-image`
- **THEN** it fails with a Git diagnostic before building or publishing an image.

### Requirement: Publish the image before pushing the release tag

The system SHALL use `build-image` to build a new release, publish the resulting container to the versioned image reference, and push the release tag for the built checkout's `HEAD` only after the image push succeeds. It SHALL accept separate Git and registry credentials as secrets and SHALL NOT pass them to the build. A successful publication SHALL return the image reference with its digest and the Git release tag.

#### Scenario: Publish a new release

- **GIVEN** the remote does not contain the release tag and the caller has the required permissions
- **WHEN** the caller invokes `publish-image` from a checkout of the revision to release
- **THEN** the versioned image resolves to the built application and the remote Git tag resolves to the checked-out commit
- **AND** the result includes the image digest and Git tag.

#### Scenario: Reject incomplete registry authentication

- **GIVEN** the caller supplies either the registry login or the registry password without the other
- **WHEN** the caller invokes `publish-image`
- **THEN** it fails with a credentials diagnostic before building or publishing the image.

#### Scenario: Stop on a build or registry failure

- **GIVEN** the release is new
- **WHEN** the build fails or the registry rejects the image push
- **THEN** the call fails with the build or registry diagnostic and does not push a Git tag.

#### Scenario: Report a partial release when the Git tag push fails

- **GIVEN** the versioned image was published successfully
- **WHEN** creating or pushing the Git tag fails
- **THEN** the call fails with the published image reference and the Git diagnostic
- **AND** retrying the same checkout can finish the release if the tag is still missing.
