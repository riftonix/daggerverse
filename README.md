# Daggerverse

Collection of reusable Dagger CI modules and ready-to-run scenarios.

Build CI pipelines from scratch faster by reusing ready-to-run scenarios. The
same workflows run out of the box on any CI platform that can run Dagger,
including GitLab CI, Jenkins, and GitHub Actions. They can also run offline
inside a corporate network when all dependencies are available internally.

Modules live under `modules/` and are self-contained building blocks. Scenarios
live under `scenarios/` and compose modules or other scenarios into concrete CI
workflows.

## Documentation

The main documentation source is [docs/README.md](docs/README.md). It includes the recommended learning path, how-to guides, reference material, and design explanations.

## Modules

- **buildpacks** - detect application buildpacks and build runnable OCI images without a Dockerfile.
  - https://github.com/riftonix/daggerverse/modules/buildpacks
- **docker** - Dagger-native Docker and OCI image build, smoke check, registry auth, and publish primitives.
  - https://github.com/riftonix/daggerverse/modules/docker
- **git** - detect changed paths/directories in a git repository.
  - https://github.com/riftonix/daggerverse/modules/git
- **go** - validate Go packages, check formatting, run tests, and compile applications.
  - https://github.com/riftonix/daggerverse/modules/go
- **helm** - linting, templating, packaging, and publishing Helm charts.
  - https://github.com/riftonix/daggerverse/modules/helm
- **helm-unittest** - run Helm chart unit tests with the public helm-unittest runtime.
  - https://github.com/riftonix/daggerverse/modules/helm-unittest
- **hugo** - build and validate npm-based Hugo sites in a container.
  - https://github.com/riftonix/daggerverse/modules/hugo
- **jreleaser** - publish prebuilt release assets using a JReleaser configuration.
  - https://github.com/riftonix/daggerverse/modules/jreleaser
- **opentofu** - linting and validation for IaC via OpenTofu.
  - https://github.com/riftonix/daggerverse/modules/opentofu
- **ssh** - SSH client in a container with key setup helpers.
  - https://github.com/riftonix/daggerverse/modules/ssh
- **updatecli** - preview and apply Updatecli manifests, render templates, and return updated working trees.
  - https://github.com/riftonix/daggerverse/modules/updatecli

## Scenarios

- **container-images** - portable image verification and publication workflow using explicit context paths and image references.
  - https://github.com/riftonix/daggerverse/scenarios/container-images
- **go-ci** - verify Go applications and publish OCI images, Linux binaries in GitHub Releases, or both under one Git tag.
  - https://github.com/riftonix/daggerverse/scenarios/go-ci
- **helm-ci** - portable Helm chart verification and publication workflow using the Helm and Git modules.
  - https://github.com/riftonix/daggerverse/scenarios/helm-ci
- **static-site** - provider-neutral static-site verification and rendering workflow backed by static-site engine modules.
  - https://github.com/riftonix/daggerverse/scenarios/static-site

## Requirements

You need to install [dagger-ci](https://docs.dagger.io/getting-started/installation/) to start working with modules.

## Quick start

Example module call:

```bash
dagger api call -m ./modules/helm --source=./modules/helm/tests/charts/ns-configurator lint
```

Example scenario call:

```bash
dagger api call -m ./scenarios/static-site \
  --source=./scenarios/static-site/tests/site \
  verify-site \
  --site-base-url=https://example.com/ \
  --site-engine=hugo
```

Run checks through the explicit component command form:

```bash
make tests module docker
make tests scenario container-images
make tests scenario helm-ci
make lint-check
make format-check
```
