## ADDED Requirements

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

## MODIFIED Requirements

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

## REMOVED Requirements

### Requirement: No Runtime Npm Install in Normal Build
**Reason:** Npm installation is now the required mechanism for obtaining the site's lockfile-pinned theme dependencies.

**Migration:** Commit `package.json` and `package-lock.json` in the site root and declare `@docsy/theme` as a dependency.

### Requirement: Hugo Module Preparation
**Reason:** Hugo Module initialization and dependency resolution require Go and conflict with the Go-free site contract.

**Migration:** Remove site and content-module Go metadata, obtain themes through npm, and compose external content through the static-site scenario.

### Requirement: Content Module Path Neutrality
**Reason:** Content composition moves from Hugo Modules to the static-site scenario.

**Migration:** Keep source content path-neutral and pass it to the static-site scenario as an explicit content mount.

### Requirement: Multiple Hugo Module Roots
**Reason:** Independent Go-backed Hugo module roots are no longer prepared by the Hugo module.

**Migration:** Pass each external source directory directly to the static-site scenario with its source and target paths.
