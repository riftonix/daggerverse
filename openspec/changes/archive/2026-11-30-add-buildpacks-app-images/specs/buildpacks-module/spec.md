# Buildpacks Module Delta Specification

## Purpose

Build runnable application images from source with Cloud Native Buildpacks and make the result available for explicit publication.

## ADDED Requirements

### Requirement: Detect a compatible buildpack group

The system SHALL expose `detect` for a source `Directory` and a selected CNB builder. It SHALL run the builder's detection phase without building or publishing an image and SHALL return the detector's log output for caller inspection.

#### Scenario: Source matches the builder

- **GIVEN** the builder can resolve a buildpack group for `source`
- **WHEN** the caller runs `detect`
- **THEN** detection succeeds without a destination image reference or registry push credentials
- **AND** it returns the detector log that identifies the detected buildpack group.

#### Scenario: No group matches

- **GIVEN** the builder cannot resolve a group for `source`
- **WHEN** the caller runs `detect` or evaluates `build`
- **THEN** the operation fails with the detection diagnostic and publishes nothing.

### Requirement: Build and explicitly publish the application image

The system SHALL expose `build` returning the runnable application image as a `dagger.Container`, without requiring a Dockerfile or publishing during the build. The caller SHALL be able to publish that container to an explicit image reference using Dagger's registry authentication and publication operations.

#### Scenario: Run an unpublished build

- **GIVEN** buildable source and a compatible builder
- **WHEN** the caller builds and starts the returned image with its default process
- **THEN** the built application runs without a prior push.

#### Scenario: Publish the same build

- **GIVEN** the built container and permission to push to a destination tag
- **WHEN** the caller publishes it, supplying a Dagger secret if authentication is needed
- **THEN** the tag resolves to the application image and the returned reference includes its digest.

#### Scenario: Registry rejects the push

- **GIVEN** the caller lacks permission to push to the destination
- **WHEN** the caller publishes the container
- **THEN** publication fails with the registry diagnostic and returns no success reference.
