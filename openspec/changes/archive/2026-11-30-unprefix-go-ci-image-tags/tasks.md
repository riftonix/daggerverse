# Unprefix Go CI Image Tags Tasks

## 1. Update versioned OCI publication

- [x] 1.1 Separate OCI and Git tag derivation in `scenarios/go-ci/src/go_ci/release.py` and report the full version in the OCI validation diagnostic. Update the existing publication and retry contract tests in `scenarios/go-ci/tests/src/tests/release.py` to assert the unprefixed image reference and unchanged Git tags, including the scoped tag and invalid version diagnostic.
- [x] 1.2 Update the scenario README's versioned publication format and examples. Check that the OCI examples use the version verbatim and that the Git examples retain `v` and the optional prefix.
- [x] 1.3 Verify the revised release contract with `make tests scenario go-ci` when the Dagger run is explicitly authorized, and validate the change with `openspec validate unprefix-go-ci-image-tags --strict`.

## Workflow follow-up

- Before syncing or archiving the later of this change and `publish-go-release-artifacts`, reconcile their shared version-derivation requirement so it preserves both changes.
- After verification, release a new scenario tag and update the Kelm publication pin separately. If an unprefixed `0.2.0` image is needed, explicitly publish from the original release checkout; changing the pin alone does not trigger publication.
