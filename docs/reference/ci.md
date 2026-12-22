# CI And Component Test Conventions

## Pull Request CI

Pull request CI is defined in `.github/workflows/ci.yaml`.

The workflow targets pull requests to the repository default branch and uses `dagger/dagger-for-github` with the repository-aligned Dagger CLI version.

The `prepare-targets` job uses the local `modules/git` module to compare the pull request merge commit with its first parent. All directly changed modules and scenarios that still exist in the merge commit enter the test matrix. Each component must provide its test manifest:

```text
modules/<module>/tests/dagger.json
scenarios/<scenario>/tests/dagger.json
```

If a selected component is missing its test manifest or does not expose a callable `all()`, CI fails. Changes to `Makefile` or `.github/workflows/ci.yaml` select all components. If the matrix is empty, CI skips the test job. The `quality` job still runs repository-wide checks.

## Test Layout

When adding Dagger-native tests for a module or scenario, place them next to the component:

```text
modules/<module>/tests/
├── dagger.json
├── pyproject.toml
└── src/
```

```text
scenarios/<scenario>/tests/
├── dagger.json
├── pyproject.toml
└── src/
```

The test module should depend on its parent component through a local dependency and call the parent public API from test functions.

The test module should expose an aggregate function named `all` for CI.

For practical implementation guidance, see [Write Dagger CI modules and tests](../how-to/write-dagger-ci-modules-and-tests.md).

## Command Interface

The root `Makefile` is the canonical command interface for local and CI checks:

```bash
make tests module <name>
make tests scenario <name>
make lint-check
make lint-check module <name>
make lint-check scenario <name>
make format-check
make format-check module <name>
make format-check scenario <name>
```

CI should call these commands instead of duplicating raw `dagger api call` invocations in workflow YAML.
