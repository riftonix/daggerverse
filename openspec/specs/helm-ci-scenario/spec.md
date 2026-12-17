# helm-ci-scenario Specification

## Purpose
Describe the current Helm CI scenario behavior for portable chart verification,
OCI chart publication, and upstream chart synchronization.

## Requirements

### Requirement: Helm CI scenario verifies one chart
The `scenarios/helm-ci` scenario SHALL verify a Helm chart directory supplied explicitly by the caller through the public input named `source`.

#### Scenario: Verify one chart
- **WHEN** a caller provides a Helm chart directory through the scenario-level `source` input and invokes `verify-chart`
- **THEN** the scenario SHALL run Helm lint through the Helm module
- **AND** it SHALL run Helm template through the Helm module
- **AND** lint or template failures SHALL fail the scenario function call

#### Scenario: Verify one chart with values
- **WHEN** a caller provides an optional values file or release name
- **THEN** the scenario SHALL pass those inputs to the Helm template operation

### Requirement: Helm CI scenario publishes one chart
The `scenarios/helm-ci` scenario SHALL publish a Helm chart supplied through `chart_source` (or scenario-level `source` by default) to an OCI registry using `target_oci_url` (normalizing an optional `oci://` prefix) and optional version inputs. Release tag ownership and OCI idempotency SHALL follow the same commit-consistency rules as `scenarios/go-ci`.

#### Scenario: Publish one chart
- **WHEN** a caller provides a chart directory and invokes `publish-chart` with `target_oci_url` and omits `git_tag_prefix` or passes `""` (with `skip_git_tag=false`)
- **THEN** the scenario SHALL derive the release tag `v<version>`
- **AND** it SHALL package and push the chart to `oci://<target_oci_url>/<chart_name>:<version>` through the Helm module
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

### Requirement: Helm CI scenario repackages overlay charts onto a base OCI chart
Both `verify-chart` and `publish-chart` SHALL accept an optional `base_chart_oci_url` input (default empty) to repackage an overlay chart onto a base OCI Helm chart before verification or publication.

#### Scenario: Repackage overlay chart for verification or publication
- **WHEN** a caller invokes `verify-chart` or `publish-chart` with `base_chart_oci_url` specifying `[oci://]<registry>/<repository>:<version>`
- **THEN** the scenario SHALL pull and untar the base chart at the specified version (using `insecure` and `registry_service` when supplied)
- **AND** it SHALL merge `Chart.yaml` by preserving base `dependencies` and replacing `apiVersion`, `name`, `description`, `type`, `version`, `appVersion`, `home`, `icon`, `sources`, `keywords`, `maintainers`, and `annotations` from the overlay, dropping any of those fields omitted by the overlay
- **AND** it SHALL deep-merge `values.yaml` with overlay values taking precedence on conflicts
- **AND** it SHALL copy remaining overlay files over the base chart directory
- **AND** it SHALL skip `helm dependency update` and run the standard verification or publication pipeline on the merged chart

#### Scenario: Reject invalid base chart OCI reference or overlay dependencies
- **WHEN** a caller supplies a `base_chart_oci_url` without an explicit `<registry>/<repository>:<version>` tag, or an overlay `Chart.yaml` declaring `dependencies`
- **THEN** the scenario SHALL fail before verification or publication with a validation error

### Requirement: Helm CI scenario supports per-chart matrix validation
The `scenarios/helm-ci` scenario SHALL verify one chart directory per invocation so provider workflows can isolate changed charts in separate matrix jobs.

#### Scenario: Verify a chart selected by a provider matrix
- **WHEN** a provider workflow discovers changed components through `modules/git.get_changed_components`
- **THEN** each matrix job SHALL supply one returned chart directory through the Helm CI scenario-level `source` input
- **AND** it SHALL invoke `verify-chart` without a secondary chart path input

#### Scenario: Verify a selected library chart
- **WHEN** the scenario-level `source` is a library chart
- **THEN** `verify-chart` SHALL lint the chart and skip templating

#### Scenario: Skip charts without required metadata
- **WHEN** the selected chart has no chart name or version in `Chart.yaml`
- **THEN** the scenario SHALL skip that chart
- **AND** it SHALL include a returned message explaining that required metadata is missing

### Requirement: Helm CI scenario remains CI-provider portable
The `scenarios/helm-ci` scenario SHALL avoid CI-provider-specific trigger, branch, tag, and changed-path policy.

