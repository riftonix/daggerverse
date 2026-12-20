import json
import re
from typing import Annotated, Self
from urllib.parse import urlsplit
from uuid import uuid4

import dagger
from dagger import DefaultPath, Doc, dag, function, object_type

from .chart_sync_manifest import HELPER_DIRECTORY, HELPER_PATH, render_manifest
from .repackage import merge_chart_yaml, merge_values_yaml, parse_base_chart_oci_url

DEFAULT_HELM_IMAGE_REGISTRY = "docker.io"
DEFAULT_HELM_IMAGE_REPOSITORY = "alpine/helm"
# renovate: datasource=docker depName=alpine/helm
DEFAULT_HELM_IMAGE_TAG = "4.3.3"
DEFAULT_HELM_CONTAINER_USER_ID = "65532"

DEFAULT_GIT_IMAGE_REGISTRY = "docker.io"
DEFAULT_GIT_IMAGE_REPOSITORY = "alpine/git"
# renovate: datasource=docker depName=alpine/git
DEFAULT_GIT_IMAGE_TAG = "v2.56.1"
DEFAULT_GIT_CONTAINER_USER_ID = "65532"

DEFAULT_HELM_UNITTEST_IMAGE_REGISTRY = "docker.io"
DEFAULT_HELM_UNITTEST_IMAGE_REPOSITORY = "helmunittest/helm-unittest"
# renovate: datasource=docker depName=helmunittest/helm-unittest
DEFAULT_HELM_UNITTEST_IMAGE_TAG = "4.2.0-1.1.0"
DEFAULT_HELM_UNITTEST_CONTAINER_USER_ID = "65532"

DEFAULT_UPDATECLI_IMAGE_REGISTRY = "ghcr.io"
DEFAULT_UPDATECLI_IMAGE_REPOSITORY = "riftonix/container-images/updatecli-python-nodejs"
# renovate: datasource=docker depName=ghcr.io/riftonix/container-images/updatecli-python-nodejs versioning=regex:^py(?<compatibility>\d+\.\d+-node\d+)-updatecli(?<major>\d+)\.(?<minor>\d+)\.(?<patch>\d+)-pyyaml\d+\.\d+\.\d+-helm(?<build>\d+)\.(?<revision>\d+)\.\d+$
DEFAULT_UPDATECLI_IMAGE_TAG = "py3.14-node26-updatecli0.127.0-pyyaml6.0.5-helm4.3.3"
DEFAULT_UPDATECLI_CONTAINER_USER_ID = "65532"

DEFAULT_CHART_SYNC_CONFIG_PATH = "updatecli/values.yaml"
CHART_SYNC_CONFIG_PATH = re.compile(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*")
GITHUB_REPOSITORY = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")
UPDATECLI_GITHUB_TOKEN = "UPDATECLI_GITHUB_TOKEN"
TAG_REFSPEC = "+refs/tags/*:refs/tags/*"
_GIT_REF_FORBIDDEN = re.compile(r"[\x00-\x20\x7f~^:?*\[\\]")
_PROXY_VARIABLES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "FTP_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "ftp_proxy",
    "all_proxy",
)


