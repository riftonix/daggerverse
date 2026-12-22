# JReleaser

Run `jreleaser release` in the pinned `jreleaser/jreleaser-slim` image. The module
accepts a Git checkout, a JSON configuration, prebuilt files, and a release provider
token. It stages the files by name under `/release-assets`; list those paths
under `files.artifacts` in the JReleaser configuration. The configuration
selects one enabled release provider, a previously pushed tag, and release
behavior. The module supplies `--git-token` through the selected provider's
secret environment variable, such as `JRELEASER_GITHUB_TOKEN` or
`JRELEASER_GITLAB_TOKEN`.

When composing the module from Dagger, pass `api_service` to make a local API
service reachable at `release-api`. Point the selected provider's `apiEndpoint`
in the configuration to that hostname and the service port. For an external
API, configure its endpoint without passing a service.

```bash
dagger api call -m ./modules/jreleaser \
  --source=../my-app \
  make-release \
  --config=./jreleaser.json \
  --files=./my-app-linux-amd64 \
  --files=./my-app-linux-arm64 \
  --git-token=env://GITHUB_TOKEN
```

The token needs permission to write releases in the selected repository.
Use `--git-remote` if the checkout uses a remote other than `origin`.
Override the runtime image with `--image-registry`, `--image-repository`, or
`--image-tag` before `make-release`. The runtime must support Linux AMD64 and provide
the `jreleaser` command. The assets can target any platform.

Run the contract checks with `make tests module jreleaser`. See the
[repository documentation](../../docs/README.md) for Dagger module conventions.
