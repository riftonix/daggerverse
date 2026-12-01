"""Contract checks for versioned Go image publication."""

import re
import shlex
from collections.abc import Awaitable
from unittest import TestCase
from uuid import uuid4

from dagger import Container, Directory, ExecError, QueryError, Service, dag

APP_PACKAGE = "./cmd/app"
VERSION_FILE = "internal/version/version.go"
VERSION = "0.1.4"
IMAGE_TAG = VERSION
RELEASE_TAG = f"v{VERSION}"
REGISTRY_PASSWORD = "buildpacks-fixture"
REGISTRY_HTPASSWD = "fixture:$2b$05$abcdefghijklmnopqrstuuF1npI0Fxbel3KzzX81bidoVIdGA0EG.\n"
# renovate: datasource=docker depName=library/registry versioning=regex:^(?<compatibility>2)\.(?<minor>\d+)\.(?<patch>\d+)$
REGISTRY_IMAGE_TAG = "2.8.3"
REGISTRY_DEFAULT_PORT = 5000
PROXY_PORT = 5080
# renovate: datasource=docker depName=alpine/git
GIT_IMAGE_TAG = "v2.54.1"
PROXY_IMAGE_REGISTRY = "docker.io"
PROXY_IMAGE_REPOSITORY = "library/nginx"
# renovate: datasource=docker depName=library/nginx
PROXY_IMAGE_TAG = "1.31.10-alpine"
GIT_REMOTE = ".git/fixture-origin.git"
GITHUB_REMOTE = "release"
GITHUB_URL = "ssh://git@github.com:22/fixture/app.git"


