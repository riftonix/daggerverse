# Go CI

`verify-app` checks one Go executable package in a source directory with a root
`go.mod`. It checks formatting with `gofmt -l`, runs `go test ./...` from the
module root, and builds the selected application. The formatting scan skips
`.git` and `vendor`. Tests and compilation still receive the full source tree,
including vendored dependencies and files used by `go:embed`.

Pass the source directory as `--source` and the package directory as `--package`.
Use `.` if the application is at the module root. The package must be a single
`main` package in the root module. On success, the call returns a text summary.
On failure, it reports the failed check and its diagnostics. The call does not
rewrite source files or export the binary. It works without Git metadata or
publication credentials.

Tests and compilation use the selected Go image's normal CGO and linker
settings. The scenario does not add strip flags.

## Verify Kelm and Kafgres

From the Daggerverse root with both repositories checked out next to it:

```bash
dagger api call -m ./scenarios/go-ci --source=../kelm verify-app --package=./cmd/kelm
dagger api call -m ./scenarios/go-ci --source=../kafgres verify-app --package=./cmd/kafgres
```

## Build and publish an image

`build-image` validates the same package selection as `verify-app`, then builds a
runnable application image with Cloud Native Buildpacks. It passes the full
module root to the builder and sets Paketo's `BP_GO_TARGETS` to the normalized
package path. Git metadata is excluded from the build source. The returned
container is not published automatically.

Inspect the image entrypoint to evaluate a build:

```bash
dagger api call -m ./scenarios/go-ci \
  --source=../kelm \
  build-image --package=./cmd/kelm \
  entrypoint
```

Publish the returned container through Dagger, adding registry authentication
when required:

```bash
dagger api call -m ./scenarios/go-ci \
  --source=../kelm \
  build-image --package=./cmd/kelm \
  with-registry-auth \
    --address=ghcr.io \
    --username="$GITHUB_ACTOR" \
    --secret=env://GITHUB_TOKEN \
  publish --address=ghcr.io/riftonix/kelm:1.0.0
```

The scenario uses the public
`docker.io/paketobuildpacks/builder-jammy-base` builder pinned in
[`src/go_ci/main.py`](src/go_ci/main.py). Override it with
`--buildpacks-image-registry`, `--buildpacks-image-repository`, or
`--buildpacks-image-tag` before `build-image`. An alternate builder must support
CNB Platform API `0.13` and honor `BP_GO_TARGETS`.

## Publish a versioned release

Use `publish` in place of the previous `publish-image` command. The image-only
call keeps the same arguments. Select `--image-repository` for an OCI image,
`--git-system=github` for downloadable binaries, or both for a combined release.

`publish` reads one standalone top-level declaration such as
`const Current = "0.1.4"` from `--version-file`. The value must be unprefixed
SemVer and must remain unchanged when used in an OCI tag, so versions containing
build metadata such as `0.1.4+build.1` are rejected for OCI publication. The version file path must
stay within `source`, and `--image-repository` must be a fully qualified
repository without a URL scheme, tag, or digest.

The image destination is `<image-repository>:<version>`. The Git release tag is
`v<version>` by default, or `<prefix>/v<version>` when `--git-tag-prefix` is set.
For example, Kelm version `0.2.0` produces `ghcr.io/riftonix/kelm:0.2.0` and Git
tag `v0.2.0` (`kelm/v0.2.0` with `--git-tag-prefix=kelm`):

```bash
dagger api call -m ./scenarios/go-ci \
  --source=../kelm \
  publish \
    --package=./cmd/kelm \
    --version-file=internal/version/version.go \
    --image-repository=ghcr.io/riftonix/kelm \
    --registry-login="$GITHUB_ACTOR" \
    --registry-password=env://GITHUB_TOKEN \
    --git-token=env://GITHUB_TOKEN
```

`--registry-login` and `--registry-password` are an optional pair. By default,
authentication uses the image repository's host and optional port; override it
with `--registry-address`. Git authentication is independent. It uses
`--git-token` with `--git-host=github.com`, `--git-username=x-access-token`, and
`--git-remote=origin` by default. Credentials are not passed to Buildpacks or
included in the build source.

Publish from a clean Git checkout. The scenario checks the remote tag and the
registry when an OCI destination is selected. It skips an image-only release when the tag points to
the checkout's `HEAD` and the image
records the same commit and package. If the image exists and matches but the
Git tag is missing, it reuses the image. If the matching tag exists but the image
is missing, it builds and publishes the image. A tag pointing at another commit
or an image with conflicting or missing release labels causes an error.

Use `--make-latest` with `--image-repository` to push a newly built image under
its version tag and then `latest`. Both tags use the same build. The default
leaves `latest` unchanged, and reusing a matching versioned image never moves
`latest`. If the second push fails, the versioned image remains available and
the call stops before creating the Git tag. Retrying reuses the versioned image
without repairing `latest`.

For a new release, the scenario pushes the image first, then pushes a non-forced
lightweight Git tag and verifies its remote commit. The result identifies the
image by digest and names the release tag.

A build or OCI failure creates no Git tag. If image publication succeeds but Git
tagging fails, the error includes the published image reference and the Git
diagnostic. Retry from the same checkout to reuse the matching image and finish
tagging. Serialize attempts for the same release because OCI and Git are separate
systems.

