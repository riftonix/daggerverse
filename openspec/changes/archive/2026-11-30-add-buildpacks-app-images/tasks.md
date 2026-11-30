# Buildpacks Application Image Tasks

## 1. Buildpacks module

- [x] 1.1 Add `modules/buildpacks` with shared builder setup and `detect`. In the neighboring Dagger test module, verify that a supported fixture passes and an unsupported source fails with detection diagnostics.
- [x] 1.2 Implement `build`: the creator exports to an ephemeral `registry:2` service and Dagger pulls the image through `Container.from_(..., registry_service=registry)`. Exercise the returned image's default process and publish it to a test registry; check the returned digest against the published tag. Include these checks in `make tests module buildpacks`.
- [x] 1.3 Add a short module README with working `detect`, `build` and authenticated `build publish` examples, a builder tag override and a link to `docs/README.md`. Add the module to the root README's Modules list.

## 2. Go CI integration

- [x] 2.1 Add the local Buildpacks dependency and `build-image(package)` to `scenarios/go-ci`. Reuse Go package validation and delegate the module source and selected target to Buildpacks. Extend `make tests scenario go-ci` to run the existing `./cmd/app` fixture as an image, check its embedded output, reject an invalid package, and retain the existing `verify-app` coverage.
- [x] 2.2 Document verification, building, and direct `build-image ... publish` in the scenario README. Check the examples against the public API. Add `go-ci` under Scenarios in the root `README.md` with a short description and `https://github.com/riftonix/daggerverse/scenarios/go-ci`, matching the neighboring entries.

## 3. Versioned Go image publication

- [x] 3.1 Add the `publish-image` inputs, version-file parsing, and versioned OCI and Git tag derivation. Test the Kelm declaration, an optional Git tag prefix, and diagnostics for invalid release inputs, including incomplete registry authentication.
- [x] 3.2 Add the local Git dependency, runtime inputs, and remote release tag gate. Use a Git fixture to verify that an existing remote tag skips before image build, a local-only tag does not skip, and a Git lookup failure stops the call.
- [x] 3.3 Compose `build-image`, registry authentication, OCI push, and Git tagging. In `make tests scenario go-ci`, use a test OCI registry and a local bare Git repository to compare the published digest, verify that build and OCI failures stop before Git push, and check that a Git push rejection after publication reports the published reference and the Git diagnostic. Verify the pushed tag's commit in `make tests module git`.
- [x] 3.4 Document the `publish-image` CLI example, Git runtime overrides, authentication, and retry behavior in the scenario README. Include the Kelm workflow pattern and check that it runs `verify-app` before publication with the same source and package.

## Workflow follow-up

- Release a new `scenarios/go-ci/vX.Y.Z` from `daggerverse` after the Buildpacks and Go CI checks pass. Confirm that the scenario tag includes both local dependencies.
- In `riftonix/kelm`, add `.github/workflows/publish.yaml` pinned to that release. Check that it runs only on pushes to `master` affecting `internal/version/version.go`, checks out the pushed commit, and gates one `publish-image` call for `./cmd/kelm` on `verify-app`.
- Verify the first Kelm release in GHCR and Git: the versioned image resolves to the reported digest, the tag points to the released commit, and rerunning the workflow skips publication. Verify that the existing pull request workflow remains read-only.
