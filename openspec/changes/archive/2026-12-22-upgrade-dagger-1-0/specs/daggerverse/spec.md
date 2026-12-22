## MODIFIED Requirements

### Requirement: Scenario publication workflow

The repository SHALL trigger Daggerverse reindexing for modules and scenarios through GitHub Actions without relying on the removed `dagger publish` CLI command.

#### Scenario: Publish all scenarios on default branch push
- **WHEN** changes are pushed to the default branch
- **THEN** GitHub Actions SHALL discover modules under `modules/<module-name>` and scenarios under `scenarios/<scenario-name>` with Dagger module metadata
- **AND** GitHub Actions SHALL trigger `daggerverse.dev` reindexing for each discovered component via HTTP `PUT https://daggerverse.dev/crawl` referencing the pushed commit SHA

#### Scenario: Publish one scenario from release tag
- **WHEN** a tag matching `modules/<module-name>/vX.Y.Z` or `scenarios/<scenario-name>/vX.Y.Z` is pushed
- **THEN** GitHub Actions SHALL trigger `daggerverse.dev` reindexing only for the named component via HTTP `PUT https://daggerverse.dev/crawl` referencing the pushed tag
- **AND** the workflow SHALL fail clearly if the tag references an unknown module or scenario

### Requirement: Dagger version alignment

The repository SHALL align legacy Dagger module metadata (`dagger.json`) and CI workflows that install Dagger on the repository Dagger version.

#### Scenario: Dagger module metadata is updated
- **WHEN** Dagger module metadata is updated
- **THEN** all `modules/**/dagger.json` and `scenarios/**/dagger.json` manifests SHALL use the repository-aligned `engineVersion`
- **AND** every GitHub Actions workflow declaring `DAGGER_VERSION` SHALL match that same version

#### Scenario: Workflows without Dagger CLI do not break alignment checks
- **WHEN** a workflow such as `publish.yaml` or `release.yaml` uses HTTP reindexing instead of installing Dagger CLI and omits `DAGGER_VERSION`
- **THEN** `make check-dagger-version` SHALL validate alignment using the workflows that declare `DAGGER_VERSION` and SHALL succeed when aligned

### Requirement: Source Input Documentation

The repository documentation SHALL describe `source` as the standard public input for primary source trees in new and updated modules and scenarios.

#### Scenario: Read source input guidance
- **WHEN** a user reads repository documentation for calling or authoring Dagger modules and scenarios
- **THEN** the documentation SHALL explain that `source` identifies the caller-provided input tree
- **AND** examples SHALL use `dagger -m <module-or-scenario> api call --source=<dir> <function> ...`

#### Scenario: Provider CI policy remains outside source input
- **WHEN** a CI provider workflow calls a module or scenario with `source`
- **THEN** provider-specific event selection, checkout policy, preview URL derivation, publication, cleanup, and comments SHALL remain outside the module or scenario contract
- **AND** `source` SHALL NOT imply provider event or checkout behavior

## ADDED Requirements

### Requirement: Dagger Renovate datasource

Renovate configuration for Dagger CLI and module `engineVersion` updates SHALL use GitHub Releases from `dagger/dagger` instead of Repology.

#### Scenario: Track Dagger releases without matching monorepo sub-releases
- **WHEN** Renovate checks for new Dagger versions in `daggerverse`
- **THEN** both the `dagger.json` `engineVersion` custom manager and the `.github/workflows/*.yaml` `DAGGER_VERSION` custom manager SHALL use `datasourceTemplate: "github-releases"` and `depNameTemplate: "dagger/dagger"`
- **AND** both managers SHALL use `versioningTemplate: "semver"` and `extractVersionTemplate: "^v?(?<version>[0-9]+\\.[0-9]+\\.[0-9]+)$"` so `sdk/*/v*`, `helm/chart/v*`, and prerelease tags are ignored

### Requirement: Dagger 1.0 CLI invocation syntax

Repository automation and documentation SHALL use the Dagger 1.0 `api call` subcommand syntax instead of the deprecated top-level `call` alias.

#### Scenario: Invoke Dagger functions from Makefile and CI
- **WHEN** `Makefile` targets or GitHub Actions workflows invoke a Dagger module or scenario function
- **THEN** the command SHALL use `dagger ... api call ...`
- **AND** structured `--json` outputs read by CI SHALL remain clean valid JSON under Dagger `1.0.0`

### Requirement: Legacy module manifest retention during Dagger 1.0 adoption

During Dagger `1.0.0` Phase 1 adoption, the repository SHALL keep legacy `dagger.json` manifests rather than committing generated SDK libraries under `dagger.toml` and `dagger-module.toml`.

#### Scenario: Module layout remains clean in Git
- **WHEN** modules and scenarios are updated to `engineVersion: v1.0.0`
- **THEN** each module and test module SHALL keep its `dagger.json` manifest
- **AND** generated SDK directories SHALL remain ignored by Git until a dedicated workspace and native client migration change is executed
