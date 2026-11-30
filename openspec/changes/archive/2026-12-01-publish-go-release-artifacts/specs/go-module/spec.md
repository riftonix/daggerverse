# Go Module Delta Specification

## ADDED Requirements

### Requirement: Cross-compile a Go executable without CGO

The `build` operation SHALL accept an optional `target_platform` of `linux/amd64` or `linux/arm64`. When specified, it SHALL validate and compile the package for that target with CGO disabled and return a `dagger.File` without switching the runtime container's platform.

#### Scenario: Build for AMD64 and ARM64 on one runtime

- **GIVEN** a valid local executable package that builds without CGO
- **WHEN** a caller invokes `build` for each supported target using the same runtime
- **THEN** the two results are Linux executables for their requested architectures.

#### Scenario: Reject an unsupported target

- **WHEN** a caller passes a target outside the supported set
- **THEN** `build` fails with a target platform diagnostic before compiling the package.

## MODIFIED Requirements

### Requirement: Run Go checks independently

The system SHALL expose separate operations to validate an executable package, check formatting, run the root module's tests, and compile one executable. Each operation SHALL run independently, report its own failures, and leave the caller's source unchanged. Operations that load the Go module SHALL require a root `go.mod` and retain Go diagnostics on failure. The `build(package)` operation SHALL return the executable as a `dagger.File`.

#### Scenario: Validate a local executable package

- **WHEN** a caller requests package validation for `.` or a path relative to the source root
- **THEN** validation succeeds only for one `main` package belonging to the root Go module
- **AND** a missing package, a package pattern, or a path outside the source is rejected with a package diagnostic

#### Scenario: Check source formatting

- **WHEN** the caller runs the formatting check
- **THEN** it reports the paths of unformatted Go files outside `.git` and `vendor` without rewriting them

#### Scenario: Run root module tests

- **WHEN** the caller runs the test operation
- **THEN** it runs `go test ./...` from the source root and fails if any selected test fails

#### Scenario: Compile an executable

- **WHEN** the caller invokes `build` for one valid local `main` package without `target_platform`
- **THEN** the module builds it using the selected toolchain's normal CGO and linker settings, with files such as `go:embed` inputs available
- **AND** the returned file is executable and can be explicitly exported by the caller
- **AND** a compilation or linking error fails the operation with a Go diagnostic

#### Scenario: Run module contract tests

- **WHEN** a contributor runs `make tests module go`
- **THEN** a neighboring Dagger test module invokes the Go module's public API through a local dependency
