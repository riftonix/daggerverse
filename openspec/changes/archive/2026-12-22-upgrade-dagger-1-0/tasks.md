# Tasks

Commands that run Dagger functions or containers (`make tests ...`, `dagger ... api call ...`) need explicit approval from the repository owner before each run. `make lint-check`, `make format-check`, `make openspec-validate`, and `make check-dagger-version` do not.

## 1. Stage 1 - Consumer Repositories (CI, CLI Syntax, and Renovate)

- [x] 1.1 Update `riftonix/helm-shared`:
  - in `.github/workflows/ci.yaml`, `publish.yaml`, and `updatecli.yaml`, set `DAGGER_VERSION: 1.0.0` and replace `# renovate: datasource=repology depName=manjaro_stable/dagger` with `# renovate: datasource=github-releases depName=dagger/dagger versioning=semver extractVersion=^v?(?<version>[0-9]+\.[0-9]+\.[0-9]+)$`;
  - update all `dagger -m ... call` commands to `dagger api call -m ...`;
  - in `updatecli.yaml`, change `--github-token=env:GITHUB_TOKEN` to `--github-token=env://GITHUB_TOKEN`;
  - verify PR CI passes on Dagger `1.0.0` (including JSON matrix output from `prepare-targets`).
- [x] 1.2 Update `riftonix/kelm`:
  - in `.github/workflows/ci.yaml` and `publish.yaml`, set `DAGGER_VERSION: 1.0.0` and update the `# renovate:` Dagger annotation to `github-releases` / `dagger/dagger`;
  - update `dagger -m ... call` commands to `dagger api call -m ...`;
  - verify PR CI passes on Dagger `1.0.0`.
- [x] 1.3 Update `riftonix/kafgres`:
  - in `.github/workflows/ci.yaml` and `publish.yaml`, set `DAGGER_VERSION: 1.0.0` and update the `# renovate:` Dagger annotation to `github-releases` / `dagger/dagger`;
  - update `dagger -m ... call` commands to `dagger api call -m ...`;
  - verify PR CI passes on Dagger `1.0.0`.
- [x] 1.4 Update `riftonix/helmorph`:
  - in `.github/workflows/ci.yaml` and `publish.yaml`, set `DAGGER_VERSION: 1.0.0` and update the `# renovate:` Dagger annotation to `github-releases` / `dagger/dagger`;
  - update `dagger -m ... call` commands to `dagger api call -m ...`;
  - verify PR CI passes on Dagger `1.0.0`.
- [x] 1.5 Update `riftonix/container-images`:
  - in `renovate.json`, update the `DAGGER_VERSION` custom manager from `repology` (`manjaro_stable/dagger`) to `github-releases` (`dagger/dagger`) with `extractVersionTemplate: "^v?(?<version>[0-9]+\\.[0-9]+\\.[0-9]+)$"`;
  - in `.github/workflows/ci.yaml` and `publish.yaml`, set `DAGGER_VERSION: 1.0.0`;
  - in `Makefile`, update all `dagger -m ... call` invocations to `dagger api call ... -m ...`;
  - refresh `NGATE_VERSION`, `NGATE_TUN_SHA256`, and `NGATE_CONSOLE_SHA256` in `docker/ngate-client/docker-bake.json` so all Bake targets verify cleanly;
  - verify PR CI passes on Dagger `1.0.0` (including JSON output from `make changed-components`).

## 2. Stage 2 - `riftonix/daggerverse` Upgrade (Legacy `dagger.json` Mode)

- [x] 2.1 Sync the local `daggerverse` branch with latest `origin/master` and remove any ignored stale local `sdk/` directories (`modules/helm/sdk`, `modules/hugo/sdk`, `scenarios/static-site/sdk`, and their `tests/sdk`).
- [x] 2.2 Update `engineVersion` to `"v1.0.0"` in all 30 `dagger.json` files (`modules/*/dagger.json`, `modules/*/tests/dagger.json`, `scenarios/*/dagger.json`, `scenarios/*/tests/dagger.json`).
- [x] 2.3 Update `.github/workflows/ci.yaml` and `Makefile`:
  - set `DAGGER_VERSION: 1.0.0` in `.github/workflows/ci.yaml`;
  - update `dagger -m ./modules/git call` in `ci.yaml` to `dagger api call --silent --json -m ./modules/git`;
  - update `dagger call --progress=plain all` in `Makefile` to `dagger api call --progress=plain all`.
