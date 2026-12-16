## 1. Git Module Component File Filtering (`modules/git` v1.1.0)

- [x] 1.1 Add optional `component_files: list[str] | None = None` parameter to `Git.get_changed_components` in `modules/git/src/git/main.py` and `Components.get_changed_components` in `modules/git/src/git/components.py`.
- [x] 1.2 Implement dedicated `component_files` validation (rejecting empty/whitespace, leading/trailing `/`, `.`, `//`, `..`, NUL) and POSIX glob matching via `PurePosixPath.full_match` (`*` single-segment, `**` recursive), guarding `changed_file == component`, and preserving `shared_paths` and `single_component` (repository-root-relative) behavior.
- [x] 1.3 Add Dagger-native tests in `modules/git/tests/` covering `component_files` exact match (`Chart.yaml`), single-segment `*` vs recursive `**` globs, mixed-component commits, `shared_paths` override, `single_component=true` (root-relative), and invalid patterns.
- [x] 1.4 Update `modules/git/README.md` and `docs/reference/git.md` with `component_files` signature and usage examples, then run `make tests module git`.

## 2. Helm CI Publication Semantics Alignment (`scenarios/helm-ci` v1.5.0)

- [x] 2.1 Make `git_tag_prefix` optional (`str | None = None`) in `get_chart_release_tag` and `publish_chart` in `scenarios/helm-ci/src/helm_ci/main.py` (treating `None` and `""` as unprefixed, rejecting non-empty prefixes that normalize to empty or invalid Git ref names, aligned with `scenarios/go-ci`).
- [x] 2.2 Add `skip_git_tag: bool = False` and `registry_service: dagger.Service | None = None` to `publish_chart`, apply `@function(cache="never")`, and add per-attempt cache busters on the inner Git (`.git/dagger-release-attempt`, `DAGGER_TAG_LOOKUP_ID`) and Helm (`DAGGER_OCI_LOOKUP_ID`) containers.
- [x] 2.3 Update `publish_chart` to:
  - ignore `git_tag_prefix` and skip all Git module calls when `skip_git_tag=true`;
  - bind `registry_service` (when provided) and authenticate via `with_registry_login` before `is_already_published`;
  - run `with_dependency_update` only when `not already_published`;
  - verify existing remote tags against `HEAD` (failing on commit mismatch before OCI push), handle all four `(tag_exists, already_published)` states, and push + verify new tags via `create_tag`/`push_tag(refs/tags/...)`/`git ls-remote` (reporting published chart reference if tag push fails).
- [x] 2.4 Update and expand Dagger-native tests in `scenarios/helm-ci/tests/` using a local OCI registry service (`registry_service`) covering:
  - unprefixed `v<version>` (omitted and `""`) and prefixed `<prefix>/v<version>` release tags, plus invalid prefix rejection;
  - `skip_git_tag=true` publish and OCI-already-published skip (without Git metadata or `git_token`, ignoring `git_tag_prefix`);
  - existing remote tag pointing to an older commit failing without pushing to OCI;
  - partial release recovery (tag on `HEAD` without OCI chart; OCI chart without tag);
  - full idempotent skip when both tag on `HEAD` and OCI chart exist;
  - tag push failure after successful OCI push reporting both the published chart and Git diagnostic.
- [x] 2.5 Update `scenarios/helm-ci/README.md` and `docs/how-to/run-helm-checks-through-helm-ci.md` to document optional `git_tag_prefix`, `--skip-git-tag`, composite Go+Helm release usage, and the unified existing-tag semantics.
- [ ] 2.6 Run `make tests scenario helm-ci` and repository linters/checks.

## 3. Release Coordination

- [ ] 3.1 Release `modules/git/v1.1.0` after `modules/git` changes merge.
- [ ] 3.2 Coordinate `riftonix/helm-shared` `publish.yaml` narrowing to `Chart.yaml`, then release `scenarios/helm-ci/v1.5.0`.
- [ ] 3.3 Archive this OpenSpec change into `openspec/specs/git-module/spec.md` and `openspec/specs/helm-ci-scenario/spec.md`.
