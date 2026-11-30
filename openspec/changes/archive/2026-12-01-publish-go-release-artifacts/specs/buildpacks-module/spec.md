# Buildpacks Module Delta Specification

## MODIFIED Requirements

### Requirement: Build and explicitly publish the application image

The system SHALL expose `build` returning the runnable application image as a `dagger.Container`, without requiring a Dockerfile or publishing to a caller's registry during the build. The caller SHALL be able to use Dagger's `Container.with_registry_auth` and `Container.publish` on the returned container to publish it to one or more explicitly selected tags or registries without rebuilding it.

#### Scenario: Run an unpublished build

- **GIVEN** buildable source and a compatible builder
- **WHEN** the caller builds and starts the returned image with its default process
- **THEN** the built application runs without a prior push to a destination registry.

#### Scenario: Publish the same build

- **GIVEN** the built container and permission to push to a destination tag
- **WHEN** the caller invokes `Container.publish`, using `Container.with_registry_auth` with a Dagger secret if the registry requires authentication
- **THEN** the tag resolves to the application image and the returned reference includes its digest.

#### Scenario: Publish one build to multiple registries

- **GIVEN** the caller has built the container once and has valid credentials for two destination registries
- **WHEN** the caller uses `Container.with_registry_auth` for each registry and calls `Container.publish` for each destination reference
- **THEN** both destinations serve the application image from the same build without running the Buildpacks build again.

#### Scenario: Registry rejects the push

- **GIVEN** the caller lacks permission to push to the destination
- **WHEN** the caller publishes the container
- **THEN** publication fails with the registry diagnostic and returns no success reference.