- [x] 2.4 Replace removed `dagger publish` in `.github/workflows/publish.yaml` and `.github/workflows/release.yaml`:
  - remove `DAGGER_VERSION` and `dagger/dagger-for-github` (`verb: publish`);
  - trigger `daggerverse.dev` reindexing with `curl -fsS -X PUT --data-urlencode "ref=github.com/riftonix/daggerverse/${COMPONENT_PATH}@${REF}" https://daggerverse.dev/crawl` (`REF="${GITHUB_SHA}"` in `publish.yaml`, `REF="${GITHUB_REF_NAME}"` in `release.yaml`).
- [x] 2.5 Update `renovate.json` in `daggerverse`:
  - switch both Dagger custom managers (`engineVersion` in `dagger.json` and `DAGGER_VERSION` in `.github/workflows/*.yaml`) from `repology` (`manjaro_stable/dagger`) to `github-releases` (`dagger/dagger`) with `versioningTemplate: "semver"` and `extractVersionTemplate: "^v?(?<version>[0-9]+\\.[0-9]+\\.[0-9]+)$"`.
- [x] 2.6 Rename `engine` to `site_engine` in `scenarios/static-site` (breaking change, no backwards-compatibility alias):
  - rename the `engine` parameter on `verify_site` and `render_site` in `scenarios/static-site/src/static_site/main.py` to `site_engine`;
  - update `scenarios/static-site/tests/` to pass `site_engine`;
  - update `scenarios/static-site/README.md`, `README.md`, and `docs/reference/static-site.md` to use `--site-engine=hugo`.
- [x] 2.7 Update documentation and examples in `daggerverse`:
  - update `README.md`, `docs/` (`ci.md`, `use-modules.md`, `run-module-checks.md`, `write-dagger-ci-modules-and-tests.md`, `get-started-with-helm.md`, etc.), and scenario `README.md` files (`scenarios/go-ci/README.md`, `scenarios/helm-ci/README.md`, `scenarios/static-site/README.md`, `scenarios/container-images/README.md`) to use `DAGGER_VERSION: 1.0.0`, `github-releases` Renovate annotations, and `dagger api call`.
- [x] 2.8 Update `riftonix/riftonix.github.io` (PR #79):
  - align `renovate.json` with `kelm/renovate.json`, preserving only the `hugo docsy site` `packageRule` grouping `@docsy/theme` and `ghcr.io/riftonix/container-images/hugo-autoprefixer`;
  - in `.github/workflows/ci.yaml` and `publish.yaml`, set `DAGGER_VERSION: 1.0.0`, update the `# renovate:` Dagger annotation to `github-releases` / `dagger/dagger` with `extractVersion=^v?(?<version>[0-9]+\.[0-9]+\.[0-9]+)$`, and align the `STATIC_SITE_MODULE` annotation to `extractVersion=^scenarios/static-site/v(?<version>.*)$`;
  - update `dagger --progress=plain -m ... call` commands to `dagger api call --progress=plain -m ...`;
  - after releasing the updated `scenarios/static-site` tag (task 3.4), bump `STATIC_SITE_MODULE` to the new tag and change `--engine=hugo` to `--site-engine=hugo` in `ci.yaml` and `publish.yaml`;
  - verify PR CI (verify + preview) passes on Dagger `1.0.0`.

## 3. Verification

- [x] 3.1 Run `make check-dagger-version`, `make lint-check`, `make format-check`, and `make openspec-validate` in `daggerverse`, and verify all pass.
- [x] 3.2 *(no-op: local Dagger 1.0.0 CLI not installed; verification performed through GitHub Actions PR CI in `daggerverse`)* Upgrade local `dagger` CLI to `v1.0.0` and, with approval, run representative module and scenario tests (`make tests module git`, `make tests scenario go-ci`, `make tests scenario helm-ci`, `make tests scenario container-images`, `make tests scenario static-site`) and verify `--silent --json` output parsing under Dagger `1.0.0`.
- [x] 3.3 Open PR in `riftonix/daggerverse`, verify PR CI passes on Dagger `1.0.0`, merge to `master`, and verify `publish.yaml` (`curl PUT https://daggerverse.dev/crawl`) succeeds.
- [x] 3.4 Release a new `scenarios/static-site` tag (`scenarios/static-site/v0.5.0` released and `release.yaml` succeeded), and finish updating `riftonix.github.io` in PR #79 to use `v0.5.0` and `--site-engine=hugo`.

## Follow-up (Future Separate Change)

- Plan a separate change to migrate `daggerverse` from legacy `dagger.json` directly to `dagger.toml` + `dagger-module.toml` with native `dagger_clients.core` (`global-client = false`, `generateLibraries = false`) once ready to adopt the 1.0 Python SDK layout.
