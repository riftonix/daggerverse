# Align Helm CI Publication Semantics and Add Git Component File Filtering

## Why

### Initial Requirements and Drivers

Application repositories such as `riftonix/kelm` bundle a Helm chart alongside a Go operator and release both artifacts together under one shared version and Git tag (`vX.Y.Z`). At the same time, monorepos such as `riftonix/helm-shared` publish many independently versioned charts under `charts/*` and `libs/*`. Both kinds of repositories should reuse `scenarios/helm-ci` and `modules/git` with consistent, predictable release semantics across `daggerverse` scenarios.

### Current Solution

- `scenarios/helm-ci` requires a non-empty `git_tag_prefix` for `get-chart-release-tag` and `publish-chart`, always producing `<prefix>/v<version>`. Callers releasing a single repository chart under a standard `v<version>` tag cannot omit the prefix.
- `scenarios/helm-ci` `publish-chart` always attempts to fetch and push a Git tag and uses `git.has_tag(release_tag)` as its sole idempotency check. It neither verifies whether the existing tag points to `HEAD` nor checks whether the chart version already exists in the OCI registry (even though `modules/helm` already exposes `is_already_published`).
- Because `publish-chart` silently returns `skipped: release tag already exists` whenever any tag with the same name exists:
  - It diverges from `scenarios/go-ci`, which fails when an existing release tag points to a commit other than `HEAD` and performs idempotent retry when the tag points to `HEAD`.
  - It cannot participate in a composite release (such as `go-ci` followed by `helm-ci` sharing tag `vX.Y.Z`): once `go-ci` pushes `vX.Y.Z`, `helm-ci` sees the tag and skips pushing the chart to OCI.
  - It hides forgotten `Chart.yaml` version bumps behind a silent `skipped` status.
- `modules/git` `get_changed_components` selects any component whenever any file inside its directory changes. Monorepos like `helm-shared` cannot ask `get_changed_components` to select only components where `Chart.yaml` changed during release discovery, which causes non-release edits (README, tests, comments) in a mixed commit to be passed into `publish-chart`.

### Business Problems

- Application repositories with a bundled Helm chart cannot reuse `scenarios/helm-ci` cleanly without inventing artificial tag prefixes or risking skipped chart uploads on shared release tags.
- Operators and CI maintainers face inconsistent tag-conflict semantics across `go-ci` and `helm-ci`, making release failures and retries harder to reason about.
- Monorepo chart release pipelines either rely on silent tag-skip behavior to absorb non-version edits or must add custom shell/`jq` post-processing on top of `modules/git`.

## What Changes

### Goals

- Align `scenarios/helm-ci` `publish-chart` release-tag validation, OCI idempotency, and partial-release recovery with `scenarios/go-ci` and JReleaser (`skipTag`) semantics, targeting `scenarios/helm-ci/v1.5.0`.
- Make `git_tag_prefix` optional in `get-chart-release-tag` and `publish-chart` so bare `v<version>` tags are supported alongside prefixed monorepo tags.
- Add `skip_git_tag` to `publish-chart` so callers whose release tag is owned by another job (such as `go-ci`) can publish charts idempotently without touching Git tags.
- Extend `modules/git` `get_changed_components` with an optional component-relative file filter (`component_files`), targeting `modules/git/v1.1.0`.

### Scope