@object_type
class HelmCi:
    source: dagger.Directory
    helm_image_registry: str
    helm_image_repository: str
    helm_image_tag: str
    helm_container_user_id: str

    git_image_registry: str
    git_image_repository: str
    git_image_tag: str
    git_container_user_id: str

    helm_unittest_image_registry: str
    helm_unittest_image_repository: str
    helm_unittest_image_tag: str
    helm_unittest_container_user_id: str

    updatecli_image_registry: str
    updatecli_image_repository: str
    updatecli_image_tag: str
    updatecli_container_user_id: str
    updatecli_container_: dagger.Container | None

    @classmethod
    async def create(
        cls,
        source: Annotated[dagger.Directory, DefaultPath("."), Doc("Repository root directory")],
        helm_image_registry: Annotated[str | None, Doc("Helm image registry")] = DEFAULT_HELM_IMAGE_REGISTRY,
        helm_image_repository: Annotated[str | None, Doc("Helm image repository")] = DEFAULT_HELM_IMAGE_REPOSITORY,
        helm_image_tag: Annotated[str | None, Doc("Helm image tag")] = DEFAULT_HELM_IMAGE_TAG,
        helm_container_user_id: Annotated[str | None, Doc("Helm container user")] = DEFAULT_HELM_CONTAINER_USER_ID,
        git_image_registry: Annotated[
            str | None, Doc("Git image registry for release tagging")
        ] = DEFAULT_GIT_IMAGE_REGISTRY,
        git_image_repository: Annotated[
            str | None, Doc("Git image repository for release tagging")
        ] = DEFAULT_GIT_IMAGE_REPOSITORY,
        git_image_tag: Annotated[str | None, Doc("Git image tag for release tagging")] = DEFAULT_GIT_IMAGE_TAG,
        git_container_user_id: Annotated[
            str | None, Doc("Git container user for release tagging")
        ] = DEFAULT_GIT_CONTAINER_USER_ID,
        helm_unittest_image_registry: Annotated[
            str | None, Doc("Helm unittest image registry")
        ] = DEFAULT_HELM_UNITTEST_IMAGE_REGISTRY,
        helm_unittest_image_repository: Annotated[
            str | None, Doc("Helm unittest image repository")
        ] = DEFAULT_HELM_UNITTEST_IMAGE_REPOSITORY,
        helm_unittest_image_tag: Annotated[
            str | None, Doc("Helm unittest image tag")
        ] = DEFAULT_HELM_UNITTEST_IMAGE_TAG,
        helm_unittest_container_user_id: Annotated[
            str | None, Doc("Helm unittest container user")
        ] = DEFAULT_HELM_UNITTEST_CONTAINER_USER_ID,
        updatecli_image_registry: Annotated[
            str | None, Doc("Updatecli image registry for chart sync")
        ] = DEFAULT_UPDATECLI_IMAGE_REGISTRY,
        updatecli_image_repository: Annotated[
            str | None, Doc("Updatecli image repository for chart sync; needs Python, PyYAML, Git, and Helm")
        ] = DEFAULT_UPDATECLI_IMAGE_REPOSITORY,
        updatecli_image_tag: Annotated[
            str | None, Doc("Updatecli image tag for chart sync")
        ] = DEFAULT_UPDATECLI_IMAGE_TAG,
        updatecli_container_user_id: Annotated[
            str | None, Doc("Updatecli container user for chart sync")
        ] = DEFAULT_UPDATECLI_CONTAINER_USER_ID,
    ):
        """Constructor exposing Helm, Git, Helm unittest, and Updatecli runtime image inputs with prefixed names."""
        return cls(
            source=source,
            helm_image_registry=helm_image_registry or DEFAULT_HELM_IMAGE_REGISTRY,
            helm_image_repository=helm_image_repository or DEFAULT_HELM_IMAGE_REPOSITORY,
            helm_image_tag=helm_image_tag or DEFAULT_HELM_IMAGE_TAG,
            helm_container_user_id=helm_container_user_id or DEFAULT_HELM_CONTAINER_USER_ID,
            git_image_registry=git_image_registry or DEFAULT_GIT_IMAGE_REGISTRY,
            git_image_repository=git_image_repository or DEFAULT_GIT_IMAGE_REPOSITORY,
            git_image_tag=git_image_tag or DEFAULT_GIT_IMAGE_TAG,
            git_container_user_id=git_container_user_id or DEFAULT_GIT_CONTAINER_USER_ID,
            helm_unittest_image_registry=helm_unittest_image_registry or DEFAULT_HELM_UNITTEST_IMAGE_REGISTRY,
            helm_unittest_image_repository=helm_unittest_image_repository or DEFAULT_HELM_UNITTEST_IMAGE_REPOSITORY,
            helm_unittest_image_tag=helm_unittest_image_tag or DEFAULT_HELM_UNITTEST_IMAGE_TAG,
            helm_unittest_container_user_id=helm_unittest_container_user_id or DEFAULT_HELM_UNITTEST_CONTAINER_USER_ID,
            updatecli_image_registry=updatecli_image_registry or DEFAULT_UPDATECLI_IMAGE_REGISTRY,
            updatecli_image_repository=updatecli_image_repository or DEFAULT_UPDATECLI_IMAGE_REPOSITORY,
            updatecli_image_tag=updatecli_image_tag or DEFAULT_UPDATECLI_IMAGE_TAG,
            updatecli_container_user_id=updatecli_container_user_id or DEFAULT_UPDATECLI_CONTAINER_USER_ID,
            updatecli_container_=None,
        )

    def _helm(self, source: dagger.Directory):
        """Return configured Helm module instance from the helm module dependency."""
        return dag.helm(
            source=source,
            image_registry=self.helm_image_registry,
            image_repository=self.helm_image_repository,
            image_tag=self.helm_image_tag,
            container_user_id=self.helm_container_user_id,
        )

    def _helm_unittest(self, source: dagger.Directory):
        """Return configured Helm unittest module instance from the module dependency."""
        return dag.helm_unittest(
            source=source,
            image_registry=self.helm_unittest_image_registry,
            image_repository=self.helm_unittest_image_repository,
            image_tag=self.helm_unittest_image_tag,
            container_user_id=self.helm_unittest_container_user_id,
        )

    async def _git_with_optional_auth(
        self,
        git_token: dagger.Secret | None,
        git_host: str,
        git_username: str,
        *,
        fresh_attempt: bool = False,
    ):
        """Return the repository Git module with optional HTTPS authentication."""
        # Use a fresh Git snapshot so Dagger also re-executes remote tag fetches.
        source = self.source
        if fresh_attempt:
            source = source.with_new_file(".git/dagger-release-attempt", uuid4().hex)
        git = dag.git(
            source=source,
            image_registry=self.git_image_registry,
            image_repository=self.git_image_repository,
            image_tag=self.git_image_tag,
            container_user_id=self.git_container_user_id,
        )
        if git_token:
            git = git.with_https_token_auth(
                host=git_host,
                username=git_username,
                token=git_token,
            )
        return git

    async def _repackage_chart(
        self,
        overlay: dagger.Directory,
        base_chart_oci_url: str,
        insecure: bool | None,
        registry_service: dagger.Service | None,
    ) -> dagger.Directory:
        """Pull the base OCI chart and merge the overlay Chart.yaml, values.yaml, and files onto it."""
        ref, version = parse_base_chart_oci_url(base_chart_oci_url)
        cmd = ["pull", f"oci://{ref}", "--version", version, "--untar", "--untardir", "/tmp/helm/base"]
        if insecure:
            cmd.append("--plain-http")
        container = self._helm(source=dag.directory()).container()
        if registry_service is not None:
            container = _with_registry_service(container, self.get_oci_registry_host(oci_url=ref), registry_service)
        pulled = container.with_exec(cmd, use_entrypoint=True).directory("/tmp/helm/base")
        base = pulled.directory((await pulled.entries())[0])
        chart_yaml = merge_chart_yaml(
            await base.file("Chart.yaml").contents(), await overlay.file("Chart.yaml").contents()
        )
        values_yaml = merge_values_yaml(
            await _optional_contents(base, "values.yaml"), await _optional_contents(overlay, "values.yaml")
        )
        return (
            base.with_directory(".", overlay)
            .with_new_file("Chart.yaml", chart_yaml)
            .with_new_file("values.yaml", values_yaml)
        )

    @function
    async def verify_chart(
        self,
        values: Annotated[dagger.File | None, Doc("Optional values.yaml file")] = None,
        release_name: Annotated[str, Doc("Helm release name for templating")] = "ci-release",
        chart_source: Annotated[
            dagger.Directory | None,
            Doc("Optional Helm chart directory; defaults to the scenario source"),
        ] = None,
        unittest_suite_files: Annotated[
            list[str] | None,
            Doc("Optional Helm unittest suite file glob patterns"),
        ] = None,
        base_chart_oci_url: Annotated[
            str,
            Doc("Optional base OCI chart reference with explicit tag (<ref>:<version>) for overlay repackaging"),
        ] = "",
        insecure: Annotated[bool | None, Doc("Allow plain HTTP OCI pull for base_chart_oci_url")] = False,
        registry_service: Annotated[
            dagger.Service | None,
            Doc("Optional OCI registry service for local base chart pulls"),
        ] = None,
    ) -> str:
        """Verify the Helm chart supplied as the scenario source."""
        chart_source = chart_source or self.source
        if not await chart_source.glob("Chart.yaml"):
            raise ValueError("source: not a Helm chart")

        # A repackaged chart already vendors the base chart dependencies under charts/.
        dependency_update = not base_chart_oci_url
        if base_chart_oci_url:
            chart_source = await self._repackage_chart(chart_source, base_chart_oci_url, insecure, registry_service)

        chart = self._helm(source=chart_source)
        if dependency_update:
            chart = chart.with_dependency_update()
        metadata = json.loads(await chart.get_chart_metadata_json())
        if not metadata.get("name") or not metadata.get("version"):
            return "skipped (missing name/version in Chart.yaml)"

        lint_stdout = await chart.lint(strict=True)
        steps = [f"lint:\n{lint_stdout}"]

        if metadata.get("chart_type") == "library":
            steps.append("template: skipped (library chart)")
        else:
            template_stdout = await chart.template(values=values, release_name=release_name)
            steps.append(f"template:\n{template_stdout}")

        unittest = self._helm_unittest(source=chart_source)
        if await unittest.has_suites(suite_files=unittest_suite_files):
            if dependency_update:
                unittest = unittest.with_dependency_update()
            unittest_stdout = await unittest.test(suite_files=unittest_suite_files)
            steps.append(f"unittest:\n{unittest_stdout}")
        else:
            steps.append("unittest: skipped (no suite files matched configured patterns)")
        return "\n\n".join(steps)

    @function
    async def get_chart_release_tag(
        self,
        git_tag_prefix: Annotated[str | None, Doc("Optional Git release tag prefix for the chart")] = None,
        chart_source: Annotated[
            dagger.Directory | None,
            Doc("Optional Helm chart directory; defaults to the scenario source"),
        ] = None,
        version: Annotated[str | None, Doc("Optional chart version override")] = None,
    ) -> str:
        """Return the Git release tag for a chart."""
        _normalize_git_tag_prefix(git_tag_prefix)
        chart_source = chart_source or self.source
        if not await chart_source.glob("Chart.yaml"):
            raise ValueError("chart_source: not a Helm chart (missing Chart.yaml)")

        chart_version = (await self._helm(source=chart_source).get_chart_version()).strip()
        resolved_version = (version or "").strip() or chart_version
        if not resolved_version:
            raise ValueError("chart_source: missing version in Chart.yaml")
        return _format_release_tag(version=resolved_version, git_tag_prefix=git_tag_prefix)

    @function
    def get_oci_registry_host(
        self,
        oci_url: Annotated[str, Doc("OCI destination URL without the chart name")],
    ) -> str:
        """Return the registry host from an OCI destination URL."""
        normalized_oci_url = oci_url.removeprefix("oci://").strip("/")
        if not normalized_oci_url:
            raise ValueError("oci_url: must not be empty")
        return normalized_oci_url.split("/", 1)[0]

    @function(cache="never")
    async def publish_chart(
        self,
        target_oci_url: Annotated[str, Doc("OCI destination URL without the chart name")],
        git_tag_prefix: Annotated[
            str | None, Doc("Optional Git release tag prefix for the chart; ignored when skip_git_tag is true")
        ] = None,
        git_token: Annotated[dagger.Secret | None, Doc("Optional HTTPS token used to push the release Git tag")] = None,
        chart_source: Annotated[
            dagger.Directory | None,
            Doc("Optional Helm chart directory; defaults to the scenario source"),
        ] = None,
        version: Annotated[str | None, Doc("Optional chart version override")] = None,
        app_version: Annotated[str | None, Doc("Optional appVersion override")] = None,
        with_dependency_update: Annotated[
            bool,
            Doc("Run Helm dependency update before publishing"),
        ] = True,
        registry_login: Annotated[str | None, Doc("Registry login used to publish the chart")] = None,
        registry_password: Annotated[dagger.Secret | None, Doc("Registry password used to publish the chart")] = None,
        registry_address: Annotated[
            str | None,
            Doc("Optional registry login address; defaults to the host from the target OCI URL"),
        ] = None,
        insecure: Annotated[bool | None, Doc("Use plain HTTP for chart push and base chart pull")] = False,
        git_host: Annotated[str, Doc("HTTPS Git host used for release tag authentication")] = "github.com",
        git_username: Annotated[str, Doc("HTTPS Git username used for release tag authentication")] = "x-access-token",
        git_remote: Annotated[str, Doc("Git remote that receives the release tag")] = "origin",
        skip_git_tag: Annotated[bool, Doc("Skip Git release tag checks and tag push")] = False,
        registry_service: Annotated[
            dagger.Service | None, Doc("Optional OCI registry service for local publication and base chart pulls")
        ] = None,
        base_chart_oci_url: Annotated[
            str,
            Doc("Optional base OCI chart reference with explicit tag (<ref>:<version>) for overlay repackaging"),
        ] = "",
    ) -> str:
        """Publish one Helm chart to OCI and optionally manage its Git release tag."""
        chart_source = chart_source or self.source
        normalized_oci_url = target_oci_url.strip().removeprefix("oci://").strip("/")
        if not normalized_oci_url:
            raise ValueError("target_oci_url: must not be empty")
        if bool(registry_login) != bool(registry_password):
            raise ValueError("registry_login and registry_password must be supplied together")
        if not skip_git_tag:
            if not git_remote.strip() or git_remote.startswith("-"):
                raise ValueError("git_remote must be a Git remote name")
            _normalize_git_tag_prefix(git_tag_prefix)
        if not await chart_source.glob("Chart.yaml"):
            raise ValueError("chart_source: not a Helm chart (missing Chart.yaml)")
        if base_chart_oci_url:
            chart_source = await self._repackage_chart(chart_source, base_chart_oci_url, insecure, registry_service)
            with_dependency_update = False

        metadata = json.loads(await self._helm(source=chart_source).get_chart_metadata_json())
        chart_name = str(metadata.get("name", "")).strip()
        if not chart_name:
            raise ValueError("chart_source: missing name in Chart.yaml")
        chart_version = str(metadata.get("version", "")).strip()
        resolved_version = (version or "").strip() or chart_version
        if not resolved_version:
            raise ValueError("chart_source: missing version in Chart.yaml")

        oci_chart_url = f"{normalized_oci_url}/{chart_name}"
        chart_ref = f"oci://{oci_chart_url}:{resolved_version}"

        git = None
        commit = ""
        release_tag = ""
        tag_ref = ""
        tag_exists = False
        if not skip_git_tag:
            release_tag = _format_release_tag(version=resolved_version, git_tag_prefix=git_tag_prefix)
            tag_ref = f"refs/tags/{release_tag}"
            git = await self._git_with_optional_auth(
                git_token=git_token,
                git_host=git_host,
                git_username=git_username,
                fresh_attempt=True,
            )
            git = git.with_fetched_refs(remote=git_remote, refspecs=[TAG_REFSPEC], prune=True)
            commit = (await git.get_head_sha()).strip()
            tag_exists = release_tag in await git.get_tags(pattern=release_tag)
            if tag_exists:
                _check_tag_commit(tag_ref, (await git.ensure_ref(ref=f"{tag_ref}^{{commit}}")).strip(), commit)

        registry_host = self.get_oci_registry_host(oci_url=normalized_oci_url)
        chart = self._helm(source=chart_source)
        chart_container = chart.container().with_env_variable("DAGGER_OCI_LOOKUP_ID", uuid4().hex)
        if registry_service is not None:
            chart_container = _with_registry_service(chart_container, registry_host, registry_service)
        chart = chart.with_container(container=chart_container)
        if registry_login and registry_password:
            chart = chart.with_registry_login(
                username=registry_login,
                password=registry_password,
                address=registry_address or registry_host,
            )

        already_published = await chart.is_already_published(
            oci_chart_url=oci_chart_url,
            version=resolved_version,
            insecure=insecure,
        )

        if skip_git_tag:
            if already_published:
                return f"skipped: chart already published\nchart: {chart_ref}"
            if with_dependency_update:
                chart = chart.with_dependency_update()
            pushed_package = await chart.push(
                oci_url=normalized_oci_url,
                version=version or "",
                app_version=app_version or "",
                insecure=insecure,
            )
            return f"published: {pushed_package}"

        if tag_exists and already_published:
            return f"skipped: chart and release tag already exist\nchart: {chart_ref}\nrelease tag: {release_tag}"

        package_name: str | None = None
        if not already_published:
            if with_dependency_update:
                chart = chart.with_dependency_update()
            package_name = await chart.push(
                oci_url=normalized_oci_url,
                version=version or "",
                app_version=app_version or "",
                insecure=insecure,
            )

        if not tag_exists and git is not None:
            try:
                git = git.create_tag(tag=release_tag).push_tag(tag=tag_ref, remote=git_remote)
                # Read the push result in the same snapshot, including for a filesystem remote.
                output = await (
                    git.container()
                    .with_env_variable("DAGGER_TAG_LOOKUP_ID", uuid4().hex)
                    .with_exec(["git", "ls-remote", "--tags", "--", git_remote, tag_ref, f"{tag_ref}^{{}}"])
                    .stdout()
                )
                refs = {ref: sha for sha, ref in (line.split("\t", 1) for line in output.splitlines() if "\t" in line)}
                _check_tag_commit(tag_ref, refs.get(f"{tag_ref}^{{}}", refs.get(tag_ref)), commit)
            except (dagger.QueryError, ValueError) as error:
                prefix = f"chart published as {package_name} ({chart_ref}), but " if package_name is not None else ""
                raise RuntimeError(f"{prefix}release tag {release_tag} failed:\n{_diagnostic(error)}") from None

        if package_name is not None:
            return f"published: {package_name}\nrelease tag: {release_tag}"
        return f"reused: {chart_ref}\nrelease tag: {release_tag}"

    def _updatecli(self):
        """Return the configured Updatecli module instance with source as the working tree."""
        return dag.updatecli(
            source=self.source,
            image_registry=self.updatecli_image_registry,
            image_repository=self.updatecli_image_repository,
            image_tag=self.updatecli_image_tag,
            container_user_id=self.updatecli_container_user_id,
        )

    @function
    def updatecli_container(self) -> dagger.Container:
        """Return the Updatecli runtime container used by the chart sync functions."""
        if self.updatecli_container_ is not None:
            return self.updatecli_container_
        return self._updatecli().container()

    @function
    def with_updatecli_container(
        self,
        container: Annotated[dagger.Container, Doc("Custom Updatecli runtime, for example with bound services")],
    ) -> Self:
        """Run the chart sync functions in a caller-provided runtime derived from updatecli_container()."""
        self.updatecli_container_ = container
        return self

    def _sync_charts_helper(self) -> dagger.Directory:
        return dag.directory().with_file(
            "chart_sync.py",
            dag.current_module().source().file("src/helm_ci/chart_sync.py"),
        )

    def _sync_charts_updatecli(self):
        """Return the Updatecli module running in the chart sync runtime with the helper mounted."""
        return (
            self._updatecli()
            .with_container(container=self.updatecli_container())
            .with_directory(path=HELPER_DIRECTORY, directory=self._sync_charts_helper())
        )

    async def _sync_charts_components(self, config_path: str, components: list[str] | None) -> list[dict]:
        """Validate the whole configuration and every pin, then return the selected components."""
        if not CHART_SYNC_CONFIG_PATH.fullmatch(config_path) or any(
            part in (".", "..") for part in config_path.split("/")
        ):
            raise ValueError(f"config_path: {config_path!r} must be a relative path inside source")
        command = ["python3", "-I", HELPER_PATH, "validate", f"--config={config_path}"]
        command += [f"--component={component}" for component in components or []]
        result = (
            self.updatecli_container()
            .with_directory(HELPER_DIRECTORY, self._sync_charts_helper())
            .with_exec(command, expect=dagger.ReturnType.ANY)
        )
        if await result.exit_code() != 0:
            raise ValueError((await result.stderr()).strip())
        return json.loads(await result.stdout())["components"]

    async def _sync_charts_manifest_file(
        self,
        config_path: str,
        components: list[str] | None,
        repository: str | None = None,
        branch: str | None = None,
    ) -> dagger.File:
        text = await self.sync_charts_manifest(
            config_path=config_path,
            components=components,
            repository=repository,
            branch=branch,
        )
        return dag.directory().with_new_file("manifest.yaml", text).file("manifest.yaml")

    @function
    async def sync_charts_manifest(
        self,
        config_path: Annotated[
            str, Doc("Chart sync configuration in source; pins are read from pins/ next to it")
        ] = DEFAULT_CHART_SYNC_CONFIG_PATH,
        components: Annotated[list[str] | None, Doc("Component IDs; all components when empty")] = None,
        repository: Annotated[str | None, Doc("GitHub repository owner/name for pull request mode")] = None,
        branch: Annotated[str | None, Doc("GitHub base branch for pull request mode")] = None,
    ) -> str:
        """Render the Updatecli manifest: local pipelines, or GitHub pipelines with repository and branch."""
        if bool(repository) != bool(branch):
            raise ValueError("repository and branch must be supplied together")
        if repository and not GITHUB_REPOSITORY.fullmatch(repository):
            raise ValueError(f"repository: {repository!r} must be owner/name")
        selected = await self._sync_charts_components(config_path, components)
        return render_manifest(selected, config_path, repository or None, branch or None)

    @function
    async def sync_charts_diff(
        self,
        config_path: Annotated[
            str, Doc("Chart sync configuration in source; pins are read from pins/ next to it")
        ] = DEFAULT_CHART_SYNC_CONFIG_PATH,
        components: Annotated[list[str] | None, Doc("Component IDs; all components when empty")] = None,
    ) -> str:
        """Preview upstream chart updates on source without writing files."""
        manifest = await self._sync_charts_manifest_file(config_path, components)
        return await self._sync_charts_updatecli().diff(config=manifest)

    @function
    async def sync_charts(
        self,
        config_path: Annotated[
            str, Doc("Chart sync configuration in source; pins are read from pins/ next to it")
        ] = DEFAULT_CHART_SYNC_CONFIG_PATH,
        components: Annotated[list[str] | None, Doc("Component IDs; all components when empty")] = None,
    ) -> dagger.Directory:
        """Synchronize components from upstream and return the updated source."""
        manifest = await self._sync_charts_manifest_file(config_path, components)
        updated = self._sync_charts_updatecli().applied_source(config=manifest)
        # Evaluate here, so Updatecli failures keep their output instead of an invalid result error.
        await updated.sync()
        return updated

    @function
    async def sync_charts_update(
        self,
        github_token: Annotated[dagger.Secret, Doc("GitHub token that pushes branches and opens pull requests")],
        repository: Annotated[str, Doc("GitHub repository owner/name")],
        branch: Annotated[str, Doc("GitHub base branch")],
        config_path: Annotated[
            str, Doc("Chart sync configuration in source; pins are read from pins/ next to it")
        ] = DEFAULT_CHART_SYNC_CONFIG_PATH,
        components: Annotated[list[str] | None, Doc("Component IDs; all components when empty")] = None,
    ) -> str:
        """Propose each upstream chart update as a GitHub pull request on its own working branch."""
        if not repository or not branch:
            raise ValueError("repository and branch must be supplied together")
        manifest = await self._sync_charts_manifest_file(config_path, components, repository, branch)
        return (
            await self._sync_charts_updatecli()
            .with_secret_variable(name=UPDATECLI_GITHUB_TOKEN, secret=github_token)
            .apply(config=manifest)
        )