#### Scenario: Caller controls diff inputs
- **WHEN** a CI workflow wants to verify changed charts
- **THEN** the workflow SHALL provide target branch and path inputs to the scenario
- **AND** the scenario SHALL NOT inspect GitHub Actions, GitLab CI, or other provider event environment variables

#### Scenario: Caller controls publish timing
- **WHEN** a CI workflow decides whether publication should run
- **THEN** the scenario SHALL only publish when called with explicit publish inputs
- **AND** the scenario SHALL NOT parse provider-specific release events

### Requirement: Helm CI scenario hides implementation module object types
The `scenarios/helm-ci` scenario SHALL compose implementation modules internally while exposing a module-neutral public API.

#### Scenario: Compose scenario with independent Helm or Git module versions
- **WHEN** a caller uses the released Helm CI scenario and also depends on different released Helm or Git module versions in their own scenario
- **THEN** the Helm CI scenario public API SHALL remain usable through stable inputs and outputs
- **AND** the Helm CI scenario SHALL NOT require the caller to pass or consume Helm or Git module object types

### Requirement: Helm CI scenario documents CI integration pattern
The `scenarios/helm-ci` README SHALL describe how CI systems call Helm verification and publication workflows.

#### Scenario: Read scenario documentation
- **WHEN** a user reads the Helm CI scenario README
- **THEN** it SHALL show examples using `dagger -m ./scenarios/helm-ci`
- **AND** it SHALL explain that CI provider workflows own event rules, branch selection, changed-path selection, and publish timing

### Requirement: Helm CI scenario has Dagger-native tests
The `scenarios/helm-ci` scenario SHALL have Dagger-native tests that validate public scenario behavior through its public API.

#### Scenario: Run Helm CI scenario tests
- **WHEN** a user or CI runs `make tests scenario helm-ci`
- **THEN** the scenario test module SHALL run its aggregate `all` function
- **AND** the tests SHALL call the scenario through a local Dagger dependency

#### Scenario: Test changed chart verification
- **WHEN** changed chart verification behavior is implemented or moved
- **THEN** the same implementation step SHALL add or update Dagger-native tests for that behavior
- **AND** the tests SHALL verify merge-base diff behavior so base-branch drift does not trigger unrelated chart checks

### Requirement: Helm CI Runtime Image Inputs
The Helm CI scenario SHALL expose runtime image inputs for the Helm, Git, and Updatecli modules it composes.

#### Scenario: Caller configures Helm runtime image
- **WHEN** a caller invokes Helm chart verification or publication through the Helm CI scenario
- **THEN** the scenario SHALL use `helm_image_registry`, `helm_image_repository`, and `helm_image_tag` when creating the Helm module

#### Scenario: Caller configures Git runtime image
- **WHEN** a caller publishes a chart through the Helm CI scenario
- **THEN** the scenario SHALL use `git_image_registry`, `git_image_repository`, and `git_image_tag` when creating the Git module for release tag operations

#### Scenario: Caller configures Updatecli runtime image
- **GIVEN** a caller provides `updatecli_image_registry`, `updatecli_image_repository`, `updatecli_image_tag`, or `updatecli_container_user_id`
- **WHEN** the caller runs any chart sync function
- **THEN** the scenario SHALL pass those values to the Updatecli module
- **AND** the default runtime image SHALL provide Updatecli, Helm, git, and Python with PyYAML

#### Scenario: Single-chart workflow does not require Git image inputs
- **WHEN** a caller invokes `verify-chart` for one chart directory
- **THEN** Git runtime image inputs SHALL remain available on the scenario API
- **AND** the scenario SHALL NOT invoke the Git module for verification

#### Scenario: Runtime inputs do not expose module object types
- **WHEN** callers configure Helm CI runtime images
- **THEN** they SHALL pass primitive image input values
- **AND** the scenario SHALL NOT require callers to pass Helm, Git, or Updatecli module object values

### Requirement: Helm CI scenario chart sync configuration
The system SHALL read chart sync configuration from the YAML file at `config_path` in `source` (default `updatecli/values.yaml`), and the pin of each component from `<config directory>/pins/<component id>.json`. The configuration SHALL define the upstream registry, the default version filter, shared exclusions, shared rewrite rules, the repository `home` URL, and a map of components keyed by component ID. A pin SHALL record the synchronized upstream `version` and OCI manifest `digest`.

