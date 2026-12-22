## Purpose

Define the provider-neutral static-site scenario contract for rendering,
verification, engine dispatch, explicit content composition, and content mount
collision validation.

## Requirements

### Requirement: Static Site Scenario
The repository SHALL provide a `scenarios/static-site` Dagger scenario for provider-neutral static-site verification and rendering.

#### Scenario: Scenario exists
- **WHEN** a caller invokes the `static-site` scenario
- **THEN** the scenario exposes static-site functions backed by reusable modules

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

### Requirement: Explicit Content Composition
The static-site scenario SHALL accept aligned external content source, source path, target path, and contributor inputs and materialize their files in the Hugo site tree before verification or rendering.

#### Scenario: External content is rendered at the selected target
- **WHEN** a caller supplies a directory, source path, target path, and contributor name as a content mount
- **THEN** the scenario includes the source files under the target path in the rendered site

#### Scenario: Site renders without Go metadata
- **WHEN** a caller composes external content into an npm-based Hugo site with no Go module files
- **THEN** verification and rendering complete without Hugo Module resolution

### Requirement: Content Mount Collision Validation
The static-site scenario SHALL reject content mounts when more than one contributor maps a file to the same target path.

#### Scenario: Unique content paths pass
- **WHEN** all mounted files have unique target paths
- **THEN** the scenario accepts and composes the mounts

#### Scenario: Duplicate content paths fail
- **WHEN** two or more mounts map files to the same target path
- **THEN** the scenario fails before invoking Hugo and identifies the conflicting path and contributors

### Requirement: Extensible Static Site Engines
The static-site scenario SHALL be structured so future engines can be added for common static-site verification and rendering without replacing provider workflow commands.

#### Scenario: Unsupported engine is rejected
- **WHEN** a caller selects an engine that is not implemented
- **THEN** the scenario fails with a clear unsupported engine error

#### Scenario: Future engine can be added
- **WHEN** a new static-site engine module such as Jekyll is introduced
- **THEN** the scenario can route verification and rendering to that engine while preserving the provider-neutral publication boundary

### Requirement: Provider Neutral Inputs
The static-site scenario SHALL accept already computed site URLs and a caller-provided `source` tree and SHALL NOT derive GitHub or GitLab preview metadata from provider-specific environment variables.

#### Scenario: Caller supplies preview URL
- **WHEN** a GitHub Actions or GitLab CI workflow calls the scenario for a preview
- **THEN** the workflow passes the preview base URL explicitly
- **AND** the workflow passes the checked-out site tree through `source`
- **AND** the scenario SHALL NOT inspect provider-specific event environment variables or checkout policy

### Requirement: Provider Publication Boundary
The static-site scenario SHALL NOT publish to GitHub Pages, publish to GitLab Pages, manage deployment environments, delete previews, or comment on pull requests or merge requests.

#### Scenario: CI publishes scenario output
- **WHEN** the scenario returns a rendered static-site directory
- **THEN** the provider workflow remains responsible for publishing that directory and managing preview lifecycle

### Requirement: Dagger Native Static Site Tests
The static-site scenario SHALL include a Dagger test module that can be run through the repository scenario test target.

#### Scenario: Static-site tests are discoverable
- **WHEN** the repository test matrix scans scenario test directories
- **THEN** the static-site scenario is eligible because `scenarios/static-site/tests/dagger.json` exists

### Requirement: Multi Component Documentation Mount Layout
The static-site automation SHALL support composing component documentation and OpenSpec content through explicit directory mounts without Hugo Modules.

#### Scenario: Daggerverse docs module is mounted under component documentation
- **WHEN** a caller mounts a component `docs/content` directory
- **THEN** the caller can select a target such as `content/docs/components/daggerverse`

#### Scenario: Container images docs module is mounted under component documentation
- **WHEN** a caller mounts the container images `docs/content` directory
- **THEN** the caller can select `content/docs/components/container-images` as its target

#### Scenario: OpenSpec specs are mounted under shared specs
- **WHEN** a caller mounts a component `openspec/specs` directory
- **THEN** the caller can select `content/docs/specs` as the specs target

#### Scenario: OpenSpec archive is mounted under shared changes archive
- **WHEN** a caller mounts a component `openspec/changes/archive` directory
- **THEN** the caller can select `content/docs/changes/archive` as its target

#### Scenario: Main site render validates composed modules
- **WHEN** static-site automation renders the main Hugo site with explicit content mounts
- **THEN** the rendered site includes component documentation, shared specs, and shared archived changes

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

### Requirement: Static Site Hugo Runtime Image Inputs
The static-site scenario SHALL expose Hugo runtime image and npm registry inputs on its public constructor when Hugo is a supported engine.

#### Scenario: Construct static-site scenario with Hugo image inputs
- **WHEN** a caller constructs the static-site scenario for Hugo-backed operations
- **THEN** the constructor SHALL accept `hugo_image_registry`, `hugo_image_repository`, `hugo_image_tag`, `hugo_container_user_id`, and `npm_registry`
- **AND** each image input SHALL default to the Hugo module default for the same runtime image field

#### Scenario: Verify passes Hugo image inputs
- **WHEN** a caller verifies a Hugo site through the static-site scenario
- **THEN** the scenario SHALL pass the configured Hugo runtime image and npm registry inputs to the Hugo module

#### Scenario: Render passes Hugo image inputs
- **WHEN** a caller renders a Hugo site through the static-site scenario
- **THEN** the scenario SHALL pass the configured Hugo runtime image and npm registry inputs to the Hugo module
- **AND** the rendered output SHALL come from the configured Hugo execution image

#### Scenario: Static-site workflow pins Hugo image tag
- **WHEN** a CI workflow needs reproducible Hugo rendering
- **THEN** it SHALL be able to pin the Hugo runtime through `hugo_image_tag`
- **AND** the pin SHALL be visible in the workflow rather than hidden in the Hugo module dependency default

#### Scenario: Static-site tests avoid direct Hugo module calls
- **WHEN** static-site scenario tests exercise Hugo-backed scenario operations
- **THEN** they SHALL call the static-site scenario API with configured Hugo runtime inputs
- **AND** direct Hugo module integration checks SHALL live in the Hugo module tests

### Requirement: Static Site Hugo Container User Input
The static-site scenario SHALL expose a prefixed Hugo container execution user input because it composes the Hugo module for Hugo-backed operations.

#### Scenario: Caller configures Hugo container user through static-site
- **WHEN** a caller constructs the static-site scenario with `hugo_container_user_id`
- **THEN** Hugo-backed verify and render operations SHALL pass that value to the Hugo module as `container_user_id`

#### Scenario: Static-site does not expose generic user_id
- **WHEN** a caller uses the updated static-site scenario API
- **THEN** the scenario SHALL NOT expose a generic `user_id` input for Hugo execution
- **AND** callers SHALL use `hugo_container_user_id` when they need to configure Hugo container execution user

### Requirement: Static Site Engine Input Name
The static-site scenario SHALL name its static-site engine selector input `site_engine` (`--site-engine` on the CLI) on `verify_site` and `render_site` to avoid colliding with Dagger 1.0's built-in global `--engine` CLI flag.

#### Scenario: Caller selects static-site engine on Dagger 1.0
- **WHEN** a caller invokes `verify-site` or `render-site` through the Dagger 1.0 CLI
- **THEN** the function SHALL expose `--site-engine` (defaulting to `hugo`)
- **AND** the function SHALL NOT expose an `engine` input or backwards-compatibility alias for `--engine`
