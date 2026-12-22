# Module Reference

## Source Input Convention

New and updated modules and scenarios use `source` for the primary caller
provided directory: a repository checkout, chart, site, image build tree, IaC
project, or other main input tree. Secondary inputs keep descriptive names, for
example `values`, `charts_path`, `base_ref`, `head_ref`, `context_path`,
`dockerfile_path`, `bake_path`, and registry or output arguments.

The `source` convention does not move CI provider behavior into modules or
scenarios. GitHub Actions, GitLab CI, and other workflow adapters continue to
own event selection, checkout strategy, preview URL derivation, publication,
cleanup, and pull request or merge request comments. They should translate that
provider state into explicit refs, paths, URLs, secrets, and booleans before
calling Dagger.

Renaming a public primary directory input to `source` is a breaking API change.
Any changed released module or scenario needs a new release tag so downstream
workflows can opt into the new command shape. Consumers that cannot migrate yet
should stay on the previous tag until their Dagger calls are updated.

## Runtime Image Input Convention

Image-backed modules select the tool image with `image_registry`,
`image_repository`, and `image_tag`. Modules that support a caller-selected
execution UID expose it separately as optional `container_user_id`. Scenarios
prefix each composed tool's inputs, for example `hugo_image_tag` and
`hugo_container_user_id`.

Docker build and publish metadata keeps build-specific names such as
`image_ref`, `image_refs`, `tags`, `context_path`, `dockerfile_path`,
`bake_path`, and `variable_overrides`.

For Renovate synchronization, duplicate runtime image defaults are allowed when
all occurrences are tracked from the same dependency source and Renovate updates
the full tag. See [Runtime image input conventions](runtime-images.md).

## buildpacks

Uses Cloud Native Buildpacks to detect a compatible buildpack group and build a
runnable OCI image from an application source directory. `detect` returns the
detector log. `build` returns a `dagger.Container` that the caller can run or
publish to a destination registry. Use `--buildpacks-config` to pass an optional
directory of build-time environment files, one file per variable. To publish the
same build to multiple tags or registries, call `publish` on the returned container
once per destination.

- Path: `modules/buildpacks`
- Typical command: `dagger api call -m ./modules/buildpacks --source=../my-app build entrypoint`
- See the [Buildpacks module README](../../modules/buildpacks/README.md) for builder overrides and authenticated publication.

## git

Provides provider-neutral Git primitives for CI workflows, including refs, diffs, tags, components, repository metadata, authentication, and files-at-ref helpers.

- Path: `modules/git`
- Main source: `modules/git/src/git/main.py`
- Detailed reference: [Git module reference](git.md)
- Typical command: `dagger api call -m ./modules/git get-changed-files --source=. --base-ref=origin/main --head-ref=HEAD`
- CI use cases: pull request diffs, changed-component matrices, release tags, repository metadata, and files-at-ref checks.

## docker

Provides Dagger-native Docker and OCI image primitives for CI workflows, including explicit context builds, JSON Docker Buildx Bake targets, build arguments, labels, image references, explicit platforms, smoke checks, registry auth, and publish wiring.

- Path: `modules/docker`
- Main source: `modules/docker/src/docker/main.py`
- Detailed reference: [Docker module reference](docker.md)
- Typical command: `dagger api call -m ./modules/docker build --source=. --context-path=modules/docker/tests/fixtures/basic-image container`
- CI use cases: daemonless explicit or Bake-driven image builds, image smoke checks, registry-authenticated publish, and reusable primitives for higher-level container image scenarios.

## go

Provides standalone Go package validation, formatting checks, tests, and
executable compilation. The module owns the Go image, execution user, and
separate caches for downloaded modules and build output.

`build` returns the executable as a `dagger.File`; chain `export` to write it to
the host. Pass `--target-platform=linux/amd64` or `--target-platform=linux/arm64`
to cross-compile without CGO. Omitting the flag keeps the toolchain defaults.