async def reject_invalid_release_inputs() -> None:
    """Reject malformed release inputs before Git access or image construction."""
    source = _app_source()
    token = dag.set_secret("go-ci-github-fixture", "fixture-token")
    await _assert_failure(_plain_publish(source, image_repository=None), "at least one publication destination")
    await _assert_failure(
        _plain_publish(source, image_repository=None, make_latest=True), "make_latest requires image_repository"
    )
    await _assert_failure(_plain_publish(source, git_system="gitlab"), "unsupported git_system")
    await _assert_failure(_plain_publish(source, git_system="github"), "git_token is required with git_system=github")
    for image_repository in (None, "registry.invalid/test/app"):
        await _assert_failure(
            _plain_publish(_git_fixture(), image_repository=image_repository, git_system="github", git_token=token),
            "must point to a github.com repository",
        )
    await _assert_failure(
        _plain_publish(
            _git_fixture(github_remote=True, github_push_url="https://github.com/fixture/another-app.git"),
            git_system="github",
            git_token=token,
            git_remote=GITHUB_REMOTE,
        ),
        "fetch and push URLs must point to the same GitHub repository",
    )
    dirty = _git_fixture().with_new_file("cmd/app/message.txt", "Uncommitted changes\n")
    await _assert_failure(_plain_publish(dirty), "requires a clean Git checkout")
    await _assert_failure(
        _plain_publish(_git_fixture(), package="./internal/greeting"),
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
        "version '0.1.4+build.1' cannot be represented as an OCI tag",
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


async def reuse_existing_images() -> None:
    """Skip complete releases and tag a matching image that was published earlier."""
    registry, repository = await _registry(port=5004)
    try:
        tag = f"kelm/{RELEASE_TAG}"
        source = _git_fixture(remote_tag=tag)
        published = await _seed_image(source, repository, registry)
        previous = await _seed_image(source, repository, registry, tag="latest", package="./older")
        result = await _authenticated_publish(
            source,
            repository,
            registry,
            reuse_only=True,
            git_tag_prefix="kelm",
            git_container_user_id="12345",
            make_latest=True,
        )
        TestCase().assertEqual(
            f"skipped: image and release tag already exist\nimage: {published}\nrelease tag: {tag}", result
        )
        await _assert_tag_digest(previous, repository, "latest", registry)

        source = _git_fixture()
        destination = f"{repository}-untagged"
        published = await _seed_image(source, destination, registry)
        result = await _authenticated_publish(source, destination, registry, reuse_only=True)
        TestCase().assertEqual(f"published: {published}\nrelease tag: {RELEASE_TAG}", result)

        # The lookup keys must change within the same session when a versioned OCI tag moves.
        await _seed_image(source, destination, registry, package="./cmd/another-app")
        await _assert_failure(
            _authenticated_publish(source, destination, registry, reuse_only=True),
            "conflicts with this release",
            "./cmd/another-app",
        )
    finally:
        await _clear_registry_auth(repository)
        await registry.stop()


async def reject_conflicting_git_tag() -> None:
    """A remote tag on a different commit stops publication before OCI lookup."""
    await _assert_failure(
        _plain_publish(_git_fixture(remote_tag=RELEASE_TAG, advance_head=True)),
        f"release tag refs/tags/{RELEASE_TAG} points to",
        "expected commit",
    )


async def reject_git_lookup_failure() -> None:
    """Stop on a remote lookup error before building or publishing."""
    scenario = dag.go_ci(source=_git_fixture(broken_remote=True), buildpacks_image_registry="registry.invalid")
    await _assert_failure(
        scenario.publish(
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
        previous = await _seed_image(source, repository, registry, tag="latest")
        result = await _authenticated_publish(source, repository, registry)
        publication, tag = result.splitlines()
        TestCase().assertEqual(f"release tag: {RELEASE_TAG}", tag)
        published = _published_ref(publication, prefix="published: ", repository=repository)
        image = await _assert_published_image(published, repository, registry)
        test = TestCase()
        test.assertEqual(await _head_sha(source), await image.label("org.opencontainers.image.revision"))
        test.assertEqual(APP_PACKAGE, await image.label("io.riftonix.daggerverse.go-ci.package"))
        await _assert_tag_digest(previous, repository, "latest", registry)
    finally:
        await _clear_registry_auth(repository)
        await registry.stop()


async def stop_on_build_and_registry_failures() -> None:
    """Return build and OCI diagnostics before a rejecting Git hook can run."""
    broken_source = _app_source().with_new_file("cmd/app/main.go", "package main\n")
    registry, repository = await _registry(port=5002)
    try:
        failure = await _failure_output(
            _authenticated_publish(_git_fixture(source=broken_source, reject_push=True), repository, registry)
        )
        test = TestCase()
        test.assertIn("CNB creator failed", failure)
        test.assertIn("main is undeclared", failure)
        test.assertNotIn("fixture rejected release tag push", failure)
    finally:
        await _clear_registry_auth(repository)
        await registry.stop()

    source = _git_fixture(reject_push=True)
    registry, repository = await _registry(port=5005)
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
        previous = await _seed_image(source, repository, registry, tag="0.1.3")
        await _seed_image(source, repository, registry, tag="latest")
        failure = await _failure_output(_authenticated_publish(source, repository, registry, make_latest=True))
        TestCase().assertIn("fixture rejected release tag push", failure)
        published = _published_ref(failure, prefix="image published as ", repository=repository)
        await _assert_published_image(published, repository, registry)
        await _assert_tag_digest(published, repository, "latest", registry)
        await _assert_tag_digest(previous, repository, "0.1.3", registry)
    finally:
        await _clear_registry_auth(repository)
        await registry.stop()


async def report_latest_push_failure() -> None:
    """A registry denial for the second tag leaves the first push available."""
    source = _git_fixture(reject_push=True)
    registry, repository = await _registry(port=5006)
    repository = f"localhost:{PROXY_PORT}/{repository.split('/', 1)[1]}"
    proxy = await (
        dag.container()
        .from_(f"{PROXY_IMAGE_REGISTRY}/{PROXY_IMAGE_REPOSITORY}:{PROXY_IMAGE_TAG}")
        .without_exposed_port(80)
        .with_service_binding("registry", registry)
        .with_new_file(
            "/etc/nginx/conf.d/default.conf",
            f"""server {{
    listen {PROXY_PORT};
    client_max_body_size 0;
    location ~ /manifests/latest$ {{
        if ($request_method = PUT) {{ return 403; }}
        proxy_pass http://registry:5006;
    }}
    location / {{ proxy_pass http://registry:5006; }}
}}
""",
        )
        .with_exposed_port(PROXY_PORT)
        .as_service(use_entrypoint=True)
        .start()
    )
    try:
        failure = await _failure_output(_authenticated_publish(source, repository, proxy, make_latest=True))
        published = _published_ref(failure, prefix="image published as ", repository=repository)
        TestCase().assertIn(f"publication to {repository}:latest failed", failure)
        TestCase().assertNotIn("fixture rejected release tag push", failure)
        await _assert_published_image(published, repository, proxy)
    finally:
        await _clear_registry_auth(repository)
        await proxy.stop()
        await registry.stop()


async def reject_failed_binary_build() -> None:
    """An ARM64-only compilation error stops the release before the Git push."""
    broken = _app_source().with_new_file("cmd/app/broken_arm64.go", "package main\nvar _ = arm64BuildFailure\n")
    source = _git_fixture(source=broken, github_remote=True, reject_push=True)
    failure = await _failure_output(
        _plain_publish(
            source,
            image_repository=None,
            git_system="github",
            git_token=dag.set_secret("go-ci-github-release-token", "fixture-github-token"),
            git_remote=GITHUB_REMOTE,
        )
    )
    test = TestCase()
    test.assertIn("binary build for linux/arm64 failed", failure)
    test.assertIn("arm64BuildFailure", failure)
    test.assertNotIn("fixture rejected release tag push", failure)


def _app_source(contents: str | None = None, with_version: bool = True) -> Directory:
    source = dag.current_module().source().directory("fixtures/app")
    if not with_version:
        return source
    contents = contents or f'package version\n\nconst Current = "{VERSION}"\n'
    return source.with_new_file(VERSION_FILE, contents)


def _plain_publish(source: Directory, *, reuse_only: bool = False, git_container_user_id: str = "65532", **overrides):
    arguments = {
        "package": APP_PACKAGE,
        "version_file": VERSION_FILE,
        "image_repository": "registry.invalid/test/app",
    }
    arguments.update(overrides)
    runtime = {"buildpacks_image_registry": "registry.invalid"} if reuse_only else {}
    return dag.go_ci(source=source, git_container_user_id=git_container_user_id, **runtime).publish(**arguments)


def _authenticated_publish(source: Directory, repository: str, registry: Service, **options):
    return _plain_publish(
        source,
        image_repository=repository,
        registry_login="fixture",
        registry_password=dag.set_secret("go-ci-test-registry-password", REGISTRY_PASSWORD),
        registry_service=registry,
        **options,
    )


async def _seed_image(
    source: Directory, repository: str, registry: Service, *, package: str = APP_PACKAGE, tag: str = IMAGE_TAG
) -> str:
    return await (
        _git_container()
        .with_label("org.opencontainers.image.revision", await _head_sha(source))
        .with_label("io.riftonix.daggerverse.go-ci.package", package)
        .with_registry_auth(
            repository.split("/", 1)[0], "fixture", dag.set_secret("go-ci-test-registry-seed", REGISTRY_PASSWORD)
        )
        .publish(f"{repository}:{tag}", registry_service=registry)
    )


def _published_ref(output: str, *, prefix: str, repository: str) -> str:
    address = re.escape(f"{repository}:{IMAGE_TAG}")
    pattern = rf"{re.escape(prefix)}({address}@sha256:[0-9a-f]{{64}})\b"
    match = re.search(pattern, output)
    if match is None:
        raise AssertionError(f"Missing published reference for {repository} in {output!r}")
    return match.group(1)


async def _assert_published_image(published: str, repository: str, registry: Service) -> Container:
    pulled = await _assert_tag_digest(published, repository, IMAGE_TAG, registry)
    TestCase().assertEqual("Hello from the embedded file.\n", await pulled.with_exec([], use_entrypoint=True).stdout())
    return pulled


async def _assert_tag_digest(published: str, repository: str, tag: str, registry: Service) -> Container:
    password = dag.set_secret("go-ci-test-registry-pull-password", REGISTRY_PASSWORD)
    pulled = (
        dag.container()
        .with_registry_auth(repository.split("/", 1)[0], "fixture", password)
        .with_env_variable("DAGGER_TEST_LOOKUP", uuid4().hex)
        .from_(f"{repository}:{tag}", registry_service=registry)
    )
    TestCase().assertEqual(published.rsplit("@", 1)[1], (await pulled.image_ref()).rsplit("@", 1)[1])
    return pulled


def _git_fixture(
    *,
    source: Directory | None = None,
    remote_tag: str | None = None,
    local_tag: str | None = None,
    advance_head: bool = False,
    broken_remote: bool = False,
    reject_push: bool = False,
    github_remote: bool = False,
    github_push_url: str | None = None,
) -> Directory:
    commands = [
        "git init --initial-branch=master .",
        "git config user.name fixture",
        "git config user.email fixture@example.com",
        "git add .",
        "git commit -m initial",
    ]
    if remote_tag is not None:
        commands.append(f"git tag -am release {shlex.quote(remote_tag)}")
    commands.append(f"git clone --bare --no-hardlinks . {GIT_REMOTE}")
    origin_url = ".git/missing.git" if broken_remote else GIT_REMOTE
    commands.append(f"git remote add origin {origin_url}")
    if github_remote:
        commands.extend(
            [
                f"git remote add {GITHUB_REMOTE} {GITHUB_URL}",
                # The explicit SSH port keeps the fixture URL out of the token auth helper's HTTPS rewrites.
                "git config core.sshCommand 'sh .git/fixture-ssh'",
                "git config ssh.variant ssh",
            ]
        )
        if github_push_url is not None:
            commands.append(f"git remote set-url --add --push {GITHUB_REMOTE} {GITHUB_URL}")
            commands.append(f"git remote set-url --add --push {GITHUB_REMOTE} {shlex.quote(github_push_url)}")
    if remote_tag is not None:
        commands.append(f"git tag -d {shlex.quote(remote_tag)}")
    if local_tag is not None:
        commands.append(f"git tag {shlex.quote(local_tag)}")
    if advance_head:
        commands.append("git commit --allow-empty -m next")

    fixture = (
        _git_container()
        .with_directory("/src", source if source is not None else _app_source())
        .with_exec(["sh", "-ec", "\n".join(commands)])
    )
    if github_remote:
        fixture = fixture.with_new_file(
            "/src/.git/fixture-ssh",
            f"""#!/bin/sh
for argument do
    case "$argument" in
        'git-upload-pack '*) exec git upload-pack {GIT_REMOTE} ;;
        'git-receive-pack '*) exec git receive-pack {GIT_REMOTE} ;;
    esac
done
exit 1
""",
        )
    if reject_push:
        fixture = fixture.with_new_file(
            f"/src/{GIT_REMOTE}/hooks/pre-receive",
            '#!/bin/sh\necho "fixture rejected release tag push" >&2\nexit 1\n',
            permissions=0o755,
        )
    return fixture.directory("/src")


def _git_container() -> Container:
    return dag.container().from_(f"docker.io/alpine/git:{GIT_IMAGE_TAG}").with_workdir("/src")


async def _head_sha(source: Directory) -> str:
    return (
        await _git_container().with_directory("/src", source).with_exec(["git", "rev-parse", "HEAD"]).stdout()
    ).strip()


async def _registry(port: int) -> tuple[Service, str]:
    # Dagger keeps registry credentials by address within the session.
    fixture_id = uuid4().hex
    service = await (
        dag.container()
        .from_(f"docker.io/library/registry:{REGISTRY_IMAGE_TAG}")
        .without_exposed_port(REGISTRY_DEFAULT_PORT)
        .with_env_variable("DAGGER_GO_CI_REGISTRY_FIXTURE", fixture_id)
        .with_env_variable("REGISTRY_HTTP_ADDR", f"0.0.0.0:{port}")
        .with_env_variable("REGISTRY_HTTP_RELATIVEURLS", "true")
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
