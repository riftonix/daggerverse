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
- When `git_tag_prefix` is `None` or `""` (empty string, e.g. `--git-tag-prefix=""`), treat the prefix as omitted and derive `v<resolved_version>`.
- When `git_tag_prefix` is a non-empty string (for example `charts/appchart` or `/charts/appchart/`):
  - Reject values that become empty after stripping whitespace and slashes (such as `"/"` or `"   "`), preventing misconfigured caller templates from accidentally pushing unprefixed tags.
  - Otherwise strip leading/trailing slashes and derive `<normalized_prefix>/v<resolved_version>`.
- Validate the derived Git tag against standard Git ref forbidden rules (rejecting empty components, whitespace, `..`, `@{`, control chars, `.lock` suffixes, leading `-`), matching `scenarios/go-ci/src/go_ci/release.py`.

### Decision 2: `skip_git_tag: bool = False` (JReleaser `skipTag` pattern)

- Add `skip_git_tag: Annotated[bool, Doc("Skip Git release tag checks and tag push")] = False` to `publish_chart`.
- When `skip_git_tag=True`:
  - `publish_chart` ignores `git_tag_prefix` (does not derive or validate a release tag), does NOT require `git_token` or a `.git` directory in `source`, and does NOT invoke `modules/git`.
  - `publish_chart` still validates `Chart.yaml` (`name`, `version`), configures `registry_service` (if supplied), authenticates the Helm module before OCI lookup, and checks OCI existence via `modules/helm.is_already_published`:
    - If already present in OCI → skip `with_dependency_update` and `chart.push`, returning `skipped: chart already published\nchart: oci://<oci_chart_url>:<resolved_version>`.
    - If absent → apply `with_dependency_update` (if requested), push the chart, and return `published: <package_name>`.
- Rationale: In composite releases (`kelm`), `publish` (`go-ci`) owns creating and pushing `vX.Y.Z`, and `publish-helm` (`needs: publish`) publishes the chart to OCI. Skipping Git tag operations in `publish-helm` eliminates duplicate Git tag pushes, removes race conditions, and keeps `publish-helm` permissions minimal (`contents: read` would even suffice when separated).

### Decision 3: Unified tag-commit, OCI idempotency, caching, and local registry service

Add `registry_service: Annotated[dagger.Service | None, Doc("Optional OCI registry service for local publication")] = None` to `publish_chart` (matching `scenarios/go-ci`), enabling end-to-end local publication and Dagger-native tests against an ephemeral OCI registry.

When `skip_git_tag=False`, `publish_chart` follows the same state machine as `scenarios/go-ci` (except it does NOT require `has_clean_worktree()` in `v1.5.0` to remain backwards-compatible with existing callers and test fixtures that keep untracked files in `source`):

1. Validate `oci_url`, paired `registry_login`/`registry_password`, `git_remote`, and `Chart.yaml` presence in `chart_source`.
2. Resolve chart metadata (`name`, `version`) from `chart_source` using `modules/helm.get_chart_metadata_json()` (applying the explicit `version` override if provided). Reject missing `name` or `version`.
3. Derive `release_tag` via `get_chart_release_tag` and `oci_chart_url = f"{normalized_oci_url}/{chart_name}"`.
4. Build a fresh Git snapshot (writing a per-attempt marker `.git/dagger-release-attempt` with `uuid4().hex`, matching `scenarios/go-ci`), fetch tags from `git_remote` with `with_fetched_refs(remote=git_remote, refspecs=["+refs/tags/*:refs/tags/*"], prune=True)`, and resolve `commit = (await git.get_head_sha()).strip()`.
5. Check if `release_tag` exists (`release_tag in await git.get_tags(pattern=release_tag)`):
   - If `tag_exists`: resolve `refs/tags/<release_tag>^{commit}` via `git.ensure_ref` and compare with `commit`.
     - If `actual != commit`: **raise `ValueError`** (`release tag refs/tags/<release_tag> points to <actual>, expected commit <commit>`).
6. Build the configured `modules/helm` instance:
   - Attach a per-attempt cache-busting env var (`DAGGER_OCI_LOOKUP_ID = uuid4().hex`) via `chart.with_container(...)`.
   - If `registry_service` is provided, bind it to the Helm container under the hostname extracted from `oci_url` (without port), clear proxy variables, and set `NO_PROXY`/`no_proxy` for that host/port.
   - Apply `with_registry_login` (if credentials are provided) **before** `is_already_published` (and before `with_dependency_update`, so both OCI lookups and private OCI chart dependencies are authenticated).
   - Do **not** run `with_dependency_update` before `is_already_published`; dependency updates are only needed if `chart.push` will execute.
7. Check `already_published = await chart.is_already_published(oci_chart_url=oci_chart_url, version=resolved_version, insecure=insecure)`.
8. Execute according to the 2x2 matrix (applying `with_dependency_update` only on branches where `chart.push` runs):

| `tag_exists` (on `HEAD`) | `already_published` in OCI | Action | Return summary |
|---|---|---|---|
| `True` | `True` | No-op | `skipped: chart and release tag already exist\nchart: oci://<oci_chart_url>:<version>\nrelease tag: <release_tag>` |
| `True` | `False` | `[dependency update]`, `chart.push(...)` (reuse existing tag on `HEAD`) | `published: <package_name>\nrelease tag: <release_tag>` |
| `False` | `True` | Skip `chart.push`, create & push `refs/tags/<release_tag>`, verify remote tag points to `HEAD` | `reused: oci://<oci_chart_url>:<version>\nrelease tag: <release_tag>` |
| `False` | `False` | `[dependency update]`, `chart.push(...)`, then create & push `refs/tags/<release_tag>`, verify remote tag points to `HEAD` | `published: <package_name>\nrelease tag: <release_tag>` |

