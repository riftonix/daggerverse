# Publish Go Release Artifacts Tasks

## 1. Return the Go executable

- [x] 1.1 Change `modules/go.build` to return the executable `dagger.File` from the evaluated build while retaining the package input and Go diagnostics. Update `make tests module go` to evaluate file-returning calls, run the executable and check its embedded content, and retain compilation and validation failure coverage. Document the explicit `build ... export` call in the Go module README.
- [x] 1.2 Update `verify-app` to explicitly evaluate the file-returning build and discard the file. In `make tests scenario go-ci`, retain the existing success, linker failure, and plain-source cases and check that verification still returns only a summary.

## 2. Route versioned publication through `publish`

- [x] 2.1 Replace `go-ci.publish-image` with `publish`. Validate the destination keys and their associated credentials, derive one version and tag, and resolve the expected checkout commit and remote tag. Test absent destinations, invalid inputs, missing credentials, stale local tags, remote errors, and a tag pointing at another commit. Document the CLI migration.
- [x] 2.2 Move OCI publication behind the image destination. Record the release commit and package, resolve the destination tag with fresh metadata, and reuse only matching images. Extend the existing OCI registry contract tests to cover the published digest, matching image reuse, a conflicting image, and the existing build and push diagnostics. Update the image-only example.

## 3. Optionally publish a new image as latest

- [x] 3.1 Add `--make-latest` to `go-ci`. Publish the versioned tag with `Container.publish`, then call it again on the same container for `latest` when requested. Retain release identity and Git ordering tests. Cover the default leaving `latest` unchanged, opt-in tags sharing a digest, flag rejection without an image destination, reuse leaving `latest` untouched, and a rejected second push leaving the versioned image in place without a new Git tag. Update the image-only example and document that the flag does not promote an existing image.

## 4. Publish GitHub Release assets with JReleaser

- [x] 4.1 Add optional `target_platform` to `modules/go.build` for Linux AMD64 and ARM64 cross-compilation with CGO disabled. Confirm both output architectures without executing the foreign binary and preserve default `go.build` and `verify-app` behavior.
- [x] 4.2 Add `modules/jreleaser` with one `make_release` operation using the pinned slim image. Mount the checkout, configuration, and list of prebuilt files; inject `git_token` as a Dagger secret for the configured release provider and propagate CLI diagnostics. Cover passing multiple files to one CLI invocation and error propagation, and document the inputs.
- [x] 4.3 Wire JReleaser into `go-ci.publish` for GitHub-only and combined calls. Build the fixed Linux AMD64 and ARM64 targets with `go.build`, then publish both binaries and their shared SHA-256 checksum file through one module call after verifying the remote Git tag. Use local Git fixtures to cover a mismatched Git remote and an ARM64 build failure before tagging. Document the binary-only and combined Kelm calls, token permissions, and same-name asset replacement on retry.

## Workflow follow-up

- Release a new `go-ci` version after the Go module and scenario checks pass. Update Kelm to call `publish` with both destinations and `--make-latest` for stable releases. Verify that the versioned image and `latest` resolve to the same digest and that the image and GitHub Release assets correspond to the same Git tag and commit.
