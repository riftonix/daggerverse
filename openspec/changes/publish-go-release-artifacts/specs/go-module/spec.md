# Go Module Delta Specification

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

- **WHEN** the caller invokes `build` for one valid local `main` package
- **THEN** the module builds it using the selected toolchain's normal CGO and linker settings, with files such as `go:embed` inputs available
- **AND** the returned file is executable and can be explicitly exported by the caller
- **AND** a compilation or linking error fails the operation with a Go diagnostic

#### Scenario: Run module contract tests

- **WHEN** a contributor runs `make tests module go`
- **THEN** a neighboring Dagger test module invokes the Go module's public API through a local dependency
