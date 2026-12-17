## MODIFIED Requirements

### Requirement: Helm CI scenario publishes one chart
The `scenarios/helm-ci` scenario SHALL publish a Helm chart supplied through `chart_source` (or scenario-level `source` by default) to an OCI registry using explicit destination and optional version inputs. Release tag ownership and OCI idempotency SHALL follow the same commit-consistency rules as `scenarios/go-ci`.

#### Scenario: Publish one chart
- **WHEN** a caller provides a chart directory and invokes `publish-chart` with an OCI registry URL and omits `git_tag_prefix` or passes `""` (with `skip_git_tag=false`)
- **THEN** the scenario SHALL derive the release tag `v<version>`
- **AND** it SHALL package and push the chart to `oci://<oci_url>/<chart_name>:<version>` through the Helm module
- **AND** it SHALL create and push `v<version>` to `git_remote` and verify the remote tag points to `HEAD`
- **AND** publication failures SHALL fail the scenario function call

#### Scenario: Publish one chart with a chart-scoped Git tag prefix
- **WHEN** a caller invokes `publish-chart` with a non-empty `git_tag_prefix` (such as `charts/appchart`)
- **THEN** the scenario SHALL derive the release tag `<git_tag_prefix>/v<version>`
- **AND** it SHALL reject a non-empty prefix that normalizes to empty (such as `"/"` or whitespace) or produces an invalid Git ref name

#### Scenario: Fail when an existing release tag points to another commit
- **GIVEN** `skip_git_tag` is `false`
- **AND** the derived release tag already exists on `git_remote` pointing to a commit different from `HEAD`
- **WHEN** the caller invokes `publish-chart`
- **THEN** the call SHALL fail with a diagnostic naming the release tag, the actual commit SHA, and the expected `HEAD` SHA
- **AND** it SHALL NOT push the chart to the OCI registry

#### Scenario: Skip when both release tag on HEAD and OCI chart already exist
- **GIVEN** `skip_git_tag` is `false`
- **AND** the derived release tag already points to `HEAD`
- **AND** the chart version is already published in the OCI registry
- **WHEN** the caller invokes `publish-chart`
- **THEN** the scenario SHALL return a successful skip summary without running dependency updates or re-pushing the chart or tag

#### Scenario: Recover partial release when tag points to HEAD but OCI chart is missing
- **GIVEN** `skip_git_tag` is `false`
- **AND** the derived release tag already points to `HEAD`
- **AND** the chart version does not yet exist in the OCI registry
- **WHEN** the caller invokes `publish-chart`
- **THEN** the scenario SHALL package and push the chart to the OCI registry
- **AND** it SHALL reuse the existing Git tag on `HEAD`

#### Scenario: Recover partial release when OCI chart exists but Git tag is missing
- **GIVEN** `skip_git_tag` is `false`
- **AND** the chart version already exists in the OCI registry
- **AND** the derived release tag does not yet exist on `git_remote`
- **WHEN** the caller invokes `publish-chart`
- **THEN** the scenario SHALL NOT run dependency updates or re-push the chart
- **AND** it SHALL create and push the release tag to `git_remote` and verify it points to `HEAD`

#### Scenario: Report published chart when Git tag push fails
- **GIVEN** `skip_git_tag` is `false`
- **AND** the chart is pushed to the OCI registry, but pushing or verifying the Git release tag fails
- **WHEN** the caller invokes `publish-chart`
- **THEN** the call SHALL fail with a diagnostic that reports both the published chart reference and the Git failure

#### Scenario: Publish to a local OCI registry service
- **WHEN** a caller supplies an optional `registry_service` to `publish-chart`
- **THEN** the scenario SHALL bind that service to the Helm runtime container under the OCI registry host so OCI lookup and push target the supplied service

#### Scenario: Publish with registry credentials
- **WHEN** a caller provides registry username and password inputs
- **THEN** the scenario SHALL authenticate through the Helm module before checking `is_already_published`, before running dependency updates, and before pushing
- **AND** the scenario SHALL NOT expose registry secrets in returned output

## ADDED Requirements

### Requirement: Helm CI scenario supports skipping Git tag management
The `scenarios/helm-ci` scenario SHALL accept a `skip_git_tag` boolean flag (default `false`) on `publish-chart` so composite release pipelines where another job owns the Git tag can publish charts idempotently without interacting with Git.

#### Scenario: Publish chart with skip-git-tag enabled
- **GIVEN** the chart version does not yet exist in the OCI registry
- **WHEN** a caller invokes `publish-chart` with `skip_git_tag=true` and no `git_token` (even if `git_tag_prefix` is supplied)
- **THEN** the scenario SHALL ignore `git_tag_prefix`
- **AND** it SHALL package and push the chart to the OCI registry
- **AND** it SHALL NOT invoke the Git module or require `.git` metadata in `source`

#### Scenario: Skip chart push with skip-git-tag when OCI version already exists
- **GIVEN** the chart version already exists in the OCI registry
- **WHEN** a caller invokes `publish-chart` with `skip_git_tag=true`
- **THEN** the scenario SHALL return a successful skip summary naming the OCI chart reference
- **AND** it SHALL NOT run dependency updates, re-push the chart, or invoke the Git module

### Requirement: Helm CI scenario resolves optional-prefix release tags
The `get-chart-release-tag` function SHALL accept an optional `git_tag_prefix` input (default `None`) and return `v<version>` when omitted or `""`, or `<git_tag_prefix>/v<version>` when provided.

#### Scenario: Resolve unprefixed release tag
- **WHEN** a caller invokes `get-chart-release-tag` without `git_tag_prefix` or with `git_tag_prefix=""` for a chart at version `0.2.2`
- **THEN** it SHALL return `v0.2.2`

#### Scenario: Resolve prefixed release tag
- **WHEN** a caller invokes `get-chart-release-tag` with `git_tag_prefix=charts/appchart` for a chart at version `3.2.5`
- **THEN** it SHALL return `charts/appchart/v3.2.5`