#### Scenario: Component uses defaults
- **GIVEN** a component `common` declared as an empty entry
- **WHEN** the caller runs any chart sync function
- **THEN** the scenario SHALL treat `libs/common` as the component directory, `nuc-common` as the upstream chart name, and `upstream.versionfilter` as the version filter
- **AND** it SHALL read the pin from `updatecli/pins/common.json`

#### Scenario: Component overrides defaults
- **GIVEN** a component that declares `path`, `upstream`, `versionfilter`, `exclude`, or `rewrite`
- **WHEN** the scenario synchronizes the component
- **THEN** `path`, `upstream`, and `versionfilter` SHALL replace the defaults
- **AND** `exclude` SHALL be added to `upstream.exclude`
- **AND** `rewrite` rules SHALL be applied after the shared rules

#### Scenario: Caller selects components
- **GIVEN** a caller passes the `components` input with one or more component IDs
- **WHEN** the caller runs any chart sync function
- **THEN** the scenario SHALL process only the selected components
- **AND** an omitted or empty `components` input SHALL select every component

### Requirement: Helm CI scenario chart sync configuration validation
The system SHALL validate the chart sync configuration and pins before running any pipeline, and SHALL fail with one message that names every invalid item.

#### Scenario: Missing configuration values
- **GIVEN** a configuration without `upstream.registry`, `upstream.versionfilter`, `home`, or `components`
- **WHEN** the caller runs any chart sync function
- **THEN** the call SHALL fail and name each missing key

#### Scenario: Unsafe component
- **GIVEN** a component whose ID does not match `[a-z0-9][a-z0-9-]*`, or whose `path` is not `charts/<name>` or `libs/<name>`
- **WHEN** the caller runs any chart sync function
- **THEN** the call SHALL fail and name the component

#### Scenario: Missing or invalid pin
- **GIVEN** a component whose pin file is missing, is a symbolic link, or lacks a semantic `version` or a `sha256` `digest`
- **WHEN** the caller runs any chart sync function
- **THEN** the call SHALL fail and name the component

#### Scenario: Unsupported version filter
- **GIVEN** a version filter that is not a space-separated list of `=`, `>`, `>=`, `<`, or `<=` comparisons with `MAJOR.MINOR.PATCH` versions
- **WHEN** the caller runs any chart sync function
- **THEN** the call SHALL fail and name the component and filter

#### Scenario: Unknown selected component
- **GIVEN** a caller selects a component ID that the configuration does not declare
- **WHEN** the caller runs any chart sync function
- **THEN** the call SHALL fail and name the unknown ID

### Requirement: Helm CI scenario chart sync component independence
The system SHALL treat each component as one independent synchronization unit with its own pipeline, working branch, and pull request, and SHALL NOT encode any order between components.

#### Scenario: One component fails
- **GIVEN** one selected component cannot be synchronized
- **WHEN** the caller runs the pull request update function
- **THEN** the other components SHALL still be synchronized and proposed
- **AND** the function call SHALL fail and report the failed component

#### Scenario: Component does not depend on sibling versions
- **GIVEN** a component whose chart depends on another component
- **WHEN** the scenario synchronizes the component
- **THEN** the result SHALL NOT depend on the pinned or published version of the other component

### Requirement: Helm CI scenario chart sync version selection
The system SHALL select the highest upstream version from the OCI tags of the upstream chart that is a stable `MAJOR.MINOR.PATCH` semantic version and satisfies every comparison of the component version filter. It SHALL propose an update only when the selected version is greater than the pinned version.

#### Scenario: Newer version matches the filter
- **GIVEN** a component pinned to `1.0.4` with filter `>=1.0.0 <2.0.0` and upstream tags `1.0.4`, `1.0.5`, and `2.0.0`
- **WHEN** the scenario synchronizes the component
- **THEN** it SHALL synchronize the component to `1.0.5`

#### Scenario: Tags that are not stable versions
- **GIVEN** upstream tags that include signature tags such as `sha256-<hex>.sig` and prerelease tags such as `1.1.0-rc.1`
- **WHEN** the scenario selects a version
- **THEN** it SHALL ignore those tags

#### Scenario: Component is up to date
- **GIVEN** a component whose pinned version is equal to or greater than the highest matching upstream version
- **WHEN** the scenario synchronizes the component
- **THEN** it SHALL leave the component directory and pin unchanged
- **AND** it SHALL NOT propose a change for that component

