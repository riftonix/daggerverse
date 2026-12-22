# Buildpacks Module

Detect and build runnable application images with Cloud Native Buildpacks (CNB).
The default builder is `docker.io/paketobuildpacks/builder-jammy-base`, pinned in
[`src/buildpacks/main.py`](src/buildpacks/main.py). Use Dagger v1.0.0 or later
and a builder compatible with the engine's platform and CNB Platform API `0.13`.

## Detect, build, and publish

Run these examples from the repository root using the Go fixture:

```bash
dagger api call -m ./modules/buildpacks \
  --source=./modules/buildpacks/tests/fixtures/app \
  detect

dagger api call -m ./modules/buildpacks \
  --source=./modules/buildpacks/tests/fixtures/app \
  build entrypoint
```

`detect` returns the detector log. `build` returns the actual application
container and needs no credentials for a destination registry. To publish that
container, supply a full image reference and pass a token from the environment
as a Dagger secret:

```bash
dagger api call -m ./modules/buildpacks \
  --source=./modules/buildpacks/tests/fixtures/app \
  build \
  with-registry-auth --address=ghcr.io --username="$GITHUB_ACTOR" --secret=env://GITHUB_TOKEN \
  publish --address=ghcr.io/example/app:v1.0.0
```

Override the builder with `--image-tag`, `--image-registry`, or
`--image-repository` before `detect` or `build`. For example, add
`--image-tag=0.4.700` to use that release of the default builder.
`--buildpacks-config` is optional. Give it a directory with one file per
build-time environment variable, with the variable name as the filename and its
exact value as the contents. For example, `BP_GO_TARGETS` with contents
`./cmd/app` selects that Go package.

Run the contract checks with `make tests module buildpacks`.
See the [Daggerverse documentation](../../docs/README.md) for module conventions.
