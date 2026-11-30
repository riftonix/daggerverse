# JReleaser Module Delta Specification

## Purpose

Run JReleaser from Dagger to publish prebuilt artifacts through a configured release provider.

## ADDED Requirements

### Requirement: Run JReleaser with prebuilt files

The system SHALL expose `modules/jreleaser` with a required Git checkout input named `source`, a pinned default runtime image, and one `make_release` operation. Callers SHALL be able to override the image registry, repository, and tag independently. `make_release` SHALL accept a JSON configuration, a list of prebuilt files, and a `git_token` Dagger secret. It SHALL make the files available to one CLI invocation under their supplied names and report CLI failures without exposing the token.

#### Scenario: Publish prebuilt files

- **GIVEN** a valid checkout, a configuration for GitHub publication, an existing remote Git tag, and two prebuilt files with distinct names
- **WHEN** the caller supplies the checkout as `source` and runs `make_release` with a token that permits publication
- **THEN** one JReleaser invocation publishes both files according to the supplied configuration without compiling them.

#### Scenario: Select a different JReleaser runtime

- **WHEN** a caller supplies a compatible `image_registry`, `image_repository`, or `image_tag` override and runs `make_release`
- **THEN** the CLI runs from the selected runtime image.

#### Scenario: Connect to a local release API

- **GIVEN** the selected provider's API endpoint targets `release-api` and the port of a Dagger service
- **WHEN** the caller runs `make_release` with that `api_service`
- **THEN** JReleaser can reach the supplied service at that hostname and port.

#### Scenario: Report a failed JReleaser invocation

- **WHEN** JReleaser fails to publish the files
- **THEN** the call fails with the CLI diagnostic and does not reveal the token.

### Requirement: Scope the token to the configured release provider

The system SHALL inject `git_token` only through the JReleaser credential variable for the one enabled release provider in the JSON configuration.

#### Scenario: Use a GitLab release configuration

- **WHEN** `release.gitlab` is the only enabled provider
- **THEN** JReleaser receives `git_token` through `JRELEASER_GITLAB_TOKEN`.

#### Scenario: Reject ambiguous or missing providers

- **WHEN** the configuration enables no supported release provider or enables more than one
- **THEN** `make_release` fails with a configuration diagnostic before invoking JReleaser.
