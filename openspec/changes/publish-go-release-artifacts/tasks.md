# Publish Go Release Artifacts Tasks

## 1. Return the Go executable

- [x] 1.1 Change `modules/go.build` to return the executable `dagger.File` from the evaluated build while retaining the package input and Go diagnostics. Update `make tests module go` to evaluate file-returning calls, run the executable and check its embedded content, and retain compilation and validation failure coverage. Document the explicit `build ... export` call in the Go module README.
- [x] 1.2 Update `verify-app` to explicitly evaluate the file-returning build and discard the file. In `make tests scenario go-ci`, retain the existing success, linker failure, and plain-source cases and check that verification still returns only a summary.

## 2. Route versioned publication through `publish`

- [x] 2.1 Replace `go-ci.publish-image` with `publish`. Validate the destination keys and their associated credentials, derive one version and tag, and resolve the expected checkout commit and remote tag. Test absent destinations, invalid inputs, missing credentials, stale local tags, remote errors, and a tag pointing at another commit. Document the CLI migration.
- [x] 2.2 Move OCI publication behind the image destination. Record the release commit and package, resolve the destination tag with fresh metadata, and reuse only matching images. Extend the existing OCI registry contract tests to cover the published digest, matching image reuse, a conflicting image, and the existing build and push diagnostics. Update the image-only example.

## 3. Publish GitHub Release assets and coordinate finalization

- [ ] 3.1 Add GitHub Release lookup, draft creation, asset upload and checksum verification. Use `go.build` for the Linux AMD64 executable. Cover GitHub-only publication with a test endpoint, including the downloaded bytes and checksum, missing or conflicting assets, mismatched Git remote, and the absence of Buildpacks and OCI calls. Document the binary-only call and token requirements.
- [ ] 3.2 Coordinate both destinations in one `publish` call. Upload requested artifacts before pushing a new tag, verify the tag commit, and only then finalize the GitHub draft. Test combined publication and recovery from pre-seeded complete or partial states, including missing assets, a published image with no tag, and an unfinalized draft. Use local Git fixtures for tag preparation and rejection; verify pushed ref behavior in `make tests module git` if Git primitives change. Document the combined Kelm workflow with `verify-app` first and the same source and package for both calls.

## Workflow follow-up

- Release a new `go-ci` version after the Go module and scenario checks pass. Update Kelm to call `publish` with both destinations and verify that the OCI tag and the GitHub Release assets correspond to the same Git tag and commit.