- **Post-push tag verification and error reporting:** Do not use `git.ensure_pushed_tag` (which only checks tag existence via `ls-remote --exit-code` and does not verify the target commit SHA). Instead, match `scenarios/go-ci`: run `git.create_tag(tag=release_tag).push_tag(tag=f"refs/tags/{release_tag}", remote=git_remote)`, then inspect `git ls-remote --tags -- <git_remote> refs/tags/<release_tag> refs/tags/<release_tag>^{}` (with `DAGGER_TAG_LOOKUP_ID = uuid4().hex`) and assert the peeled commit equals `HEAD`. If tag creation/push/verification fails after `chart.push` succeeded, raise `RuntimeError` reporting both the published chart package and the Git diagnostic.
- **Dagger caching:** Apply **both** `@function(cache="never")` on `publish_chart` **and** per-attempt cache busters on the inner Git (`.git/dagger-release-attempt`, `DAGGER_TAG_LOOKUP_ID`) and Helm (`DAGGER_OCI_LOOKUP_ID`) containers. `@function(cache="never")` alone only prevents caching the outer function result and would still serve stale cached `git fetch` or `helm show chart` container executions within the same Dagger session.

### Decision 4: `component_files` filter in `modules/git.get_changed_components`

- Extend `Git.get_changed_components` and `Components.get_changed_components` with:
  ```python
  component_files: Annotated[
      list[str] | None,
      Doc("Optional component-relative file paths or POSIX glob patterns that qualify a component as changed"),
  ] = None
  ```
- **Pattern validation & normalization (dedicated validator, not `normalize_path`):**
  - `modules/git/src/git/paths.py:normalize_path` maps empty/whitespace/slash strings to `"."` and preserves `..`, so `component_files` MUST use dedicated validation before matching.
  - When `component_files` is `None` or empty, keep current behavior (any changed file under a component directory qualifies it).
  - When `component_files` is non-empty, validate each entry:
    - Reject empty or whitespace-only entries, NUL bytes (`\0`), absolute paths (leading `/`), trailing `/`, `"."`, empty path segments (`//`), or any `".."` segment (for example `../Chart.yaml` or `templates/../Chart.yaml`).
    - Strip repeated leading `./` prefixes (for example `./Chart.yaml` → `Chart.yaml`).
- **POSIX glob matching semantics (`PurePosixPath.full_match`):**
  - `modules/git` targets Python `>=3.13`, so use standard-library `PurePosixPath(relative_path).full_match(pattern)` (matching GitHub Actions `paths`, `dorny/paths-filter`, and `matching_component_root` in `components.py`):
    - `*` matches within a **single path segment** and does NOT cross `/` (`templates/*.yaml` matches `templates/deployment.yaml`, not `templates/nested/deployment.yaml`).
    - `**` matches **zero or more directories** (`templates/**/*.yaml` matches both `templates/deployment.yaml` and `templates/nested/deployment.yaml`; `**/*.yaml` matches any depth).
    - Exact paths like `Chart.yaml` match only at the component root (not `sub/Chart.yaml`).
- **Universal component-relative invariant:**
  - `component_files` patterns are ALWAYS evaluated relative to the **returned component path**:
    - In multi-component mode (`single_component=False`): for a discovered `component` and a normalized `changed_file`:
      - If `component == "."`: `relative_path = normalized_file`.
      - Otherwise: only consider files where `normalized_file.startswith(f"{component}/")` (never treat `normalized_file == component` as a file inside the component), then `relative_path = normalized_file.removeprefix(f"{component}/")`.
      - Select `component` if any such `relative_path` matches at least one `component_files` entry.
    - In single-component mode (`single_component=True`): the returned component is `"."` (the repository root), so without a `shared_paths` match, a changed file matching `component_roots` qualifies `["."]` only if its repository-root-relative path (`normalized_file`) matches `component_files` (for example `Chart.yaml` for a root chart, or `charts/kelm/Chart.yaml` / `**/Chart.yaml` for a nested chart). Callers targeting a single nested chart who want `component_files=["Chart.yaml"]` can pass `component_roots=["charts/kelm"]` with `single_component=False` to receive `["charts/kelm"]`.
  - `shared_paths` check remains independent: if any changed file matches `shared_paths`, all components (or `["."]` in `single_component=True` mode) are returned regardless of `component_files`.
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
- **Plain-HTTP registry auth in local tests:**
  - *Note:* `modules/helm.with_registry_login` does not currently accept `--plain-http`. Local `registry_service` tests in `scenarios/helm-ci/tests/` can exercise unauthenticated plain-HTTP OCI publish/skip/recovery end-to-end while registry credential pairing validation remains covered directly (without expanding this change into `modules/helm`).

## Migration Plan

1. Implement and test `component_files` in `modules/git` (`make tests module git`); release `modules/git/v1.1.0`.
2. Implement and test `publish_chart` and `get_chart_release_tag` changes in `scenarios/helm-ci` (`make tests scenario helm-ci`).
3. Coordinate `riftonix/helm-shared` to update `publish.yaml` to `Chart.yaml`-only discovery (`modules/git/v1.1.0`), then release `scenarios/helm-ci/v1.5.0`.
4. Adopt `scenarios/helm-ci/v1.5.0` in `riftonix/kelm` and `riftonix/helm-shared`.