#### Scenario: No version matches the filter
- **GIVEN** an upstream chart without any tag that matches the component filter
- **WHEN** the scenario synchronizes the component
- **THEN** the component SHALL fail and name the chart and filter

#### Scenario: Registry is unreachable
- **GIVEN** the upstream registry cannot be reached or rejects anonymous tag listing
- **WHEN** the scenario synchronizes the component
- **THEN** the component SHALL fail instead of being skipped

### Requirement: Helm CI scenario chart sync package integrity
The system SHALL verify that the pulled pinned package has the pinned OCI manifest digest and that both pulled packages declare the requested chart name and version, and SHALL record the digest of the selected package in the pin.

#### Scenario: Pinned digest does not match
- **GIVEN** an upstream package whose digest differs from the pinned `digest`
- **WHEN** the scenario synchronizes the component
- **THEN** the component SHALL fail without writing the component directory or pin

#### Scenario: Pin is updated
- **GIVEN** a component synchronized to a new version
- **WHEN** the scenario writes the result
- **THEN** the pin SHALL contain the selected `version` and the OCI manifest `digest` of the selected package

### Requirement: Helm CI scenario chart sync merge
The system SHALL merge the upstream changes between the pinned and the selected package into the component directory, keep local fork edits, and change only the component directory and its pin.

#### Scenario: Upstream adds, changes, deletes, and renames files
- **GIVEN** an upstream package that added, changed, deleted, and renamed files since the pinned version
- **WHEN** the scenario synchronizes the component
- **THEN** the component directory SHALL contain those upstream changes
- **AND** files that exist only in the fork, and local edits that do not conflict, SHALL be kept

#### Scenario: Merge conflict
- **GIVEN** an upstream change that conflicts with a local fork edit
- **WHEN** the scenario synchronizes the component
- **THEN** the component SHALL fail without writing the component directory or pin

#### Scenario: Chart version collision
- **GIVEN** a merge result that changes the component files but keeps the local `Chart.yaml` `version`
- **WHEN** the scenario synchronizes the component
- **THEN** the component SHALL fail with a message that requires manual resolution of the version collision

#### Scenario: Vendored dependencies are not merged
- **GIVEN** a component directory with a `charts/` directory or `Chart.lock`
- **WHEN** the scenario synchronizes the component
- **THEN** it SHALL neither read nor write those paths

#### Scenario: Unsafe package content
- **GIVEN** an upstream package or component directory that contains symbolic links or `.git` metadata
- **WHEN** the scenario synchronizes the component
- **THEN** the component SHALL fail without writing the component directory or pin

### Requirement: Helm CI scenario chart sync exclusions and rewrites
The system SHALL remove excluded chart-relative paths from both upstream packages and SHALL rewrite UTF-8 files of both packages before merging, in this order: `https://github.com/nixys/<upstream>` to `<home>/tree/master/<path>` for every component, the shared rules, each upstream chart name to its component ID, and the component rules.

#### Scenario: Exclusion matches exact paths
- **GIVEN** an exclusion `LICENSE` and upstream files `LICENSE` and `LICENSE.txt`
- **WHEN** the scenario synchronizes the component
- **THEN** `LICENSE` SHALL be excluded and `LICENSE.txt` SHALL be kept

#### Scenario: Literal, regular expression, and file-scoped rules
- **GIVEN** a rule with `from`, a rule with `regex`, and a rule limited by `file`
- **WHEN** the scenario rewrites a package
- **THEN** it SHALL replace the literal `from` text, replace Python regular expression `regex` matches, and apply a `file` rule only to that chart-relative path

#### Scenario: Binary files
- **GIVEN** an upstream file that is not valid UTF-8
- **WHEN** the scenario rewrites a package
- **THEN** the file SHALL be left unchanged

### Requirement: Helm CI scenario chart sync preview and local synchronization
The system SHALL expose a manifest function that returns the rendered Updatecli manifest, a preview function that reports pending component updates without modifying files, and a local synchronization function that returns `source` with the selected components synchronized. The preview and local synchronization functions SHALL run without SCM access or credentials.

#### Scenario: Preview pending updates
- **GIVEN** components with newer upstream versions
- **WHEN** the caller runs the preview function
- **THEN** the report SHALL name each outdated component with its pinned and selected versions
- **AND** no file in `source` SHALL be modified

