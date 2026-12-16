## Purpose

Define the Hugo Dagger module contract for reproducible npm-based Hugo site
rendering and strict validation.

## Requirements

### Requirement: Prepared Hugo Autoprefixer Image
The Hugo module SHALL use `ghcr.io/riftonix/container-images/hugo-autoprefixer:0.154.5-10.5.0` as its default container image.

#### Scenario: Default container image is used
- **WHEN** a caller creates the Hugo module without overriding image parameters
- **THEN** the module uses the prepared Hugo Autoprefixer image from GHCR

### Requirement: Lockfile-Pinned Npm Theme Dependencies
The Hugo module SHALL require `package.json` and `package-lock.json` in the site root and SHALL install the lockfile-pinned dependencies with lifecycle scripts disabled before build and validation.

#### Scenario: Site dependencies are installed
- **WHEN** a caller builds or validates a site with npm manifests
- **THEN** the module installs the exact dependencies from `package-lock.json` before invoking Hugo

#### Scenario: Missing npm manifest fails
- **WHEN** a caller builds or validates a site without `package.json` or `package-lock.json`
- **THEN** the module fails with an error identifying the missing required manifest

#### Scenario: Optional npm registry is configured
- **WHEN** a caller creates the Hugo module with `npm_registry`
- **THEN** the module configures npm to install dependencies from that registry or proxy URL

### Requirement: Go-Free Hugo Execution
The Hugo module SHALL build and validate sites without invoking Hugo Module commands or requiring Go module metadata.

#### Scenario: Npm-based Docsy site renders without Go metadata
- **WHEN** a valid site configures Docsy from `node_modules` and contains no `go.mod` or `go.sum`
- **THEN** the module renders and validates the site without invoking `hugo mod`

### Requirement: Hugo Site Build
The Hugo module SHALL render a Hugo site to a Dagger directory using the caller-provided base URL.

#### Scenario: Site renders with base URL
- **WHEN** a caller builds a valid Hugo site with `site_base_url` set
- **THEN** the module returns the rendered output directory for that base URL

### Requirement: Strict Hugo Validation
The Hugo module SHALL provide a validation function that runs Hugo with strict warning and path checks suitable for CI.

#### Scenario: Valid site passes validation
- **WHEN** a caller validates a valid Hugo site
- **THEN** validation completes successfully

#### Scenario: Invalid site fails validation
- **WHEN** a caller validates a Hugo site that Hugo cannot render
- **THEN** validation fails with Hugo command output

### Requirement: Dagger Native Hugo Tests
The Hugo module SHALL include a Dagger test module that can be run through the repository component test target.

#### Scenario: Hugo tests are discoverable
- **WHEN** the repository test matrix scans module test directories
- **THEN** the Hugo module is eligible because `modules/hugo/tests/dagger.json` exists

#### Scenario: Hugo tests build Docsy fixture
- **WHEN** `make tests module hugo` runs
- **THEN** the tests build and validate the Docsy fixture site through the Hugo module

### Requirement: Hugo Runtime Image Inputs
The Hugo module SHALL expose the standard runtime image inputs for the container used to execute Hugo.

#### Scenario: Caller overrides Hugo image tag
- **WHEN** a caller creates the Hugo module with `image_registry`, `image_repository`, or `image_tag`
- **THEN** the module SHALL use those values when constructing the Hugo execution container

#### Scenario: Caller uses default Hugo image
- **WHEN** a caller creates the Hugo module without overriding runtime image inputs
- **THEN** the module SHALL continue using the prepared Hugo Autoprefixer image defaults

#### Scenario: Hugo runtime image is visible to callers
- **WHEN** CI needs to synchronize Hugo site configuration with the image used to render the site
- **THEN** the required Hugo image tag SHALL be available as a public module input

#### Scenario: Hugo tests use configured runtime image inputs
- **WHEN** the Hugo test module runs direct Hugo module integration checks
- **THEN** direct Hugo module calls SHALL use the test module constructor runtime image inputs
- **AND** direct Hugo module checks SHALL cover npm dependency installation and Go-free site rendering while external content composition stays in the static-site scenario tests

### Requirement: Hugo Container User Input
The Hugo module SHALL expose container execution user configuration through `container_user_id`.

#### Scenario: Caller configures Hugo container user
- **WHEN** a caller creates the Hugo module with `container_user_id`
- **THEN** the Hugo module SHALL run Hugo and mount the site source using that container user ID

#### Scenario: Hugo user_id input is removed
- **WHEN** a caller uses the updated Hugo module API
- **THEN** the public constructor SHALL NOT accept `user_id` for container execution user behavior
- **AND** callers SHALL use `container_user_id` instead

#### Scenario: Hugo image identity remains separate
- **WHEN** a caller configures the Hugo runtime image
- **THEN** image registry, repository, and tag inputs SHALL remain separate from `container_user_id`
