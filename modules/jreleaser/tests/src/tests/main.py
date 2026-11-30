"""Exercise the JReleaser command and error propagation."""

import json
from unittest import TestCase

from dagger import Container, Directory, ExecError, QueryError, dag, function, object_type

GIT_IMAGE_REGISTRY = "docker.io"
GIT_IMAGE_REPOSITORY = "alpine/git"
# renovate: datasource=docker depName=alpine/git
GIT_IMAGE_TAG = "v2.54.1"
HTTP_IMAGE_REGISTRY = "docker.io"
HTTP_IMAGE_REPOSITORY = "library/nginx"
# renovate: datasource=docker depName=library/nginx
HTTP_IMAGE_TAG = "1.31.10-alpine"


@object_type
class Tests:
    """JReleaser module contract tests."""

    @function
    async def all(self) -> None:
        """Confirm the CLI reads both files and stops at the local API failure."""
        source = _checkout()
        files = dag.directory().with_new_file("app-amd64", "amd64").with_new_file("app-arm64", "arm64")
        names = ["app-amd64", "app-arm64"]
        config_name = "jreleaser.json"
        config = dag.directory().with_new_file(
            config_name,
            json.dumps(
                {
                    "project": {"name": "app", "version": "0.1.4"},
                    "release": {
                        "github": {
                            "owner": "example",
                            "name": "app",
                            "apiEndpoint": "http://release-api:80",
                            "changelog": {"enabled": False},
                            "skipTag": True,
                        }
                    },
                    "files": {"artifacts": [{"path": f"/release-assets/{name}"} for name in names]},
                }
            ),
        )
        test = TestCase()
        token_value = "fixture-secret-jreleaser-token"
        token = dag.set_secret("jreleaser-test-token", token_value)
        # The CLI emits SHA-256 diagnostics for both inputs before contacting the API.
        image = f"{HTTP_IMAGE_REGISTRY}/{HTTP_IMAGE_REPOSITORY}:{HTTP_IMAGE_TAG}"
        server = dag.container().from_(image).with_exposed_port(80).as_service(use_entrypoint=True)
        with test.assertRaises(QueryError) as caught:
            await dag.jreleaser(source=source).make_release(
                config=config.file(config_name),
                files=[files.file(name) for name in names],
                git_token=token,
                git_remote="upstream",
                api_service=server,
            )
        error = caught.exception
        output = str(error)
        if isinstance(error, ExecError):
            output = f"{output}\n{error.stdout}\n{error.stderr}"
        for name in names:
            test.assertIn(name, output)
        test.assertRegex(output, r"(?i)(404|not found)")
        test.assertNotIn(token_value, output)


def _checkout() -> Directory:
    return (
        _git_runtime()
        .with_new_file("/repo/README.md", "fixture\n")
        .with_workdir("/repo")
        .with_exec(["git", "init", "--initial-branch=main"])
        .with_exec(["git", "add", "."])
        .with_exec(
            ["git", "-c", "user.email=fixture@example.com", "-c", "user.name=fixture", "commit", "-m", "fixture"]
        )
        .with_exec(["git", "remote", "add", "upstream", "https://github.com/example/app.git"])
        .directory("/repo")
    )


def _git_runtime() -> Container:
    return dag.container().from_(f"{GIT_IMAGE_REGISTRY}/{GIT_IMAGE_REPOSITORY}:{GIT_IMAGE_TAG}")
