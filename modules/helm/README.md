# Helm Dagger Module

Containerized Helm tooling for Dagger pipelines. This module wraps the Helm CLI in a reproducible container, exposing common operations such as dependency update, lint, template, package, and push, with optional OCI registry authentication.

For full repository documentation, see [../../docs/README.md](../../docs/README.md). For Helm examples, start with [../../docs/tutorials/get-started-with-helm.md](../../docs/tutorials/get-started-with-helm.md).

## Features
- Reproducible Helm environment based on `alpine/helm`
- Optional registry login for private OCI registries
- Dependency management (`helm dependency update`)
- Chart linting with strict and quiet modes
- Template rendering with optional values file
- Packaging to a versioned `.tgz`
- Publishing to OCI registries

## Defaults
- image_registry: `docker.io`
- image_repository: `alpine/helm`
- image_tag: `3.18.6`
- container_user_id: `65532`
- Working directory in container: `/tmp/helm/chart`
- Registry config path: `/tmp/helm/registry/config.json`

## API

All functions are exposed via the Dagger module and return either a configured container, a new module instance (to continue chaining), a string (command output), or a Dagger file artifact.

- create(source, image_registry, image_repository, image_tag, container_user_id)
  - Returns a configured Helm module instance. `source` must point to a Helm chart directory (must contain `Chart.yaml`).

- container() -> dagger.Container
  - Returns the cached base container with Helm installed and the chart mounted at `/tmp/helm/chart`.

- with_registry_login(username, password: Secret, address='docker.io') -> Self
  - Logs into an OCI registry using `helm registry login`.

- with_dependency_update() -> Self
  - Runs `helm dependency update .` in the chart directory.

- lint(strict: bool = False, errors_only: bool = False) -> str
  - Runs `helm lint .`. If `strict` is true, adds `--strict`. If `errors_only` is true, adds `--quiet`.

- template(values: File | None = None, release_name: str = 'ci-release') -> str
  - Lints (strict) first, then renders templates via `helm template <release_name> .`.
  - If `values` is provided, it is mounted as `values.yaml` and `-f values.yaml` is passed.
  - If the chart `type` is `library`, templating is skipped with a warning (Helm cannot template library charts).

- package(app_version: str = '', version: str = '') -> dagger.File
  - Packages the chart to a `.tgz` in `/tmp/helm/` and returns the file artifact.
  - Optional `--app-version` and `--version` flags are supported.

- push(oci_url: str, version: str = '', insecure: bool = False, app_version: str = '') -> str
  - Packages the chart and pushes it to `oci://<oci_url>` using `helm push`.
  - If `insecure` is true, `--plain-http` is used.

- get_chart_metadata() -> ChartMetadata
  - Returns structured chart metadata with `name`, `version`, `chart_type`, and `annotations`.

- get_chart_metadata_json() -> str
  - Returns the same chart metadata as JSON for callers that prefer primitive outputs.

- get_chart_version() -> str
  - Returns the chart version from chart metadata.

- is_already_published(oci_chart_url: str, version: str, insecure: bool = False) -> bool
  - Checks if a chart version exists in OCI registry using `helm show chart`.

## Usage (Python SDK)

Example: lint, template, package and push a chart.

```python
import asyncio
import dagger
from dagger import dag
from helm import Helm


async def main():
    async with dagger.Connection(dag) as client:
        chart_dir = client.host().directory("./modules/helm/tests/charts/ns-configurator")

        helm = await Helm.create(source=chart_dir)

        # Optional: authenticate to registry
        # secret = client.set_secret("REGISTRY_PASSWORD", "<password>")
        # helm = helm.with_registry_login(username="<user>", password=secret, address="registry.example.com")

        # Update dependencies
        helm = helm.with_dependency_update()

        # Lint
        lint_out = await helm.lint(strict=True)
        print(lint_out)

        # Template (optionally pass values file)
        rendered = await helm.template(release_name="ci-release")
        print(rendered)

        # Package and push
        artifact = await helm.package(app_version="1.0.0", version="0.1.0")
        # Optionally push to OCI
        # out = await helm.push(oci_url="registry.example.com/mycharts", version="0.1.0", app_version="1.0.0")
        # print(out)


asyncio.run(main())
```

## Usage (CLI)

Lint chart:

```bash
dagger api call -m ./modules/helm lint --source=./charts/mychart --strict=true
```

Render templates:

```bash
dagger api call -m ./modules/helm template --source=./charts/mychart --release-name=ci-release
```

Package chart:

```bash
dagger api call -m ./modules/helm package --source=./charts/mychart --version=0.1.0 --app-version=1.0.0
```

Push to OCI (with registry credentials):

```bash
REGISTRY_PASSWORD=secret \
dagger api call -m ./modules/helm push \
  --source=./charts/mychart \
  --oci-url=registry.example.com/mycharts \
  --version=0.1.0 \
  --app-version=1.0.0 \
  --insecure=false \
  --password=env://REGISTRY_PASSWORD \
  --username=myuser
```

Check chart version in OCI:

```bash
dagger api call -m ./modules/helm is-already-published \
  --source=./charts/mychart \
  --oci-chart-url=registry.example.com/mycharts/mychart \
  --version=0.1.0
```

Notes:
- The module sets and uses `HELM_CHART_PATH=/tmp/helm/chart` and `HELM_REGISTRY_CONFIG=/tmp/helm/registry/config.json` inside the container.
- When passing a values file to `template`, it is mounted as `values.yaml` and the command line includes `-f values.yaml`.
- Templating is skipped for charts with `type: library` in `Chart.yaml`.

## Development
- Requires Dagger engine/runtime available (Docker, etc.).
- Python SDK: `pip install dagger-io`

## License
See the repository root LICENSE file.
