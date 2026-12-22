# Run Helm Checks Through Helm CI

Use the `helm-ci` scenario when you want a CI-style wrapper around Helm chart
checks. The scenario composes `modules/helm` for Helm operations and
`modules/git` for changed-directory selection.

CI provider workflows own event triggers, branch selection, path selection, and
publish timing. Pass those decisions into the scenario as explicit inputs.

To pull upstream releases into forked charts, see
[Sync forked charts through Helm CI](sync-forked-charts-through-helm-ci.md).

## Verify One Chart

```bash
dagger api call -m ./scenarios/helm-ci \
  --helm-image-tag=3.18.6 \
  --source=./modules/helm/tests/charts/ns-configurator \
  verify-chart
```

The command runs Helm lint and template through the local Helm module dependency.
`source` must point directly to one chart directory containing `Chart.yaml`.
The scenario does not select a nested chart from a repository root.

By default, the Helm unittest module discovers and runs only files matching
`tests/**/*_test.yaml` or `tests/**/*_test.yml`. Helm CI uses the module's
discovery result to run or skip the step. Files such as `tests/e2e/kind.yaml`
do not enable the unittest step.

To replace the defaults, repeat `--unittest-suite-files` for each glob:

```bash
dagger api call -m ./scenarios/helm-ci \
  --source=charts/app \
  verify-chart \
  --unittest-suite-files='tests/units/*_test.yaml' \
  --unittest-suite-files='tests/components/*_test.yml'
```

An explicit empty list selects no suites and skips Helm unittest. If no files
match the effective patterns, verification reports the unittest step as
skipped.

To verify an overlay chart repackaged onto a base OCI chart, pass
`--base-chart-oci-url` with an explicit version tag (with or without `oci://`):

```bash
dagger api call -m ./scenarios/helm-ci \
  --source=deploy/helm \
  verify-chart \
  --base-chart-oci-url=registry.nixys.io/nuc/nxs-universal-chart:3.2.5
```

Helm CI pulls the base chart, replaces `Chart.yaml` identity/metadata fields
from the overlay (preserving base `dependencies` and dropping any of those
fields absent from the overlay), deep-merges `values.yaml`, copies remaining
overlay files, and then runs lint, template, and unittest on the merged chart.
Because the pulled base chart already bundles its subcharts under `charts/`,
Helm CI skips `helm dependency update` (including `--with-dependency-update` on
`publish-chart`) when `--base-chart-oci-url` is set.

## Verify Changed Chart Components

Use the Git module to discover changed chart directories, then pass each directory to a separate `verify-chart` matrix job:

```bash
dagger api call --silent --json -m ./modules/git \
  --source=. \
  get-changed-components \
  --base-ref=origin/master \
  --head-ref=HEAD \
  --component-roots='charts/*' \
  --component-roots='libs/*'
```

For each returned path, run:

```bash
dagger api call -m ./scenarios/helm-ci \
  --source=charts/app \
  verify-chart
```

For release discovery in a chart monorepo, pass `--component-files=Chart.yaml`
so non-version edits (such as documentation or tests) do not trigger chart
publication:

```bash
dagger api call --silent --json -m ./modules/git \
  --source=. \
  get-changed-components \
  --base-ref=origin/master \
  --head-ref=HEAD \
  --component-roots='charts/*' \
  --component-roots='libs/*' \
  --component-files='Chart.yaml'
```

The CI provider owns matrix fan-out, retries, and per-chart logs.

`verify-chart` uses Helm and Helm unittest runtime image inputs. `publish-chart`
also uses the Git runtime image inputs when `--skip-git-tag=false` because it
verifies and pushes the release tag in the same call.

## Publish A Chart

Publish a chart from a monorepo with a chart-scoped tag prefix
(`<git-tag-prefix>/v<version>`):

```bash
GITHUB_TOKEN="$(gh auth token)" \
dagger api call -m ./scenarios/helm-ci \
  --helm-image-tag=3.18.6 \
  --source=. \
  publish-chart \
  --chart-source=libs/argocd \
  --git-tag-prefix=libs/argocd \
  --target-oci-url=ghcr.io/riftonix/libs \
  --registry-address=ghcr.io \
  --with-dependency-update=false \
  --registry-login=rift0nix \
  --registry-password=env://GITHUB_TOKEN \
  --git-token=env://GITHUB_TOKEN
```

`--git-tag-prefix` is optional. Omit it (or pass `--git-tag-prefix=""`) to
publish a single-chart repository under an unprefixed `v<version>` tag:

```bash
GITHUB_TOKEN="$(gh auth token)" \
dagger api call -m ./scenarios/helm-ci \
  --source=. \
  publish-chart \
  --chart-source=charts/app \
  --target-oci-url=ghcr.io/riftonix/charts \
  --registry-login=rift0nix \
  --registry-password=env://GITHUB_TOKEN \
  --git-token=env://GITHUB_TOKEN
```

### Composite Go + Helm Release (`--skip-git-tag`)

When a repository releases a Go application and a bundled Helm chart under one
shared `vX.Y.Z` tag, let `scenarios/go-ci` own creating and pushing the Git tag
and publish the chart in a dependent job with `--skip-git-tag=true`:

```bash
GITHUB_TOKEN="$(gh auth token)" \
dagger api call -m ./scenarios/helm-ci \
  --source=charts/kelm \
  publish-chart \
  --target-oci-url=ghcr.io/riftonix/charts \
  --base-chart-oci-url=registry.nixys.io/nuc/nxs-universal-chart:3.2.5 \
  --skip-git-tag=true \
  --registry-login=rift0nix \
  --registry-password=env://GITHUB_TOKEN
```

With `--skip-git-tag=true`, Helm CI ignores `--git-tag-prefix`, skips all Git
operations (no `.git` directory or `--git-token` is needed), authenticates to
the OCI registry, checks whether the chart version already exists in OCI, and
skips dependency updates and push when it is already published.

### Credentials, Tag Semantics, and Recovery

`registry-login` and `registry-password` authenticate the OCI registry before
checking whether the chart is already published, before updating dependencies,
and before pushing. Supply both registry fields together. `git-token` is used
only when `--skip-git-tag=false`. The same GitHub token can be used for both
secrets if it has package write and repository contents write permissions.

`target-oci-url` specifies the complete destination (with or without `oci://`)
without the chart name. `registry-address` is optional; when omitted, Helm CI
uses the host and optional port from `target-oci-url` for registry login. Supply
`--registry-service` when publishing to an ephemeral local OCI registry service.

When `--skip-git-tag=false`, `publish-chart` enforces the same commit-consistency
and partial-release recovery semantics as `scenarios/go-ci`:

- **Tag points to another commit:** fails with a diagnostic naming the tag,
  actual commit SHA, and expected `HEAD` SHA without pushing to OCI.
- **Tag points to `HEAD` and chart already exists in OCI:** returns a skip
  summary without running dependency updates or re-pushing.
- **Tag points to `HEAD` and chart is absent in OCI:** packages and pushes the
  chart and reuses the existing tag.
- **Chart already exists in OCI and tag is missing:** skips dependency updates
  and chart push, then creates, pushes, and verifies the missing tag on `HEAD`.
- **Neither exists:** pushes the chart first, then creates, pushes, and verifies
  the remote tag via `git ls-remote`; if tag publication fails, the error
  reports both the published chart reference and the Git failure.

Use real Dagger secrets in CI instead of printing credentials in logs.
