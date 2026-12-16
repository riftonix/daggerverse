# Design: Align Helm CI Publication Semantics and Add Git Component File Filtering

## Context

`scenarios/go-ci` (`v0.5.0`) and `scenarios/helm-ci` (`v1.4.0`) currently follow divergent publication models:

1. **`go-ci` model (plus JReleaser):**
   - `git_tag_prefix` is optional (`v<version>` by default, `<prefix>/v<version>` when set).
   - Release tag ownership is explicit: `go-ci` checks whether the remote tag points to `HEAD` (failing on a mismatch) and delegates GitHub Release asset upload to `modules/jreleaser` with `skipTag: true` so secondary artifact publication never races or conflicts with tag creation.
   - Artifact idempotency checks the destination registry directly before rebuilding/pushing, allowing clean recovery from partial releases (image pushed without tag, or tag pushed without image).
2. **`helm-ci` current model:**
   - `git_tag_prefix` is mandatory (`ValueError("git_tag_prefix: must not be empty")`).
   - `publish_chart` always runs `git.with_fetched_tags` and returns `skipped: release tag already exists` whenever `git.has_tag(release_tag)` is `True`, without checking what commit the tag points to or whether the chart exists in the OCI registry.
   - `modules/helm` already provides `is_already_published(oci_chart_url, version, insecure)` using `helm show chart oci://<oci_chart_url> --version <version>`, which `helm-ci` does not yet call.

Meanwhile, `modules/git.get_changed_components` selects components whenever any file under a component root changes. In chart monorepos (`helm-shared`), PR CI wants any file change inside a chart to trigger verification, whereas release publication wants only charts whose `Chart.yaml` changed.

## Goals / Non-Goals

### Goals

- Make `scenarios/helm-ci` `publish_chart` and `get_chart_release_tag` behave consistently with `scenarios/go-ci` and JReleaser (`skipTag`) while keeping CLI flags backwards-compatible for a `v1.5.0` release.
- Support both standalone Helm publication (`skip_git_tag=False`, with or without `git_tag_prefix`) and composite release publication (`skip_git_tag=True`, where another job owns `vX.Y.Z`).
- Make `modules/git.get_changed_components` support component-relative file filtering (`component_files`) for `modules/git/v1.1.0`.

### Non-Goals

- Introducing OCI revision annotations into packaged Helm charts (Helm charts are already versioned immutably per SemVer in `Chart.yaml`; checking chart version existence in OCI via `is_already_published` is sufficient and avoids mutating `Chart.yaml`).
- Adding provider-specific logic to `scenarios/helm-ci` or `modules/git`.
- Modifying `scenarios/helm-ci` chart verification or chart synchronization flows.

## Decisions

### Decision 1: Optional `git_tag_prefix` with validated Git tag formatting

- Change `git_tag_prefix` on both `get_chart_release_tag` and `publish_chart` from `str` to `str | None = None`.
- When `git_tag_prefix` is `None` or empty after stripping whitespace/slashes, derive `v<resolved_version>`.
- When `git_tag_prefix` is provided (for example `charts/appchart` or `libs/argocd`), normalize leading/trailing slashes and derive `<normalized_prefix>/v<resolved_version>`.
- Validate the derived Git tag against standard Git ref forbidden rules (rejecting empty components, whitespace, `..`, `@{`, control chars, `.lock` suffixes, leading `-`), matching `scenarios/go-ci/src/go_ci/release.py`.
- Note: Passing an explicit whitespace-only or slash-only non-`None` prefix such as `"/"` or `"   "` SHOULD be rejected rather than silently dropping the prefix, preventing misconfigured caller templates from accidentally pushing unprefixed tags.

### Decision 2: `skip_git_tag: bool = False` (JReleaser `skipTag` pattern)

- Add `skip_git_tag: Annotated[bool, Doc("Skip Git release tag checks and tag push")] = False` to `publish_chart`.
- When `skip_git_tag=True`:
  - `publish_chart` does NOT require `git_token` or a `.git` directory in `source`, and does NOT invoke `modules/git`.
  - `publish_chart` checks OCI existence via `modules/helm.is_already_published`:
    - If already present in OCI → return `skipped: chart already published\nchart: oci://<oci_chart_url>:<resolved_version>`.
    - If absent → push the chart and return `published: <package_name>`.
- Rationale: In composite releases (`kelm`), `publish` (`go-ci`) owns creating and pushing `vX.Y.Z`, and `publish-helm` (`needs: publish`) publishes the chart to OCI. Skipping Git tag operations in `publish-helm` eliminates duplicate Git tag pushes, removes race conditions, and keeps `publish-helm` permissions minimal (`contents: read` would even suffice when separated).

### Decision 3: Unified tag-commit and OCI idempotency matrix when `skip_git_tag=False`

When `skip_git_tag=False`, `publish_chart` follows the exact same state machine as `scenarios/go-ci`:

