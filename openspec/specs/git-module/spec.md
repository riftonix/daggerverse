## Purpose

Define the restored Git Dagger module contract for provider-neutral CI workflows.

## Requirements

### Requirement: Git module exposes a tested provider-neutral CI API

The Git module SHALL expose provider-neutral Dagger functions for CI workflows using Git refs, SHAs, paths, remotes, and credentials as inputs.

#### Scenario: Use Git module outside a specific CI provider

- **WHEN** a caller provides repository source and explicit Git refs or SHAs
- **THEN** the Git module SHALL compute results without requiring GitHub-specific, GitLab-specific, or Bitbucket-specific environment variables

#### Scenario: Public function names use verbs

- **WHEN** a public Git module function is added or renamed
- **THEN** the function name SHALL start with an action verb such as `get`, `has`, `with`, `create`, `push`, or `ensure`
- **AND** chainable state-transforming functions SHALL use `with_*` names and return an updated Git object

### Requirement: Git module has Dagger-native tests

The Git module SHALL have a neighboring Dagger test module that validates public Git behavior through the module public API.

#### Scenario: Run Git module tests

- **WHEN** a user or CI runs `make tests module git`
- **THEN** the Git test module SHALL run its aggregate `all` function
- **AND** the tests SHALL call the parent Git module through a local Dagger dependency

#### Scenario: Implement Git module feature

- **WHEN** a Git module feature is implemented
- **THEN** the same implementation step SHALL add or update Dagger-native tests for that feature

### Requirement: Git module fetches refs and tags

The Git module SHALL provide fetch functions that make required refs and tags available inside the module container.

#### Scenario: Fetch refs for CI diff

- **WHEN** a caller calls `with_fetched_refs` with a remote and one or more refspecs
- **THEN** the module SHALL fetch those refs into the repository
- **AND** subsequent ref resolution and diff functions SHALL be able to use the fetched refs

#### Scenario: Fetch tags for release checks

- **WHEN** a caller calls `with_fetched_tags`
- **THEN** the module SHALL fetch tags from the selected remote
- **AND** tag listing and tag lookup functions SHALL include fetched remote tags

#### Scenario: Unshallow repository for history-dependent CI checks

- **WHEN** a caller calls `with_unshallow`
- **THEN** the module SHALL ensure the repository has full history when the repository is shallow
- **AND** the module SHALL leave already full-history repositories usable for subsequent Git functions

#### Scenario: Ensure required ref exists

- **WHEN** a caller calls `ensure_ref` for a missing ref
- **THEN** the module SHALL fail with a clear error that identifies the missing ref

### Requirement: Git module resolves repository metadata

The Git module SHALL expose functions for common repository metadata needed by CI.

#### Scenario: Get commit identifiers

- **WHEN** a caller requests the current commit identifiers
- **THEN** the module SHALL provide `get_head_sha` for the full `HEAD` SHA
- **AND** `get_short_commit_sha` for a configurable short SHA

#### Scenario: Get current ref metadata

- **WHEN** a caller requests current ref metadata
- **THEN** the module SHALL provide functions such as `get_current_branch`, `get_current_ref`, `get_remote_url`, and `get_default_branch`

#### Scenario: Check repository state

- **WHEN** a caller needs to verify the working tree state
- **THEN** the module SHALL provide functions such as `get_status_porcelain` and `has_clean_worktree`

### Requirement: Git module computes merge bases and changed files

The Git module SHALL provide reliable diff primitives for pull request, branch, and release workflows.

#### Scenario: Get merge base

- **WHEN** a caller provides `base_ref` and `head_ref`
- **THEN** `get_merge_base` SHALL return the merge-base commit shared by those refs

#### Scenario: Get changed files

- **WHEN** a caller provides `base_ref`, `head_ref`, and optional path filters
- **THEN** `get_changed_files` SHALL return changed file paths between those refs
- **AND** the caller SHALL be able to configure Git diff filters

#### Scenario: Get changed directories

- **WHEN** a caller provides `base_ref`, `head_ref`, and optional path filters
- **THEN** `get_changed_dirs` SHALL return unique changed directories at the requested depth or scope

#### Scenario: Check whether paths changed

- **WHEN** a caller provides paths and two refs
- **THEN** `has_changes` SHALL return whether any matching path changed between the refs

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

### Requirement: Git module manages tags for CI releases

The Git module SHALL provide tested tag functions for release and publication workflows.

#### Scenario: List and check tags

- **WHEN** a caller requests tags
- **THEN** `get_tags` SHALL return matching tags
- **AND** `has_tag` SHALL return whether a tag exists

#### Scenario: Get latest matching tag

- **WHEN** a caller requests the latest tag for a pattern
- **THEN** `get_latest_tag` SHALL return the latest matching tag according to the selected sort mode

#### Scenario: Get tags pointing at a ref

- **WHEN** a caller requests tags pointing at a ref
- **THEN** `get_tags_pointing_at` SHALL return tags that point at that ref

#### Scenario: Create and push tag

- **WHEN** a caller creates and pushes a tag
- **THEN** `create_tag` SHALL create the tag locally
- **AND** `push_tag` SHALL push the tag to the selected remote

### Requirement: Git module configures portable authentication

The Git module SHALL support portable Git authentication for hosts such as GitHub, GitLab, and Bitbucket.

#### Scenario: Configure HTTPS token authentication

- **WHEN** a caller provides an HTTPS token secret and remote host
- **THEN** `with_https_token_auth` SHALL configure Git operations for that host without exposing the token in returned output

#### Scenario: Configure SSH key authentication

- **WHEN** a caller provides an SSH private key secret and known hosts data
- **THEN** `with_ssh_key_auth` SHALL configure Git SSH operations without exposing the key in returned output

### Requirement: Git module documentation matches implementation

The Git module README and repository documentation SHALL describe the actual public API and supported CI patterns.

#### Scenario: Read Git module documentation

- **WHEN** a user reads `modules/git/README.md`
- **THEN** every documented public function SHALL exist in the module implementation
- **AND** examples SHALL use verb-based function names

### Requirement: Git Container User Input

The Git module SHALL expose container execution user configuration through `container_user_id`.

#### Scenario: Caller configures Git container user

- **WHEN** a caller creates the Git module with `container_user_id`
- **THEN** the Git module SHALL run Git operations and set repository/auth file ownership using that container user ID

#### Scenario: Git user_id input is removed

- **WHEN** a caller uses the updated Git module API
- **THEN** the public constructor SHALL NOT accept `user_id` for container execution user behavior
- **AND** callers SHALL use `container_user_id` instead

#### Scenario: Git domain users keep names

- **WHEN** a caller creates annotated tags or configures Git identity
- **THEN** inputs such as `user_name` and `user_email` SHALL keep their Git-domain names
- **AND** they SHALL NOT be renamed to `container_user_id`
