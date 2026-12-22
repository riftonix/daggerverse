# Get Started With The Helm Module

This tutorial runs the Helm module against the sample chart that is stored in this repository.

## Prerequisites

- Dagger CLI is installed.
- Docker or another Dagger-compatible container runtime is available.
- You are running commands from the repository root.

## Run Helm Lint

Run the lint function against the sample chart:

```bash
dagger api call -m ./modules/helm lint --source=./modules/helm/tests/charts/ns-configurator --strict=true
```

The command mounts the sample chart into the Helm module container and runs `helm lint . --strict`.

## Render Templates

Render the same chart:

```bash
dagger api call -m ./modules/helm template --source=./modules/helm/tests/charts/ns-configurator --release-name=ci-release
```

The output should contain the rendered Kubernetes manifests for the sample chart.

## Run The Helm CI Scenario

Run the higher-level Helm CI scenario, which calls the Helm module internally:

```bash
dagger api call -m ./scenarios/helm-ci \
  --source=./modules/helm/tests/charts/ns-configurator \
  verify-chart
```

Use this command shape when you want the same lint and template check through
the ready-to-run CI scenario instead of calling the reusable Helm module
directly.