#### Scenario: Synchronize locally
- **GIVEN** components with newer upstream versions
- **WHEN** the caller runs the local synchronization function
- **THEN** the returned directory SHALL contain the synchronized component directories and pins

#### Scenario: Render the pull request manifest
- **GIVEN** a caller passes `repository` and `branch` to the manifest function
- **WHEN** the scenario renders the manifest
- **THEN** it SHALL return one pipeline per selected component with pipeline ID `upstream-<component id>`
- **AND** the rendered manifest SHALL NOT contain token values

### Requirement: Helm CI scenario chart sync runtime container
The system SHALL expose a function that returns the Updatecli runtime container used by the chart sync functions, and a function that replaces it with a caller-provided container. The chart sync functions SHALL run Updatecli in the replaced container, with the helper, the manifest, and secrets added to it.

#### Scenario: Default runtime container
- **GIVEN** a caller has not replaced the runtime container
- **WHEN** the caller requests the runtime container
- **THEN** the scenario SHALL return a container from the configured Updatecli runtime image with `source` as the working tree

#### Scenario: Caller binds a service to the runtime container
- **GIVEN** a caller takes the runtime container, binds a registry service to it under an alias, and passes the result back to the scenario
- **WHEN** the caller runs any chart sync function
- **THEN** the helper SHALL reach the bound service under that alias

### Requirement: Helm CI scenario chart sync pull request proposal
The system SHALL expose an update function that takes `github_token` as a secret, `repository` as `owner/name`, and `branch`, and creates or updates one pull request per changed component against `branch` from the working branch `updatecli_<branch>_upstream-<component id>`.

#### Scenario: Component changed upstream
- **GIVEN** a component with a newer upstream version
- **WHEN** the caller runs the update function
- **THEN** a pull request against `branch` SHALL contain only the component directory changes and the pin change
- **AND** a later run for the same component SHALL update the same pull request

#### Scenario: Built-in CI token
- **GIVEN** the caller passes a GitHub Actions built-in token with contents and pull request write permissions
- **WHEN** the caller runs the update function
- **THEN** the scenario SHALL create commits and pull requests without any other credential
- **AND** the token value SHALL NOT appear in returned output

#### Scenario: Nothing changed upstream
- **GIVEN** every selected component is up to date
- **WHEN** the caller runs the update function
- **THEN** no pull request SHALL be created or updated

### Requirement: Helm CI scenario chart sync remains CI-provider portable
The system SHALL leave scheduling, pull request CI triggering, review, merge order, and merging to the caller workflow.

#### Scenario: Caller runs updates
- **GIVEN** a caller workflow that runs the update function
- **WHEN** the scenario creates or updates pull requests
- **THEN** the scenario SHALL NOT trigger CI workflows, enable auto-merge, or merge pull requests
- **AND** it SHALL NOT inspect CI provider event environment variables

### Requirement: Helm CI scenario chart sync Dagger tests
The system SHALL verify chart sync behavior in the `scenarios/helm-ci/tests` Dagger test module using local registry and repository fixtures and no credentials.

#### Scenario: Run chart sync tests
- **GIVEN** the Helm CI scenario test module
- **WHEN** a user or CI runs `make tests scenario helm-ci`
- **THEN** the aggregate test SHALL cover configuration validation, version selection, digest verification, merge, conflict, version collision, exclusions, rewrites, preview, local synchronization, and rendered pull request manifests
- **AND** any failed check SHALL fail the test run

### Requirement: Helm CI Container User Inputs
The Helm CI scenario SHALL expose prefixed container execution user inputs for the Helm and Git modules it composes.

#### Scenario: Caller configures Helm container user through Helm CI
- **WHEN** a caller invokes Helm chart verification or publication through Helm CI with `helm_container_user_id`
- **THEN** the scenario SHALL pass that value to the Helm module as `container_user_id`

#### Scenario: Caller configures Git container user through Helm CI
- **WHEN** a caller publishes a chart through Helm CI with `git_container_user_id`
- **THEN** the scenario SHALL pass that value to the Git module as `container_user_id`

#### Scenario: Helm CI does not expose generic user_id
- **WHEN** a caller uses the updated Helm CI scenario API
- **THEN** the scenario SHALL NOT expose a generic `user_id` input for Helm or Git execution
- **AND** callers SHALL use prefixed inputs for the tool they need to configure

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