1. Resolve chart metadata (`name`, `version`) from `chart_source` using `modules/helm.get_chart_metadata()` (applying the explicit `version` override if provided). Reject missing `name` or `version`.
2. Derive `release_tag` via `get_chart_release_tag` and `oci_chart_url = f"{normalized_oci_url}/{chart_name}"`.
3. Fetch tags from `git_remote` with `with_fetched_refs(remote=git_remote, refspecs=["+refs/tags/*:refs/tags/*"], prune=True)` (matching `go-ci` so stale local tags cannot mask remote state) and resolve `commit = (await git.get_head_sha()).strip()`.
4. Check if `release_tag` exists (`release_tag in await git.get_tags(pattern=release_tag)`):
   - If `tag_exists`: resolve `refs/tags/<release_tag>^{commit}` via `git.ensure_ref` and compare with `commit`.
     - If `actual != commit`: **raise `ValueError`** (`release tag refs/tags/<release_tag> points to <actual>, expected commit <commit>`).
5. Build the configured `modules/helm` instance (applying `with_dependency_update` if requested, and `with_registry_login` if credentials are provided — login MUST happen before `is_already_published` so private registries are authenticated).
6. Check `already_published = await chart.is_already_published(oci_chart_url=oci_chart_url, version=resolved_version, insecure=insecure)`.
7. Execute according to the 2x2 matrix:

| `tag_exists` (on `HEAD`) | `already_published` in OCI | Action | Return summary |
|---|---|---|---|
| `True` | `True` | No-op | `skipped: chart and release tag already exist\nchart: oci://<oci_chart_url>:<version>\nrelease tag: <release_tag>` |
| `True` | `False` | `chart.push(...)` (reuse existing tag on `HEAD`) | `published: <package_name>\nrelease tag: <release_tag>` |
| `False` | `True` | Skip `chart.push`, create & push `release_tag`, verify remote tag points to `HEAD` | `reused: oci://<oci_chart_url>:<version>\nrelease tag: <release_tag>` |
| `False` | `False` | `chart.push(...)`, then create & push `release_tag`, verify remote tag points to `HEAD` | `published: <package_name>\nrelease tag: <release_tag>` |

- Note on Dagger caching: Because remote tag lookup and OCI lookup depend on external registry/remote state, apply `@function(cache="never")` (or a fresh attempt marker as in `go-ci`) to `publish_chart` so repeated invocations against changing external state do not return stale cached results within a Dagger session.

### Decision 4: `component_files` filter in `modules/git.get_changed_components`

- Extend `Git.get_changed_components` and `Components.get_changed_components` with:
  ```python
  component_files: Annotated[
      list[str] | None,
      Doc("Optional component-relative file paths or glob patterns that qualify a component as changed"),
  ] = None
  ```
- Normalization & matching rules:
  - When `component_files` is `None` or empty, keep current behavior (any changed file under a component directory qualifies it).
  - When `component_files` is non-empty:
    - Normalize each pattern via `normalize_path` (rejecting empty patterns or `..` escapes).
    - For a discovered `component` and a `changed_file` under `component`, compute the component-relative path:
      - If `component == "."`, relative path is `normalize_path(changed_file)`.
      - Otherwise, strip `f"{component}/"` prefix.
    - A file matches a `component_files` entry if `relative_path == pattern` or `fnmatchcase(relative_path, pattern)`.
    - A component is selected if any changed file inside it matches at least one `component_files` entry.
  - `shared_paths` check remains independent: if any changed file matches `shared_paths`, all components (or `["."]` in `single_component=True` mode) are returned regardless of `component_files`.
  - In `single_component=True` mode without a `shared_paths` match, a changed file matching a `component_root` qualifies `["."]` only if its root-relative path also matches `component_files`.
- Example usage in `helm-shared`:
  ```bash
  dagger -m "$GIT_MODULE" call --silent --json --source=. \
    get-changed-components \
    --base-ref="$BASE" \
    --head-ref="$HEAD" \
    --component-roots='charts/*' \
    --component-roots='libs/*' \
    --component-files='Chart.yaml' \
    --single-component=false
  ```

## Risks / Trade-offs

- **Behavioral tightening in `scenarios/helm-ci/v1.5.0`:**
  - *Risk:* Any existing caller whose workflow triggers `publish-chart` on non-version commits inside a chart directory (such as `helm-shared` before its workflow update) will fail instead of silently skipping.
  - *Mitigation:* Coordinate rollout so `helm-shared` narrows `publish.yaml` to `Chart.yaml` first (or in lockstep with `modules/git/v1.1.0`), before Renovate automerges `scenarios/helm-ci/v1.5.0`.
- **OCI lookup reliability with `helm show chart`:**
  - *Risk:* `modules/helm.is_already_published` catches `dagger.ExecError` and returns `False`, which could theoretically mask a transient auth/network error before `chart.push` runs.
  - *Mitigation:* Immediately after `is_already_published` returns `False`, `chart.push` runs against the same registry and will surface any real auth/network failure cleanly rather than silently succeeding.

## Migration Plan

1. Implement and test `component_files` in `modules/git` (`make tests module git`); release `modules/git/v1.1.0`.
2. Implement and test `publish_chart` and `get_chart_release_tag` changes in `scenarios/helm-ci` (`make tests scenario helm-ci`).
3. Coordinate `riftonix/helm-shared` to update `publish.yaml` to `Chart.yaml`-only discovery (`modules/git/v1.1.0`), then release `scenarios/helm-ci/v1.5.0`.
4. Adopt `scenarios/helm-ci/v1.5.0` in `riftonix/kelm` and `riftonix/helm-shared`.