Release tagging uses the local [Git module](../../modules/git/README.md) with the
public `docker.io/alpine/git` runtime pinned in
[`src/go_ci/main.py`](src/go_ci/main.py). Set `--git-image-registry`,
`--git-image-repository`, `--git-image-tag`, or `--git-container-user-id` before
`publish` to select a mirror, another compatible runtime, or a different
numeric UID. These Git settings are only needed by `publish`, not by
`verify-app` or `build-image`.

### Publish Linux binaries to GitHub Releases

`--git-system=github` uses the repository from the selected Git remote in
`--source` (`origin` by default, configurable with `--git-remote`). The fetch
URL and all push URLs must point to the same `github.com` repository. Supply
one `--git-token` with repository `contents: write` permission for both Git tag
operations and the GitHub Releases API.

When upgrading an existing call, replace `--github-repository` with
`--git-system=github` and pass the token through `--git-token`.
`--github-repository` and `--github-token` are no longer accepted.

The scenario cross-compiles the selected Go package for `linux/amd64` and
`linux/arm64` with CGO disabled, then pushes a missing Git tag and verifies its
remote commit.
[JReleaser](../../modules/jreleaser/README.md) publishes both executables and a
shared SHA-256 checksum file under that tag.

Set `--jreleaser-image-registry`, `--jreleaser-image-repository`, or
`--jreleaser-image-tag` before `publish` to override the JReleaser runtime image.

```bash
dagger api call -m ./scenarios/go-ci \
  --source=../kelm \
  publish \
    --package=./cmd/kelm \
    --version-file=internal/version/version.go \
    --git-system=github \
    --git-token=env://GITHUB_TOKEN
```

If artifact upload fails, the Git tag and any versioned image remain; a public
release may be missing files.
Retry from the same checkout to upload the binaries and checksum again.
JReleaser replaces files with the same name when repository policy allows it.

### Kelm GitHub Actions pattern

Pin `GO_CI_SCENARIO` to the new `scenarios/go-ci/vX.Y.Z` release created after
these changes pass. The following workflow belongs in Kelm as
`.github/workflows/publish.yaml`; replace `vX.Y.Z` with that release. It runs on
pushes to `master` affecting the version file, checks out the pushed commit, and
runs `verify-app` before one `publish` call with the same source and
package. Verification still runs when the release itself will skip.

```yaml
name: Publish

on:
  push:
    branches: [master]
    paths: [internal/version/version.go]

permissions:
  contents: write
  packages: write

concurrency:
  group: kelm-release
  cancel-in-progress: false

env:
  # renovate: datasource=github-releases depName=dagger/dagger versioning=semver extractVersion=^v?(?<version>[0-9]+\.[0-9]+\.[0-9]+)$
  DAGGER_VERSION: 1.0.0
  # renovate: datasource=github-tags depName=riftonix/daggerverse versioning=semver extractVersion=^scenarios/go-ci/v(?<version>.*)$
  GO_CI_SCENARIO: github.com/riftonix/daggerverse/scenarios/go-ci@scenarios/go-ci/vX.Y.Z

jobs:
  publish:
    name: Publish Go application
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v7
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Set up Dagger
        uses: dagger/dagger-for-github@v8.4.1
        with:
          version: ${{ env.DAGGER_VERSION }}
      - name: Verify Go application
        run: dagger api call -m "$GO_CI_SCENARIO" --source=. verify-app --package=./cmd/kelm
      - name: Publish Go application
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          dagger api call -m "$GO_CI_SCENARIO" \
            --source=. \
            publish \
            --package=./cmd/kelm \
            --version-file=internal/version/version.go \
            --image-repository=ghcr.io/riftonix/kelm \
            --make-latest \
            --git-system=github \
            --registry-login='${{ github.actor }}' \
            --registry-password=env://GITHUB_TOKEN \
            --git-token=env://GITHUB_TOKEN
```

Keep Kelm's existing pull request workflow and its read-only `contents`
permission unchanged.

## Override the Go runtime

The scenario delegates the Go checks to the local [Go module](../../modules/go/README.md).
The default is the public `docker.io/library/golang` image [pinned in the scenario](src/go_ci/main.py)
and managed by Renovate. Set `--go-image-registry`, `--go-image-repository`, or `--go-image-tag` before
`verify-app` to override the corresponding part of the image reference. The
image needs `go`, `gofmt`, `sh`, and `find`; provide a C toolchain if the project
uses CGO.

Go commands run as UID `65532` by default. Set `--go-container-user-id` to select
a different numeric UID. The module configures writable caches and temporary paths
for that UID.

```bash
dagger api call -m ./scenarios/go-ci --source=../kelm --go-image-tag=1.26.11 verify-app --package=./cmd/kelm
dagger api call -m ./scenarios/go-ci --source=../kelm --go-container-user-id=12345 verify-app --package=./cmd/kelm
```

The selected image supplies the toolchain for every check. With `GOTOOLCHAIN=local`,
Go does not download another toolchain: the root `go.mod`'s `go` directive must be
compatible with the image, while a newer `toolchain` recommendation does not set
an additional minimum. `GOWORK=off` keeps verification in root-module mode even
when the source contains `go.work`.

## Scenario tests

```bash
make tests scenario go-ci
```

See the [Daggerverse authoring guide](../../docs/how-to/write-dagger-ci-modules-and-tests.md)
for the test module conventions.
