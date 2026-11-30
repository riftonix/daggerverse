"""Contract checks for versioned Go image publication."""

import re
import shlex
from collections.abc import Awaitable
from unittest import TestCase
from uuid import uuid4

from dagger import Directory, ExecError, QueryError, Service, dag

APP_PACKAGE = "./cmd/app"
VERSION_FILE = "internal/version/version.go"
VERSION = "0.1.4"
RELEASE_TAG = f"v{VERSION}"
REGISTRY_PASSWORD = "buildpacks-fixture"
REGISTRY_HTPASSWD = "fixture:$2b$05$abcdefghijklmnopqrstuuF1npI0Fxbel3KzzX81bidoVIdGA0EG.\n"
# renovate: datasource=docker depName=library/registry versioning=regex:^(?<compatibility>2)\.(?<minor>\d+)\.(?<patch>\d+)$
REGISTRY_IMAGE_TAG = "2.8.3"
REGISTRY_DEFAULT_PORT = 5000
# renovate: datasource=docker depName=alpine/git
GIT_IMAGE_TAG = "v2.54.1"
GIT_REMOTE = ".git/fixture-origin.git"


async def reject_invalid_release_inputs() -> None:
    """Reject malformed release inputs before Git access or image construction."""
    source = _app_source()
    await _assert_failure(
        _plain_publish(source, package="./internal/greeting"),
        "expected a main package in the root Go module",
    )
    await _assert_failure(
        _plain_publish(_app_source(with_version=False)),
        "unable to read version file",
    )
    await _assert_failure(
        _plain_publish(source, version_file="../version.go"),
        "invalid version_file",
    )
    await _assert_failure(
        _plain_publish(_app_source('package version\n\nconst Other = "0.1.4"\n')),
        "exactly one standalone top-level declaration",
    )
    await _assert_failure(
        _plain_publish(_app_source('package version\n\nconst Current = "0.1.4"\nconst Current = "0.1.5"\n')),
        "exactly one standalone top-level declaration",
    )
    await _assert_failure(
        _plain_publish(_app_source('package version\n\nconst Current = "v0.1.4"\n')),
        "expected unprefixed SemVer",
    )
    await _assert_failure(
        _plain_publish(_app_source('package version\n\nconst Current = "0.1.4+build.1"\n')),
        "cannot be represented as an OCI tag",
    )
    for repository in (
        "https://ghcr.io/riftonix/kelm",
        "ghcr.io/riftonix/kelm:latest",
        "ghcr.io/riftonix/kelm@sha256:deadbeef",
        "riftonix/kelm",
    ):
        await _assert_failure(
            _plain_publish(source, image_repository=repository),
            "invalid image_repository",
        )
    await _assert_failure(
        _plain_publish(source, git_tag_prefix="bad..prefix"),
        "invalid Git release tag",
    )
    await _assert_failure(
        _plain_publish(source, registry_login="fixture"),
        "registry_login and registry_password must be supplied together",
    )
    await _assert_failure(
        _plain_publish(
            source,
            registry_password=dag.set_secret("go-ci-missing-registry-login", REGISTRY_PASSWORD),
        ),
        "registry_login and registry_password must be supplied together",
    )


async def skip_existing_remote_tags() -> None:
    """Detect default and prefixed remote release tags without building an image."""
    for prefix, tag, uid in ((None, RELEASE_TAG, "65532"), ("kelm", f"kelm/{RELEASE_TAG}", "12345")):
        scenario = dag.go_ci(
            source=_git_fixture(remote_tag=tag),
            buildpacks_image_registry="registry.invalid",
            git_container_user_id=uid,
        )
        result = await scenario.publish_image(
            package=APP_PACKAGE,
            version_file=VERSION_FILE,
            image_repository="registry.invalid/test/app",
            git_tag_prefix=prefix,
        )
        TestCase().assertEqual(f"skipped: release tag already exists\nrelease tag: {tag}", result)


async def reject_git_lookup_failure() -> None:
    """Stop on a remote lookup error before building or publishing."""
    scenario = dag.go_ci(source=_git_fixture(broken_remote=True), buildpacks_image_registry="registry.invalid")
    await _assert_failure(
        scenario.publish_image(
            package=APP_PACKAGE,
            version_file=VERSION_FILE,
            image_repository="registry.invalid/test/app",
        ),
        "Could not read from remote repository",
    )


async def publish_with_local_only_tag() -> None:
    """Publish and verify the OCI digest when the release tag exists only locally."""
    source = _git_fixture(local_tag=RELEASE_TAG)
    registry, repository = await _registry(port=5001)
    try:
        result = await _authenticated_publish(source, repository, registry)
        publication, tag = result.splitlines()
        TestCase().assertEqual(f"release tag: {RELEASE_TAG}", tag)
        published = _published_ref(publication, prefix="published: ", repository=repository)
        await _assert_published_image(published, repository, registry)
    finally:
        await _clear_registry_auth(repository)
        await registry.stop()


async def stop_on_build_and_registry_failures() -> None:
    """Return build and OCI diagnostics before a rejecting Git hook can run."""
    broken_source = _app_source().with_new_file("cmd/app/main.go", "package main\n")
    failure = await _failure_output(_plain_publish(_git_fixture(source=broken_source, reject_push=True)))
    test = TestCase()
    test.assertIn("CNB creator failed", failure)
    test.assertIn("main is undeclared", failure)
    test.assertNotIn("fixture rejected release tag push", failure)

    source = _git_fixture(reject_push=True)
    registry, repository = await _registry(port=5002)
    try:
        failure = await _failure_output(_plain_publish(source, image_repository=repository, registry_service=registry))
        test.assertRegex(failure, r"(?i)(401|unauthorized|authentication required|no basic auth credentials)")
        test.assertNotIn("fixture rejected release tag push", failure)
    finally:
        await registry.stop()