def _normalize_git_tag_prefix(git_tag_prefix: str | None) -> str | None:
    if git_tag_prefix is None or git_tag_prefix == "":
        return None
    if not git_tag_prefix.strip().strip("/"):
        raise ValueError("git_tag_prefix: must not be empty")
    return git_tag_prefix.strip("/")


def _format_release_tag(version: str, git_tag_prefix: str | None) -> str:
    normalized_prefix = _normalize_git_tag_prefix(git_tag_prefix)
    git_tag = f"{normalized_prefix}/v{version}" if normalized_prefix is not None else f"v{version}"
    _validate_git_tag(git_tag)
    return git_tag


def _validate_git_tag(git_tag: str) -> None:
    components = git_tag.split("/")
    invalid = (
        not git_tag
        or git_tag == "@"
        or git_tag.startswith(("/", "-"))
        or git_tag.endswith(("/", "."))
        or ".." in git_tag
        or "@{" in git_tag
        or _GIT_REF_FORBIDDEN.search(git_tag) is not None
        or any(not component or component.startswith(".") or component.endswith(".lock") for component in components)
    )
    if invalid:
        raise ValueError(f"invalid Git release tag {git_tag!r}")


def _registry_hostname(registry_host: str) -> str:
    hostname = urlsplit(f"//{registry_host}").hostname
    return hostname or registry_host.split(":", 1)[0]


def _with_registry_service(
    container: dagger.Container, registry_host: str, registry_service: dagger.Service
) -> dagger.Container:
    """Bind a local OCI registry service and bypass proxies for its host."""
    registry_hostname = _registry_hostname(registry_host)
    no_proxy = ",".join(dict.fromkeys([registry_hostname, registry_host]))
    for proxy_var in _PROXY_VARIABLES:
        container = container.with_env_variable(proxy_var, "")
    return (
        container.with_service_binding(registry_hostname, registry_service)
        .with_env_variable("NO_PROXY", no_proxy)
        .with_env_variable("no_proxy", no_proxy)
    )


async def _optional_contents(directory: dagger.Directory, path: str) -> str:
    return await directory.file(path).contents() if await directory.glob(path) else ""


def _check_tag_commit(ref: str, actual: str | None, expected: str) -> None:
    if actual is None:
        raise ValueError(f"release tag {ref} is missing from the Git remote")
    if actual != expected:
        raise ValueError(f"release tag {ref} points to {actual}, expected commit {expected}")


def _diagnostic(error: Exception) -> str:
    if isinstance(error, dagger.ExecError):
        output = "\n".join(part for part in (error.stdout.strip(), error.stderr.strip()) if part)
        return output or str(error)
    return str(error)
