# Upgrade to Dagger 1.0.0 Design

## Context

`github.com/riftonix` contains 10 repositories:

- 1 Dagger module/scenario collection: `riftonix/daggerverse` (11 modules + 4 scenarios + 15 sibling `tests/` modules = 30 `dagger.json` manifests).
- 6 consumer repositories running Dagger in GitHub Actions: `helm-shared`, `kelm`, `kafgres`, `helmorph`, `riftonix.github.io`, and `container-images`.
- 3 repositories without Dagger CI: `terraform-shared`, `metromaly`, and `.github`.

All 7 Dagger-using repositories currently install Dagger via `dagger/dagger-for-github@v8.4.1` with `DAGGER_VERSION` pinned to `0.21.x` (`0.21.9` to `0.21.12`) and track Dagger updates via Repology (`manjaro_stable/dagger`).

Dagger `v1.0.0` (released 2026-12-21) changes three things that directly affect this rollout:

1. **Workspace and module manifest split (`dagger.toml` + `dagger-module.toml`):** New 1.0 Python modules use `dagger.io/sdk/python` (`v1.14.2`) with committed `sdk/entrypoint/` files. Converting legacy `dagger.json` modules without rewriting Python imports (`from dagger import dag` -> `from dagger_clients.core import core`) forces `global-client = true`, which commits full `sdk/src/dagger_global/` and `clients/core/` trees into every module.
2. **Removal of `dagger publish`:** `internal/cmd/dagger` in `v1.0.0` no longer defines `publish`. In `v0.21.12`, `dagger publish` only performed `PUT https://daggerverse.dev/crawl` with form field `ref=<repo>/<subpath>@<commit-or-ref>`. Live `https://daggerverse.dev/publish` still exposes `<form hx-put="/crawl">` with field `ref`.
3. **CLI command reorganization and global `--engine` flag:** `dagger call` is deprecated in favor of `dagger api call`, while `dagger api call -m <ref>` is the canonical 1.0 form (`dagger/dagger-for-github@v8.4.1` installs `v1.0.0` cleanly when `version: 1.0.0` is passed). In addition, Dagger `1.0.0` defines `--engine` as a global inherited flag (`internal/cmd/dagger/flags.go:712`), which collides with `scenarios/static-site`'s `engine` parameter (`Error: flag already exists: engine`). An AST audit of all 15 modules and scenarios in `daggerverse` confirmed `scenarios/static-site` (`verify_site` and `render_site`) is the only collision in the repository.

## Goals / Non-Goals

**Goals:**

- Upgrade CI Dagger CLI across all 7 Dagger-enabled `riftonix` repositories to `1.0.0` without breaking any repository during rollout.
- Replace Repology (`manjaro_stable/dagger`) with GitHub Releases (`dagger/dagger`) in Renovate across all 7 repositories using a strict regex that filters out monorepo SDK/Helm chart releases and prereleases.
- Simplify `riftonix.github.io/renovate.json` to match `kelm/renovate.json` while preserving grouped updates for `@docsy/theme` and `ghcr.io/riftonix/container-images/hugo-autoprefixer`.
- Standardize Dagger CLI invocations on `dagger ... api call` across workflows, Makefiles, and documentation.
- Restore automated `daggerverse.dev` reindexing in `daggerverse` `publish.yaml` and `release.yaml` using `curl PUT https://daggerverse.dev/crawl`.
- Keep `daggerverse` modules in legacy `dagger.json` format aligned on `engineVersion: v1.0.0` with zero committed generated SDK bloat.

**Non-Goals:**

- Migrating `daggerverse` to `dagger.toml`, `dagger-module.toml`, `dagger.lock`, or committed `sdk/entrypoint/` files.
- Refactoring 41 Python files in `daggerverse` from `dag.*` to `dagger_clients.core` and per-dependency clients.
- Migrating consumer repositories to local `dagger.toml` workspaces.
- Changing repositories that do not use Dagger (`terraform-shared`, `metromaly`, `.github`).

## Decisions

### 1. Roll out consumer repositories before bumping `daggerverse` `engineVersion`

Dagger `1.0.0` CLI runs `0.21.x` `dagger.json` modules in compatibility mode, whereas `0.21.x` CLI refuses to load any module declaring `engineVersion: v1.0.0`. Therefore:

- **Stage 1** updates `DAGGER_VERSION: 1.0.0`, Renovate datasource, and `dagger ... api call` in the 6 consumer repositories first while they still reference existing `0.21.x` `daggerverse` tags.
- **Stage 2** updates `daggerverse` itself (`engineVersion: v1.0.0`, `DAGGER_VERSION: 1.0.0`, `curl` reindexing, `api call`, Renovate, and docs).

Alternative considered: migrate `daggerverse` first and tag new releases. Rejected because Renovate automerge in consumer repositories could pull a `v1.0.0`-requiring `daggerverse` tag onto a `0.21.x` CI runner and break builds.

### 2. Stay on legacy `dagger.json` in `daggerverse` for Phase 1

Dagger `1.0.0` retains full runtime support for `dagger.json` modules via the built-in legacy Python runtime (emitting only a migration notice). Keeping `dagger.json` avoids committing 30 copies of bulky `sdk/src/dagger_global/` and `clients/core/` directories under `global-client = true`.

When a future change migrates `daggerverse` to `dagger-module.toml`, it should move directly to native `dagger_clients.core` (`global-client = false`, `generateLibraries = false`) so only minimal `sdk/entrypoint/` files are committed.

### 3. Replace `dagger publish` with `curl PUT https://daggerverse.dev/crawl`

Because `dagger publish` was removed in `v1.0.0`, both `.github/workflows/publish.yaml` and `.github/workflows/release.yaml` in `daggerverse` will replace `uses: dagger/dagger-for-github@v8.4.1` (`verb: publish`) with a `curl` step:

```bash
curl -fsS -X PUT \
  --data-urlencode "ref=github.com/riftonix/daggerverse/${COMPONENT_PATH}@${REF}" \
  https://daggerverse.dev/crawl
```

- In `publish.yaml`, `REF` is `${{ github.sha }}` (matching the exact behavior of `dagger publish` in `v0.21.12`).
- In `release.yaml`, `REF` is `${{ github.ref_name }}` (indexing the released tag directly, e.g. `modules/git/v1.2.0`).
- Neither workflow needs `DAGGER_VERSION`, `dagger/dagger-for-github`, or `DAGGER_CLOUD_TOKEN` anymore.
- `scripts/check_dagger_version.py` scans `.github/workflows/*.y*ml` for `DAGGER_VERSION:` lines and ignores workflows without one, so keeping `DAGGER_VERSION: 1.0.0` in `ci.yaml` keeps version alignment checks working with zero breakage.

Alternative considered: delete `publish.yaml` and `release.yaml` entirely. Rejected because automatic `daggerverse.dev` reindexing on push/tag is still desired while the `/crawl` endpoint remains active.

### 4. Strict GitHub Releases extraction in Renovate for `dagger/dagger`

`github.com/dagger/dagger` publishes multiple release tag streams in the same repository (`v1.0.0`, `sdk/python/v1.0.0`, `sdk/go/v1.0.0`, `helm/chart/v1.0.0`, `v1.0.0-beta.34`). Every Renovate rule tracking Dagger CLI or `engineVersion` MUST use:

- `datasource`: `github-releases`
- `depName`: `dagger/dagger`
- `versioning`: `semver`
- `extractVersion`: `^v?(?<version>[0-9]+\.[0-9]+\.[0-9]+)$`

Specific repository formats:

- **Annotation-based consumers** (`helm-shared`, `kelm`, `kafgres`, `helmorph`, `riftonix.github.io`):
  ```yaml
  # renovate: datasource=github-releases depName=dagger/dagger versioning=semver extractVersion=^v?(?<version>[0-9]+\.[0-9]+\.[0-9]+)$
  DAGGER_VERSION: 1.0.0
  ```
  The existing `customManagers` regex in those repositories already captures optional `versioning=` and `extractVersion=` attributes.
- **Custom manager consumers** (`daggerverse`, `container-images`):
  Update `customManagers` in `renovate.json` to set `depNameTemplate: "dagger/dagger"`, `datasourceTemplate: "github-releases"`, `versioningTemplate: "semver"`, and `extractVersionTemplate: "^v?(?<version>[0-9]+\\.[0-9]+\\.[0-9]+)$"`.

### 5. Simplify `riftonix.github.io/renovate.json` with preserved Hugo/Docsy grouping

`riftonix.github.io/renovate.json` currently diverges from `kelm/renovate.json` with extra `packageRules`, `enabledManagers`, `labels`, `dependencyDashboard`, `prConcurrentLimit`, `prHourlyLimit`, and `rangeStrategy`. It also hardcodes `"manjaro_stable/dagger"` in its `dagger toolchain` rule and uses a slightly different `STATIC_SITE_MODULE` regex (`(?<version>v.*)` instead of `v(?<version>.*)`).