async def report_git_push_failure() -> None:
    """Report the published reference and Git diagnostic after a rejected push."""
    source = _git_fixture(reject_push=True)
    registry, repository = await _registry(port=5003)
    try:
        failure = await _failure_output(_authenticated_publish(source, repository, registry))
        TestCase().assertIn("fixture rejected release tag push", failure)
        published = _published_ref(failure, prefix="image published as ", repository=repository)
        await _assert_published_image(published, repository, registry)
    finally:
        await _clear_registry_auth(repository)
        await registry.stop()


def _app_source(contents: str | None = None, with_version: bool = True) -> Directory:
    source = dag.current_module().source().directory("fixtures/app")
    if not with_version:
        return source
    contents = contents or f'package version\n\nconst Current = "{VERSION}"\n'
    return source.with_new_file(VERSION_FILE, contents)


def _plain_publish(source: Directory, **overrides):
    arguments = {
        "package": APP_PACKAGE,
        "version_file": VERSION_FILE,
        "image_repository": "registry.invalid/test/app",
    }
    arguments.update(overrides)
    return dag.go_ci(source=source).publish_image(**arguments)


def _authenticated_publish(source: Directory, repository: str, registry: Service):
    return _plain_publish(
        source,
        image_repository=repository,
        registry_login="fixture",
        registry_password=dag.set_secret("go-ci-test-registry-password", REGISTRY_PASSWORD),
        registry_service=registry,
    )


def _published_ref(output: str, *, prefix: str, repository: str) -> str:
    address = re.escape(f"{repository}:{RELEASE_TAG}")
    pattern = rf"{re.escape(prefix)}({address}@sha256:[0-9a-f]{{64}})\b"
    match = re.search(pattern, output)
    if match is None:
        raise AssertionError(f"Missing published reference for {repository} in {output!r}")
    return match.group(1)


async def _assert_published_image(published: str, repository: str, registry: Service) -> None:
    test = TestCase()
    password = dag.set_secret("go-ci-test-registry-pull-password", REGISTRY_PASSWORD)
    pulled = (
        dag.container()
        .with_registry_auth(repository.split("/", 1)[0], "fixture", password)
        .from_(f"{repository}:{RELEASE_TAG}", registry_service=registry)
    )
    test.assertEqual(published.rsplit("@", 1)[1], (await pulled.image_ref()).rsplit("@", 1)[1])
    test.assertEqual("Hello from the embedded file.\n", await pulled.with_exec([], use_entrypoint=True).stdout())


def _git_fixture(
    *,
    source: Directory | None = None,
    remote_tag: str | None = None,
    local_tag: str | None = None,
    broken_remote: bool = False,
    reject_push: bool = False,
) -> Directory:
    commands = [
        "git init --initial-branch=master .",
        "git config user.name fixture",
        "git config user.email fixture@example.com",
        "git add .",
        "git commit -m initial",
    ]
    if remote_tag is not None:
        commands.append(f"git tag {shlex.quote(remote_tag)}")
    commands.append(f"git clone --bare --no-hardlinks . {GIT_REMOTE}")
    if broken_remote:
        commands.append("git remote add origin .git/missing.git")
    else:
        commands.append(f"git remote add origin {GIT_REMOTE}")
    if remote_tag is not None:
        commands.append(f"git tag -d {shlex.quote(remote_tag)}")
    if local_tag is not None:
        commands.append(f"git tag {shlex.quote(local_tag)}")

    fixture = (
        dag.container()
        .from_(f"docker.io/alpine/git:{GIT_IMAGE_TAG}")
        .with_directory("/src", source if source is not None else _app_source())
        .with_workdir("/src")
        .with_exec(["sh", "-ec", "\n".join(commands)])
    )
    if reject_push:
        fixture = fixture.with_new_file(
            f"/src/{GIT_REMOTE}/hooks/pre-receive",
            '#!/bin/sh\necho "fixture rejected release tag push" >&2\nexit 1\n',
            permissions=0o755,
        )
    return fixture.directory("/src")


async def _registry(port: int) -> tuple[Service, str]:
    # Dagger keeps registry credentials by address within the session.
    fixture_id = uuid4().hex
    service = await (
        dag.container()
        .from_(f"docker.io/library/registry:{REGISTRY_IMAGE_TAG}")
        .without_exposed_port(REGISTRY_DEFAULT_PORT)
        .with_env_variable("DAGGER_GO_CI_REGISTRY_FIXTURE", fixture_id)
        .with_env_variable("REGISTRY_HTTP_ADDR", f"0.0.0.0:{port}")
        .with_new_file("/auth/htpasswd", REGISTRY_HTPASSWD)
        .with_env_variable("REGISTRY_AUTH", "htpasswd")
        .with_env_variable("REGISTRY_AUTH_HTPASSWD_REALM", "Go CI test registry")
        .with_env_variable("REGISTRY_AUTH_HTPASSWD_PATH", "/auth/htpasswd")
        .with_exposed_port(port)
        .as_service(use_entrypoint=True)
        .start()
    )
    return service, f"localhost:{port}/go-ci-test-{fixture_id}/app"


async def _clear_registry_auth(repository: str) -> None:
    await dag.container().without_registry_auth(repository.split("/", 1)[0]).id()


async def _assert_failure(call: Awaitable[str], *expected: str) -> None:
    message = await _failure_output(call)
    for fragment in expected:
        TestCase().assertIn(fragment, message)


async def _failure_output(call: Awaitable[str]) -> str:
    test = TestCase()
    with test.assertRaises(QueryError) as failure:
        await call
    error = failure.exception
    if isinstance(error, ExecError):
        return f"{error}\n{error.stdout}\n{error.stderr}"
    return str(error)
