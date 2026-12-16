## MODIFIED Requirements

### Requirement: Git module maps changes to components

The Git module SHALL provide changed-component helpers for monorepos and single-component repositories, including optional filtering by component-relative file paths or glob patterns.

#### Scenario: Get changed components in a monorepo

- **WHEN** a caller provides component roots and changed files without `component_files`
- **THEN** `get_changed_components` SHALL return every component whose files changed

#### Scenario: Filter changed components by component-relative files

- **GIVEN** a monorepo where `charts/appchart/Chart.yaml` and `libs/common/README.md` changed between `base_ref` and `head_ref`
- **WHEN** a caller invokes `get_changed_components` with `component_roots=["charts/*", "libs/*"]` and `component_files=["Chart.yaml"]`
- **THEN** `get_changed_components` SHALL return `["charts/appchart"]`
- **AND** it SHALL NOT include `libs/common`

#### Scenario: Filter changed components by component-relative glob patterns

- **GIVEN** a monorepo where `charts/appchart/templates/deployment.yaml`, `charts/nested/templates/sub/deployment.yaml`, and `libs/common/README.md` changed
- **WHEN** a caller invokes `get_changed_components` with `component_files=["templates/*.yaml"]`
- **THEN** `get_changed_components` SHALL return `["charts/appchart"]`
- **AND** it SHALL NOT include `charts/nested` because `*` stays within a single path segment
- **WHEN** a caller invokes `get_changed_components` with `component_files=["templates/**/*.yaml"]`
- **THEN** `get_changed_components` SHALL return `["charts/appchart", "charts/nested"]`

#### Scenario: Shared path affects all components

- **WHEN** a changed file matches a configured `shared_paths` entry (even when `component_files` is set and no `component_files` entry changed)
- **THEN** `get_changed_components` SHALL return all discovered components

#### Scenario: Single-component repository changed

- **WHEN** a caller uses single-component mode and matching files changed
- **THEN** `get_changed_components` SHALL return `["."]`

#### Scenario: Single-component repository with component_files filter

- **WHEN** a caller uses `single_component=true` with `component_files`
- **THEN** `component_files` patterns SHALL be evaluated relative to the returned component `"."` (the repository root)
- **AND** `get_changed_components` SHALL return `["."]` only when a changed file under `component_roots` matches `component_files` relative to the repository root or when a `shared_paths` entry changed

#### Scenario: Reject invalid component_files patterns

- **WHEN** a caller supplies an empty, whitespace-only, absolute (leading `/`), trailing-slash, `.`, empty-segment (`//`), or parent-escaping (`..`) entry in `component_files`
- **THEN** `get_changed_components` SHALL fail with a clear validation error

#### Scenario: Discover components

- **WHEN** a caller provides component root patterns
- **THEN** `get_components` SHALL return matching component roots in a stable sorted order
