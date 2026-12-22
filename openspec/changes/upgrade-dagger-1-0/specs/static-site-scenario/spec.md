## MODIFIED Requirements

### Requirement: Engine Backed Verification
The static-site scenario SHALL verify static sites by composing explicit content mounts into the constructor `source` directory and passing the resulting site tree to the selected static-site engine module via the `site_engine` input.

#### Scenario: Scenario verifies a Hugo site
- **WHEN** a caller passes an npm-based site source, optional content mounts, `site_engine`, and base URL to the static-site scenario
- **THEN** the scenario validates the composed site using the Hugo module
- **AND** the verification function SHALL NOT accept a separate site directory input

### Requirement: Engine Backed Rendering
The static-site scenario SHALL render static sites by composing explicit content mounts into the constructor `source` directory and returning the rendered directory from the selected engine module via the `site_engine` input.

#### Scenario: Scenario renders a Hugo site
- **WHEN** a caller passes an npm-based site source, optional content mounts, `site_engine`, and base URL to the static-site scenario
- **THEN** the scenario returns the rendered composed site using the Hugo module
- **AND** the render function SHALL NOT accept a separate site directory input

### Requirement: Static Site Source Constructor
The static-site scenario SHALL accept its primary site source directory through a constructor input named `source`.

#### Scenario: Construct static-site scenario with source
- **WHEN** a caller constructs the static-site scenario with a site directory
- **THEN** the public constructor input SHALL be named `source`
- **AND** static-site operations SHALL use that directory as the site source tree

#### Scenario: Static-site CLI uses source before function name
- **WHEN** a caller invokes the static-site scenario from the Dagger CLI
- **THEN** the documented command shape SHALL pass the site directory as `api call --source=<dir> <function>`
- **AND** the command SHALL NOT require a function-level `--site` directory input

## ADDED Requirements

### Requirement: Static Site Engine Input Name
The static-site scenario SHALL name its static-site engine selector input `site_engine` (`--site-engine` on the CLI) on `verify_site` and `render_site` to avoid colliding with Dagger 1.0's built-in global `--engine` CLI flag.

#### Scenario: Caller selects static-site engine on Dagger 1.0
- **WHEN** a caller invokes `verify-site` or `render-site` through the Dagger 1.0 CLI
- **THEN** the function SHALL expose `--site-engine` (defaulting to `hugo`)
- **AND** the function SHALL NOT expose an `engine` input or backwards-compatibility alias for `--engine`