We align `riftonix.github.io/renovate.json` 1-for-1 with `kelm/renovate.json` (including the second `matchStrings` pattern `v?(?<currentValue>[0-9][^/\\s]*)` and updating `STATIC_SITE_MODULE` annotations to `extractVersion=^scenarios/static-site/v(?<version>.*)$`), while retaining the single `packageRule` that groups `@docsy/theme` and `ghcr.io/riftonix/container-images/hugo-autoprefixer` (`groupName: "hugo docsy site"`) so Docsy theme updates and Hugo runtime image bumps land together in one PR.

### 6. Adopt `dagger api call` immediately and rename `static-site` `engine` -> `site_engine`

All consumer workflows, `container-images/Makefile`, `daggerverse/.github/workflows/ci.yaml`, `daggerverse/Makefile`, and `daggerverse` documentation examples move from `dagger ... call` to `dagger api call ...`. In `helm-shared/.github/workflows/updatecli.yaml`, `--github-token=env:GITHUB_TOKEN` is also normalized to `--github-token=env://GITHUB_TOKEN` for consistency with all other workflows and Dagger 1.0 secret URI docs.

In `scenarios/static-site`, the `engine` argument of `verify_site` and `render_site` is renamed to `site_engine` (`--site-engine`) with no backwards-compatibility alias (keeping `engine` even as a deprecated optional parameter would still fail Cobra flag registration in Dagger `1.0.0` with `Error: flag already exists: engine`). After releasing the updated `scenarios/static-site` tag, `riftonix.github.io` updates its `STATIC_SITE_MODULE` ref and switches `--engine=hugo` to `--site-engine=hugo`.

## Risks / Trade-offs

- **Legacy notice noise in logs:** Dagger `1.0.0` prints `No workspace config found, inferring from dagger.json.` when loading `dagger.json` modules. This is non-fatal and expected until the future workspace migration change. Ensure any `dagger ... api call --silent --json` consumers (`ci.yaml` and `Makefile` JSON matrix outputs) are verified so stderr notices do not pollute stdout JSON.
- **`daggerverse.dev/crawl` endpoint stability:** `/crawl` is an undocumented web endpoint used by `daggerverse.dev` itself and previously by `dagger publish`. If Dagger later changes or retires `/crawl`, `publish.yaml` and `release.yaml` will need to be adjusted or removed.
- **Local stale `sdk/` directories in `daggerverse`:** Ignored local `sdk/` directories from `0.20.x`/`0.21.x` runs (`modules/helm/sdk`, `modules/hugo/sdk`, `scenarios/static-site/sdk` and their `tests/sdk`) should be cleaned locally before testing under `v1.0.0`.
- **Consumer `container-images` major automerge policy:** `container-images/renovate.json` sets `automerge: false` on major updates, which does not block our manual PR to `1.0.0` and remains desirable for future major updates.

## Migration Plan

1. **Stage 1 (Consumer repositories - parallel PRs):**
   - Open PRs in `helm-shared`, `kelm`, `kafgres`, `helmorph`, `riftonix.github.io`, and `container-images` updating `DAGGER_VERSION: 1.0.0`, Renovate Dagger datasource to `github-releases` (`dagger/dagger`), `riftonix.github.io/renovate.json` alignment, and `dagger ... api call`.
   - Verify CI passes in each consumer repository on Dagger `1.0.0` (including JSON output parsing in `helm-shared` and `container-images`).
   - Merge all 6 consumer PRs.
2. **Stage 2 (`riftonix/daggerverse`):**
   - Pull latest `master` into the local workspace and remove any ignored stale `sdk/` directories.
   - Update all 30 `dagger.json` files (`engineVersion: "v1.0.0"`), `.github/workflows/ci.yaml`, `.github/workflows/publish.yaml`, `.github/workflows/release.yaml`, `Makefile`, `renovate.json`, and documentation examples.
   - Verify `make check-dagger-version`, `make lint-check`, `make format-check`, `make openspec-validate`, and Dagger tests under `v1.0.0`.
   - Merge PR to `master` and verify `publish.yaml` (`curl PUT https://daggerverse.dev/crawl`) succeeds.
3. **Rollback:**
   - Per consumer repository: revert the single PR to return to `0.21.x` CLI and `dagger call`.
   - For `daggerverse`: revert the PR before tagging any `v1.0.0` module releases.