- **`scenarios/helm-ci` (`v1.5.0`):**
  - Make `git_tag_prefix` optional (`str | None = None`) on `get_chart_release_tag` and `publish_chart`, producing `v<version>` when omitted or empty (`""`) and `<prefix>/v<version>` when set, rejecting non-empty prefixes that normalize to empty (such as `"/"` or whitespace) or produce invalid Git ref names (matching `scenarios/go-ci`).
  - Add `skip_git_tag: bool = False` on `publish_chart`. When `True`, ignore `git_tag_prefix`, skip all Git module invocations (`with_fetched_refs`, tag checks, tag creation/push), and rely on OCI registry lookup (`modules/helm.is_already_published`) for idempotency.
  - Add optional `registry_service: dagger.Service | None = None` on `publish_chart` (matching `scenarios/go-ci`) so local OCI registries can be bound for local publication and Dagger-native tests.
  - When `skip_git_tag` is `False`, align release-tag and OCI semantics with `scenarios/go-ci`:
    - Fetch remote tags with a fresh attempt marker and resolve `HEAD` commit SHA.
    - If `release_tag` exists on a commit other than `HEAD`, fail with a diagnostic naming the tag, actual commit, and expected `HEAD`.
    - Authenticate via `with_registry_login` (when credentials are supplied) before checking OCI publication via `modules/helm.is_already_published` (with a per-attempt cache buster), and run `with_dependency_update` only when a push is actually required:
      - Chart already in OCI and tag already on `HEAD` → return `skipped`.
      - Chart already in OCI and tag missing → skip `helm push`, create and push the missing tag, and verify the remote tag points to `HEAD` (recovering partial release).
      - Chart absent in OCI and tag already on `HEAD` → push the chart and reuse the existing tag (recovering partial release).
      - Both absent → push the chart, then create and push the tag, and verify the remote tag points to `HEAD`.
  - Update `scenarios/helm-ci/tests`, `scenarios/helm-ci/README.md`, and `docs/how-to/run-helm-checks-through-helm-ci.md`.
- **`modules/git` (`v1.1.0`):**
  - Add optional `component_files: list[str] | None = None` to `get_changed_components` to restrict component selection to components that have at least one changed file matching a component-relative POSIX path or glob pattern (`*` single-segment, `**` recursive, for example `Chart.yaml` or `templates/**/*.yaml`).
  - Preserve existing behavior when `component_files` is omitted or empty; keep `shared_paths` override semantics intact.
  - Update `modules/git/tests`, `modules/git/README.md`, and `docs/reference/git.md`.

### Non-Goals

- Changing `verify-chart` or `sync-charts*` functions in `scenarios/helm-ci`.
- Changing `scenarios/go-ci` or `modules/jreleaser`.
- Adding OCI annotation revision checks inside Helm charts in this iteration (Helm chart OCI artifacts are verified by `<oci_url>/<chart_name>:<version>` existence via `modules/helm.is_already_published`).
- Requiring a `v2.0.0` major release for `scenarios/helm-ci`: the public CLI flags are strictly backwards-compatible, and the stricter tag-commit conflict behavior is coordinated with `riftonix/helm-shared` narrowing its publication workflow to `Chart.yaml` prior to releasing `scenarios/helm-ci/v1.5.0`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `helm-ci-scenario`: Optional `git_tag_prefix`, `skip_git_tag` mode, OCI-aware idempotency, and `go-ci`-aligned existing-tag commit verification in `publish-chart` and `get-chart-release-tag`.
- `git-module`: Optional component-relative file filtering (`component_files`) in `get_changed_components`.

## Impact

### Users and Business Processes

- Single-application repositories (`kelm`) can publish their Helm chart under the same `vX.Y.Z` release lifecycle as their Go application using one `dagger call` with `--skip-git-tag`, without inventing tag prefixes.
- Monorepos (`helm-shared`) can filter release discovery to `Chart.yaml` cleanly via `modules/git` and benefit from strict conflict detection if a chart version was not bumped.
- Release retries behave consistently across `go-ci` and `helm-ci`.

### Systems and Components

- `scenarios/helm-ci/src/helm_ci/main.py`, `scenarios/helm-ci/tests/`, `scenarios/helm-ci/README.md`, `docs/how-to/run-helm-checks-through-helm-ci.md`.
- `modules/git/src/git/main.py`, `modules/git/src/git/components.py`, `modules/git/tests/`, `modules/git/README.md`, `docs/reference/git.md`.
- Downstream rollout order:
  1. Narrow `riftonix/helm-shared` `.github/workflows/publish.yaml` to `Chart.yaml` (compatible with both `v1.4.0` and `v1.5.0`, preventing Renovate automerge on `1.x` from failing on non-release edits).
  2. Release `modules/git/v1.1.0` and `scenarios/helm-ci/v1.5.0` from `daggerverse`.
  3. Adopt `scenarios/helm-ci/v1.5.0` in `riftonix/kelm` and `modules/git/v1.1.0` + `scenarios/helm-ci/v1.5.0` in `riftonix/helm-shared`.
