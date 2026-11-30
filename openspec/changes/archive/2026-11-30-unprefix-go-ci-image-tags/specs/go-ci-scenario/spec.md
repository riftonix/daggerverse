# Go CI Scenario Delta Specification

## MODIFIED Requirements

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