- Path: `modules/go`
- Typical command: `dagger api call -m ./modules/go --source=../my-app test`
- See the [Go module README](../../modules/go/README.md) for all operations and runtime inputs.

## helm

Runs Helm operations in a containerized environment.

- Path: `modules/helm`
- Main source: `modules/helm/src/helm/main.py`
- Typical command: `dagger api call -m ./modules/helm lint --source=./charts/mychart`

## helm-unittest

Runs Helm chart unit tests in the public `helmunittest/helm-unittest` runtime.

- Path: `modules/helm-unittest`
- Main source: `modules/helm-unittest/src/helm_unittest/main.py`
- Detailed reference: [Helm unittest module reference](helm-unittest.md)
- Typical command: `dagger api call -m ./modules/helm-unittest test --source=./charts/mychart --suite-files='tests/**/*_test.yaml'`
- CI use cases: default or custom suite discovery, direct chart unit test execution, optional repeatable suite glob filters, and reusable composition from Helm chart validation workflows.

## hugo

Builds and validates npm-based Hugo sites without Go or Hugo Modules.

- Path: `modules/hugo`
- Main source: `modules/hugo/src/hugo/main.py`
- Detailed reference: [Hugo module reference](hugo.md)
- Typical command: `dagger api call -m ./modules/hugo --source=./site build --site-base-url=https://example.com/`
- Reproducible command: `dagger api call -m ./modules/hugo --source=./site --image-tag=0.165.0-10.7.1 build --site-base-url=https://example.com/`

## jreleaser

`make-release` runs JReleaser once with a Git checkout, a JSON configuration,
and prebuilt files. Reference the files by name under `/release-assets` in the
configuration. Pass the configured provider's token as a Dagger secret.

- Path: `modules/jreleaser`
- See the [JReleaser module README](../../modules/jreleaser/README.md) for a CLI example and runtime overrides.

## opentofu

Runs OpenTofu or Terraform-compatible formatting, initialization, and validation.

- Path: `modules/opentofu`
- Main source: `modules/opentofu/src/opentofu/main.py`
- Typical command: `dagger api call -m ./modules/opentofu lint --source=./iac`
- Reproducible command: `dagger api call -m ./modules/opentofu --image-tag=latest lint --source=./iac`

## ssh

Runs SSH client operations in a container.

