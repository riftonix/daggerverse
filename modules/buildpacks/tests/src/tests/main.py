"""Public contract checks for the Buildpacks module."""

from unittest import TestCase
from uuid import uuid4

from dagger import Directory, QueryError, dag, function, object_type

# renovate: datasource=docker depName=library/registry versioning=regex:^(?<compatibility>2)\.(?<minor>\d+)\.(?<patch>\d+)$
REGISTRY_IMAGE_TAG = "2.8.3"
REGISTRY_ADDRESS = "localhost:5000"
REGISTRY_PASSWORD = "buildpacks-fixture"
REGISTRY_HTPASSWD = "fixture:$2b$05$abcdefghijklmnopqrstuuF1npI0Fxbel3KzzX81bidoVIdGA0EG.\n"


@object_type
class Tests:
    """Buildpacks module contract tests."""

    @function
    async def all(self) -> None:
        """Exercise detection and image workflows."""
        await self.detect()
        await self.build_and_publish()

    @function
    async def detect(self) -> None:
        """Detect a Go module and report why unsupported source fails."""
        output = await dag.buildpacks(source=_app_fixture()).detect()
        TestCase().assertIn("paketo-buildpacks/go-build", output)

        with TestCase().assertRaisesRegex(QueryError, "No buildpack groups passed detection"):
            await dag.buildpacks(source=dag.directory()).detect()

    @function
    async def build_and_publish(self) -> None:
        """Run the default process and publish the same image to a test registry."""
        test = TestCase()
        with test.assertRaisesRegex(QueryError, "No buildpack groups passed detection"):
            await dag.buildpacks(source=dag.directory()).build().sync()

        source = _app_fixture().with_new_file("main.go", 'package main\nfunc main() { panic("wrong package") }\n')
        buildpacks_config = dag.directory().with_new_file("BP_GO_TARGETS", "./cmd/app")
        image = await dag.buildpacks(source=source, buildpacks_config=buildpacks_config).build().sync()
        test.assertEqual("Hello from Buildpacks.\n", await image.with_exec([], use_entrypoint=True).stdout())

        tag = uuid4().hex
        registry = await (
            dag.container()
            .from_(f"docker.io/library/registry:{REGISTRY_IMAGE_TAG}")
            .with_env_variable("DAGGER_BUILDPACKS_TEST_ID", tag)
            .with_new_file("/auth/htpasswd", REGISTRY_HTPASSWD)
            .with_env_variable("REGISTRY_AUTH", "htpasswd")
            .with_env_variable("REGISTRY_AUTH_HTPASSWD_REALM", "Buildpacks test registry")
            .with_env_variable("REGISTRY_AUTH_HTPASSWD_PATH", "/auth/htpasswd")
            .with_exposed_port(5000)
            .as_service(use_entrypoint=True)
            .start()
        )
        address = f"{REGISTRY_ADDRESS}/buildpacks-test/app:{tag}"
        try:
            with test.assertRaisesRegex(
                QueryError,
                r"(?i)(401|unauthorized|authentication required|no basic auth credentials)",
            ):
                await image.without_registry_auth(REGISTRY_ADDRESS).publish(address, registry_service=registry)

            password = dag.set_secret("buildpacks-test-registry-password", REGISTRY_PASSWORD)
            authenticated = image.with_registry_auth(REGISTRY_ADDRESS, "fixture", password)
            published = await authenticated.publish(address, registry_service=registry)
            pulled = dag.container().from_(address, registry_service=registry)
            test.assertRegex(published, r"@sha256:[0-9a-f]{64}$")
            test.assertEqual(published.rsplit("@", 1)[1], (await pulled.image_ref()).rsplit("@", 1)[1])
            test.assertEqual("Hello from Buildpacks.\n", await pulled.with_exec([], use_entrypoint=True).stdout())
        finally:
            await dag.container().without_registry_auth(REGISTRY_ADDRESS).id()
            await registry.stop()


def _app_fixture() -> Directory:
    return dag.current_module().source().directory("fixtures/app")
