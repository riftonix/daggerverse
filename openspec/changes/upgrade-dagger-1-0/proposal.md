# Upgrade Organization CI and Daggerverse to Dagger 1.0.0

## Why

Dagger `v1.0.0` was released on 2026-12-21, and the `riftonix` GitHub organization currently runs Dagger `0.21.x` across `daggerverse` and six consumer repositories. In addition, all Dagger-enabled repositories still track Dagger CLI and module `engineVersion` updates through Repology (`manjaro_stable/dagger`), which lags behind official upstream GitHub releases and couples CI updates to a downstream distro package.

Upgrading to Dagger `1.0.0` introduces three immediate operational requirements:

- The `dagger publish` CLI command was removed in `v1.0.0`, which breaks `daggerverse/.github/workflows/publish.yaml` and `daggerverse/.github/workflows/release.yaml` as soon as `DAGGER_VERSION` moves to `1.0.0`.
- Dagger `1.0.0` introduced a global `--engine` CLI flag that collides with the `engine` argument of `scenarios/static-site` (`verify_site` and `render_site`), causing Dagger `1.0.0` to fail with `Error: flag already exists: engine` even when `--engine` is omitted.
- Dagger `1.0.0` CLI runs legacy `0.x` `dagger.json` modules in compatibility mode, while `0.21.x` CLI refuses to load modules whose `engineVersion` is `v1.0.0`. Consumer repositories therefore must upgrade their CI Dagger CLI to `1.0.0` before consuming `v1.0.0`-aligned `daggerverse` modules.

At the same time, migrating `daggerverse`'s 30 Python modules to the new `dagger.toml` / `dagger-module.toml` entrypoint layout in Phase 1 with `global-client = true` would require committing generated `sdk/src/dagger_global/` and `clients/core/` sources into every module. Keeping modules in the supported legacy `dagger.json` format for now allows the organization to adopt Dagger `1.0.0`, move Renovate to GitHub Releases, modernize CLI invocation syntax to `dagger ... api call`, and fix `daggerverse.dev` reindexing without bloating the repository with temporary generated bindings.

## What Changes

- **Stage 1 (Consumer Repositories - 6 repos):**
  - Update `DAGGER_VERSION` to `1.0.0` in GitHub Actions workflows across `helm-shared`, `kelm`, `kafgres`, `helmorph`, `riftonix.github.io`, and `container-images`.
  - Switch the Renovate datasource for Dagger from `repology` (`manjaro_stable/dagger`) to `github-releases` (`dagger/dagger`) with `versioning=semver` and strict `extractVersion=^v?(?<version>[0-9]+\.[0-9]+\.[0-9]+)$` so monorepo releases (`sdk/*/v*`, `helm/chart/v*`) and prereleases (`v1.0.0-beta.*`) are ignored.
  - Align `riftonix.github.io/renovate.json` with `kelm/renovate.json` while keeping the `hugo docsy site` `packageRule` that groups `@docsy/theme` and `ghcr.io/riftonix/container-images/hugo-autoprefixer` updates together, and align the `STATIC_SITE_MODULE` `extractVersion` pattern to strip the leading `v` consistently with other consumer repositories.
  - Update CLI invocations from deprecated `dagger ... call` to canonical `dagger ... api call` in consumer workflows and `container-images/Makefile`, and normalize `--github-token=env:GITHUB_TOKEN` to `env://GITHUB_TOKEN` in `helm-shared/.github/workflows/updatecli.yaml`.
- **Stage 2 (`riftonix/daggerverse`):**
  - Retain legacy `dagger.json` module manifests (no `dagger.toml` / `dagger-module.toml` migration and no committed generated `sdk/` files in this change).
  - Align `DAGGER_VERSION` to `1.0.0` in `.github/workflows/ci.yaml` and `"engineVersion"` to `"v1.0.0"` across all 30 `dagger.json` manifests under `modules/` and `scenarios/` (including `tests/`).
  - Replace removed `dagger publish` (`verb: publish` in `dagger/dagger-for-github`) in `.github/workflows/publish.yaml` and `.github/workflows/release.yaml` with direct HTTP reindexing requests (`curl -fsS -X PUT --data-urlencode "ref=..." https://daggerverse.dev/crawl`).
  - **BREAKING (`scenarios/static-site`):** Rename the `engine` parameter on `verify_site` and `render_site` to `site_engine` (`--site-engine`) without a backwards-compatibility alias, because Dagger `1.0.0` reserves `--engine` as a global CLI flag (`Error: flag already exists: engine`). Release a new `scenarios/static-site` tag and update `riftonix.github.io` workflows to pass `--site-engine=hugo`.
  - Update `.github/workflows/ci.yaml`, `Makefile`, and repository documentation/examples from `dagger ... call` to `dagger ... api call`.
  - Switch both Dagger custom managers in `renovate.json` (`engineVersion` in `dagger.json` and `DAGGER_VERSION` in `.github/workflows/*.yaml`) from `repology` (`manjaro_stable/dagger`) to `github-releases` (`dagger/dagger`) with `extractVersionTemplate: "^v?(?<version>[0-9]+\\.[0-9]+\\.[0-9]+)$"`.
- **Out of Scope / Non-Goals:**
  - Migrating `daggerverse` modules from `dagger.json` to `dagger.toml` / `dagger-module.toml`, `sdk/entrypoint/`, and `dagger_clients.core` (deferred to a follow-up change).
  - Repositories without Dagger CI (`terraform-shared`, `metromaly`, `.github`).
  - Adopting `dagger.toml` workspaces inside consumer repositories.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `daggerverse`: Update publication/reindexing workflow expectations (temporary `curl PUT https://daggerverse.dev/crawl` replacement for removed `dagger publish`), align Dagger version checks and Renovate tracking on GitHub Releases (`dagger/dagger`), standardize CLI examples and automation on `dagger ... api call`, and record explicit legacy `dagger.json` retention for Dagger `1.0.0` Phase 1.
- `static-site-scenario`: Rename the static-site engine selector argument on `verify_site` and `render_site` from `engine` to `site_engine` (breaking change, no alias) to avoid collision with Dagger `1.0.0`'s global `--engine` flag, and align CLI documentation on `api call`.

## Impact

- **Affected repositories:**
  - Consumers (Stage 1): `riftonix/helm-shared`, `riftonix/kelm`, `riftonix/kafgres`, `riftonix/helmorph`, `riftonix/riftonix.github.io`, `riftonix/container-images`.
  - Core module collection (Stage 2): `riftonix/daggerverse` (`.github/workflows/*`, `Makefile`, `renovate.json`, `modules/**/dagger.json`, `scenarios/**/dagger.json`, `docs/`, `README.md`, scenario `README.md` files, and OpenSpec specs).
  - Unaffected: `riftonix/terraform-shared`, `riftonix/metromaly`, `riftonix/.github`.
- **CI / Operational impact:**
  - `dagger/dagger-for-github@v8.4.1` remains compatible with `version: 1.0.0` and requires no action major bump.
  - Removing `dagger/dagger-for-github` from `daggerverse` `publish.yaml` and `release.yaml` speeds up reindexing jobs and removes their runtime dependency on `DAGGER_CLOUD_TOKEN` and Dagger Engine startup.
  - Because `0.21.x` CLI cannot run modules with `engineVersion: v1.0.0`, Stage 1 must land in consumer repositories before new `v1.0.0`-aligned `daggerverse` module/scenario tags are released or adopted.