- Path: `modules/ssh`
- Main source: `modules/ssh/src/ssh/main.py`
- Container user defaults and migration: [SSH module README](../../modules/ssh/README.md#container-user-migration)
- Typical command: `dagger api call -m ./modules/ssh exec --destination=example.com`

## updatecli

Runs caller-provided Updatecli manifests to preview and apply updates, render
templates, and export modified local working trees.

- Path: `modules/updatecli`
- Main source: `modules/updatecli/src/updatecli/main.py`
- Detailed reference: [Updatecli module reference](updatecli.md)
- Typical command: `dagger api call -m ./modules/updatecli --source=. diff --config=./updatecli.yaml`
- CI use cases: dependency or content updates with caller-defined SCM and pull request actions, and local file synchronization without SCM credentials.

## Kubernetes Cluster Lifecycle

The previous Kind wrapper module has been removed. Future Kubernetes cluster
lifecycle work should be introduced as a new module, for example a
Talos-oriented module, with its own public contract.

## Scenario Note

Ready-to-run CI jobs are scenarios, not reusable modules.

## go-ci scenario

Composes [Go](#go), [Buildpacks](#buildpacks), [Git](#git), and [JReleaser](#jreleaser) for applications in
a root Go module. Pass the module directory as `--source` and the executable
package path relative to that directory as `--package`.

- `verify-app` checks formatting, runs the root module's tests, and checks that the selected application compiles.
- `build-image` returns a runnable container for the selected executable. Callers can publish it explicitly using Dagger's container API.
- `publish` reads `Current` from `--version-file` in a clean checkout. Select
  `--image-repository`, `--git-system=github`, or both. For version `0.2.0`,
  the image tag is `0.2.0` and the Git release tag is `v0.2.0` (or `kelm/v0.2.0`
  with `--git-tag-prefix=kelm`). The result names the Git tag and includes the
  image digest or GitHub Release URL for each selected destination.

With `--make-latest`, a newly built image is pushed to its version tag first,
then to `latest`. Reusing a matching image leaves `latest` untouched. An
image-only call skips publication if both the image and the remote Git tag match.

For GitHub Releases, the scenario gets the repository from `--git-remote`
(`origin` by default) and uses `--git-token` for both Git and the GitHub API.
It builds Linux AMD64 and ARM64 executables without CGO. After verifying the
remote Git tag, it publishes both binaries and a shared SHA-256 checksum file.
Retrying for the same commit reuses a matching image and uploads the release
assets again, replacing same-name files when repository policy permits.

```bash
dagger api call -m ./scenarios/go-ci --source=../my-app verify-app --package=./cmd/my-app
```

See the [Go CI scenario README](../../scenarios/go-ci/README.md) for runtime
overrides, publication credentials, retry behavior, and CLI examples.

## helm-ci scenario

Composes the reusable Helm, Git, and Updatecli modules into portable Helm chart
verification, publication, and upstream chart sync workflows.

- Path: `scenarios/helm-ci`
- Main source: `scenarios/helm-ci/src/helm_ci/main.py`
- How-to guide: [Run Helm checks through Helm CI](../how-to/run-helm-checks-through-helm-ci.md)
- Chart sync guide: [Sync forked charts through Helm CI](../how-to/sync-forked-charts-through-helm-ci.md)
- Typical chart sync preview: `dagger api call -m ./scenarios/helm-ci --source=. sync-charts-diff`
- Typical verify command: `dagger api call -m ./scenarios/helm-ci --source=./charts/mychart verify-chart`
- Reproducible chart command: `dagger api call -m ./scenarios/helm-ci --source=./charts/mychart --helm-image-tag=3.18.6 verify-chart`
- Optional unittest selection: repeat `--unittest-suite-files` to replace the Helm unittest module defaults `tests/**/*_test.yaml` and `tests/**/*_test.yml`.
- CI use cases: verify one chart directory per matrix job, publish caller-selected chart versions to OCI registries, and open one pull request per forked chart with upstream changes.

## container-images scenario

Composes the reusable Docker module into a portable image verification and publication workflow.

- Path: `scenarios/container-images`
- Main source: `scenarios/container-images/src/container_images/main.py`
- Detailed reference: [Container images scenario reference](container-images.md)
- Typical verify command: `dagger api call -m ./scenarios/container-images verify-image --source=. --context-path=images/api`
- Typical publish command: `dagger api call -m ./scenarios/container-images publish-image --source=. --context-path=images/api --image-ref=ghcr.io/example/api:v1.2.3`
- CI use cases: verify selected image contexts, publish caller-provided OCI image references, and keep provider-specific tag/path policy in the workflow layer.

The Docker module and container-images scenario are separate layers. `modules/docker` exposes reusable Docker and OCI primitives for other scenarios. `scenarios/container-images` uses those primitives internally and exposes stable scenario-level inputs and outputs.

## static-site scenario

Composes static-site engine modules into provider-neutral verification and
rendering workflows.

- Path: `scenarios/static-site`
- Main source: `scenarios/static-site/src/static_site/main.py`
- Detailed reference: [Static site scenario reference](static-site.md)
- Typical verify command: `dagger api call -m ./scenarios/static-site --source=./site verify-site --site-base-url=https://example.com/ --site-engine=hugo`
- Typical render command: `dagger api call -m ./scenarios/static-site --source=./site render-site --site-base-url=https://example.com/ --site-engine=hugo --output=./public`
- Reproducible verify command: `dagger api call -m ./scenarios/static-site --source=./site --hugo-image-tag=0.165.0-10.7.1 verify-site --site-base-url=https://example.com/ --site-engine=hugo`
- CI use cases: verify and render caller-selected static sites, compose explicit external content mounts, validate collisions, and keep provider-specific Pages lifecycle in workflow YAML.
