## 1. Git Module Component File Filtering (`modules/git` v1.1.0)

- [ ] 1.1 Add optional `component_files: list[str] | None = None` parameter to `Git.get_changed_components` in `modules/git/src/git/main.py` and `Components.get_changed_components` in `modules/git/src/git/components.py`.
- [ ] 1.2 Implement component-relative path/glob matching and validation (reject empty or `..`-escaping patterns) while preserving `shared_paths` and `single_component` behavior.
- [ ] 1.3 Add Dagger-native tests in `modules/git/tests/` covering `component_files` exact match (`Chart.yaml`), glob match, mixed-component commits, `shared_paths` override, `single_component=true`, and invalid patterns.
- [ ] 1.4 Update `modules/git/README.md` with `component_files` usage examples and run `make tests module git`.

## 2. Helm CI Publication Semantics Alignment (`scenarios/helm-ci` v1.5.0)

- [ ] 2.1 Make `git_tag_prefix` optional (`str | None = None`) in `get_chart_release_tag` and `publish_chart` in `scenarios/helm-ci/src/helm_ci/main.py`, adding Git ref name validation aligned with `scenarios/go-ci`.
- [ ] 2.2 Add `skip_git_tag: bool = False` to `publish_chart` and mark `publish_chart` with `@function(cache="never")` (or uncached external checks).
- [ ] 2.3 Update `publish_chart` to authenticate the Helm module before calling `modules/helm.is_already_published`, verify existing remote tags against `HEAD` (failing on commit mismatch), and handle all four `(tag_exists, already_published)` states plus `skip_git_tag=true`.
- [ ] 2.4 Update and expand Dagger-native tests in `scenarios/helm-ci/tests/` covering:
  - unprefixed `v<version>` release tag and prefixed `<prefix>/v<version>` release tag;
  - `skip_git_tag=true` publish and OCI-already-published skip (without Git metadata or `git_token`);
  - existing remote tag pointing to an older commit failing without pushing to OCI;
  - partial release recovery (tag on `HEAD` without OCI chart; OCI chart without tag);
  - full idempotent skip when both tag on `HEAD` and OCI chart exist.
- [ ] 2.5 Update `scenarios/helm-ci/README.md` and `docs/how-to/run-helm-checks-through-helm-ci.md` to document optional `git_tag_prefix`, `--skip-git-tag`, composite Go+Helm release usage, and the unified existing-tag semantics.
- [ ] 2.6 Run `make tests scenario helm-ci` and repository linters/checks.

## 3. Release Coordination

- [ ] 3.1 Release `modules/git/v1.1.0` after `modules/git` changes merge.
- [ ] 3.2 Coordinate `riftonix/helm-shared` `publish.yaml` narrowing to `Chart.yaml`, then release `scenarios/helm-ci/v1.5.0`.
- [ ] 3.3 Archive this OpenSpec change into `openspec/specs/git-module/spec.md` and `openspec/specs/helm-ci-scenario/spec.md`.
