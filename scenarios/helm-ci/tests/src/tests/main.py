"""Dagger-native tests for the Helm CI scenario."""

import shlex
from collections.abc import Awaitable
from typing import Annotated, Self
from unittest import TestCase
from uuid import uuid4

import yaml
from dagger import Directory, Doc, ExecError, QueryError, Service, dag, function, object_type

from .fixtures import (
    REGISTRY_HOST,
    REGISTRY_IMAGE_REGISTRY,
    REGISTRY_IMAGE_REPOSITORY,
    REGISTRY_IMAGE_TAG,
    REGISTRY_PORT,
    scenario,
)
from .sync_charts import SyncChartsTests

FIXTURE_GIT_IMAGE_REGISTRY = "docker.io"
FIXTURE_GIT_IMAGE_REPOSITORY = "alpine/git"
# renovate: datasource=docker depName=alpine/git
FIXTURE_GIT_IMAGE_TAG = "v2.56.1"


@object_type
class Tests:
    """Test module entrypoint for Helm CI scenario checks."""

    helm_image_registry: str | None
    helm_image_repository: str | None
    helm_image_tag: str | None
    helm_container_user_id: str | None
    helm_unittest_image_registry: str | None
    helm_unittest_image_repository: str | None
    helm_unittest_image_tag: str | None
    helm_unittest_container_user_id: str | None
    git_image_registry: str | None
    git_image_repository: str | None
    git_image_tag: str | None
    git_container_user_id: str | None

    @classmethod
    async def create(
        cls,
        helm_image_registry: Annotated[str | None, Doc("Helm image registry override")] = None,
        helm_image_repository: Annotated[str | None, Doc("Helm image repository override")] = None,
        helm_image_tag: Annotated[str | None, Doc("Helm image tag override")] = None,
        helm_container_user_id: Annotated[str | None, Doc("Helm container user ID override")] = None,
        helm_unittest_image_registry: Annotated[str | None, Doc("Helm unittest image registry override")] = None,
        helm_unittest_image_repository: Annotated[str | None, Doc("Helm unittest image repository override")] = None,
        helm_unittest_image_tag: Annotated[str | None, Doc("Helm unittest image tag override")] = None,
        helm_unittest_container_user_id: Annotated[str | None, Doc("Helm unittest container user ID override")] = None,
        git_image_registry: Annotated[str | None, Doc("Git image registry override")] = None,
        git_image_repository: Annotated[str | None, Doc("Git image repository override")] = None,
        git_image_tag: Annotated[str | None, Doc("Git image tag override")] = None,
        git_container_user_id: Annotated[str | None, Doc("Git container user ID override")] = None,
    ) -> Self:
        """Allow verification and publication to use mirrored images and custom UIDs."""
        return cls(
            helm_image_registry=helm_image_registry,
            helm_image_repository=helm_image_repository,
            helm_image_tag=helm_image_tag,
            helm_container_user_id=helm_container_user_id,
            helm_unittest_image_registry=helm_unittest_image_registry,
            helm_unittest_image_repository=helm_unittest_image_repository,
            helm_unittest_image_tag=helm_unittest_image_tag,
            helm_unittest_container_user_id=helm_unittest_container_user_id,
            git_image_registry=git_image_registry,
            git_image_repository=git_image_repository,
            git_image_tag=git_image_tag,
            git_container_user_id=git_container_user_id,
        )

    @function
    def module(self) -> str:
        """Return the test module name."""
        return "helm-ci-tests"

    @function
    async def all(self) -> None:
        """Run all Helm CI scenario tests."""
        await self.verify_chart()
        await self.verify_chart_uses_chart_source_override()
        await self.verify_chart_rejects_invalid_chart_source_override()
        await self.verify_library_chart()
        await self.verify_chart_rejects_non_chart_directory()
        await self.custom_suite_patterns_replace_defaults()
        await self.empty_suite_patterns_skip_unittest()
        await self.selected_failing_suite_fails()
        await self.gets_unprefixed_chart_release_tag()
        await self.gets_chart_release_tag()
        await self.gets_chart_release_tag_with_version_override()
        await self.normalizes_chart_release_tag_prefix()
        await self.rejects_invalid_git_tag_prefix()
        await self.publish_chart_uses_chart_source_override()
        await self.publish_chart_requires_registry_credentials_together()
        await self.publish_chart_with_skip_git_tag_publishes_and_skips()
        await self.publish_chart_publishes_and_skips_when_tag_and_chart_exist()
        await self.publish_chart_rejects_existing_tag_on_different_commit()
        await self.publish_chart_recovers_partial_releases()
        await self.publish_chart_reports_published_chart_when_tag_push_fails()
        await self.repackages_base_chart()
        await self.repackage_rejects_invalid_urls()
        await self.gets_oci_registry_host()
        await self.gets_oci_registry_host_with_port()
        await self.sync_charts().all()

    @function
    def sync_charts(self) -> SyncChartsTests:
        """Return the chart sync tests."""
        return SyncChartsTests()

    @function
    async def verify_chart(self) -> None:
        """Verify the scenario source, including both default suite extensions."""
        chart = self._chart_with_passing_suite("tests/units/config_test.yaml").with_new_file(
            "tests/units/second_test.yml", self._passing_suite("second default suite")
        )
        output = await self._helm_ci(chart).verify_chart()

        test = TestCase()
        test.assertIn("lint:", output)
        test.assertIn("template:", output)
        test.assertIn("unittest:\n", output)
        test.assertIn("tests/units/config_test.yaml", output)
        test.assertIn("tests/units/second_test.yml", output)

    @function
    async def verify_chart_uses_chart_source_override(self) -> None:
        """Use the explicit chart source and ignore unrelated YAML under tests/."""
        helm_ci = self._helm_ci(self._non_chart_directory())
        chart = self._fixture_chart().with_new_file("tests/e2e/kind.yaml", "kind: Cluster\n")
        output = await helm_ci.verify_chart(chart_source=chart)

        test_case = TestCase()
        test_case.assertIn("lint:", output)
        test_case.assertIn("template:", output)
        test_case.assertIn("unittest: skipped (no suite files matched configured patterns)", output)

    @function
    async def verify_chart_rejects_invalid_chart_source_override(self) -> None:
        """Verify an invalid override is not replaced by a valid scenario source."""
        helm_ci = self._helm_ci(self._fixture_chart())
        with TestCase().assertRaisesRegex(Exception, "not a Helm chart"):
            await helm_ci.verify_chart(chart_source=self._non_chart_directory())

    @function
    async def verify_library_chart(self) -> None:
        """Verify a library chart skips templating."""
        helm_ci = self._helm_ci(self._fixture_library_chart())
        output = await helm_ci.verify_chart()

        TestCase().assertIn("template: skipped (library chart)", output)

    @function
    async def verify_chart_rejects_non_chart_directory(self) -> None:
        """Verify a directory without Chart.yaml is rejected."""
        helm_ci = self._helm_ci(self._non_chart_directory())
        try:
            await helm_ci.verify_chart()
        except Exception as error:
            TestCase().assertIn("not a Helm chart", str(error))
        else:
            raise AssertionError("Expected non-chart directory validation to fail")

    @function
    async def custom_suite_patterns_replace_defaults(self) -> None:
        """Forward multiple patterns and exclude a failing default suite."""
        chart = (
            self._chart_with_passing_suite("checks/yaml/config_test.yaml")
            .with_new_file("checks/yml/config_test.yml", self._passing_suite("second custom suite"))
            .with_new_file("tests/units/failing_test.yaml", self._failing_suite())
        )
        output = await self._helm_ci(chart).verify_chart(
            unittest_suite_files=["checks/yaml/*_test.yaml", "checks/yml/*_test.yml"]
        )

        test_case = TestCase()
        test_case.assertIn("checks/yaml/config_test.yaml", output)
        test_case.assertIn("checks/yml/config_test.yml", output)
        test_case.assertNotIn("tests/units/failing_test.yaml", output)

    @function
    async def empty_suite_patterns_skip_unittest(self) -> None:
        """Verify an explicit empty suite pattern list skips Helm unittest."""
        chart = self._chart_with_passing_suite("tests/units/config_test.yaml")
        output = await self._helm_ci(chart).verify_chart(unittest_suite_files=[])

        TestCase().assertIn("unittest: skipped (no suite files matched configured patterns)", output)

    @function
    async def selected_failing_suite_fails(self) -> None:
        """Verify failure from a selected suite propagates from verify-chart."""
        chart = self._fixture_chart().with_new_file("checks/failing_test.yaml", self._failing_suite())
        with TestCase().assertRaises(QueryError):
            await self._helm_ci(chart).verify_chart(unittest_suite_files=["checks/*_test.yaml"])

    @function
    async def gets_unprefixed_chart_release_tag(self) -> None:
        """Verify release tag omits the prefix when git_tag_prefix is omitted or empty."""
        helm_ci = self._helm_ci(self._fixture_chart())
        omitted = await helm_ci.get_chart_release_tag()
        empty = await helm_ci.get_chart_release_tag(git_tag_prefix="")
        overridden = await helm_ci.get_chart_release_tag(version="2.0.0")

        test_case = TestCase()
        test_case.assertEqual("v1.0.0", omitted)
        test_case.assertEqual("v1.0.0", empty)
        test_case.assertEqual("v2.0.0", overridden)

    @function
    async def gets_chart_release_tag(self) -> None:
        """Verify release tag combines its prefix and Chart.yaml version."""
        tag = await self._helm_ci(self._fixture_chart()).get_chart_release_tag(git_tag_prefix="charts/ns-configurator")

        TestCase().assertEqual("charts/ns-configurator/v1.0.0", tag)

    @function
    async def gets_chart_release_tag_with_version_override(self) -> None:
        """Verify release tag uses the effective overridden package version."""
        tag = await self._helm_ci(self._fixture_chart()).get_chart_release_tag(
            git_tag_prefix="charts/ns-configurator",
            version="2.0.0",
        )

        TestCase().assertEqual("charts/ns-configurator/v2.0.0", tag)

    @function
    async def normalizes_chart_release_tag_prefix(self) -> None:
        """Verify release tag strips surrounding separators from its prefix."""
        tag = await self._helm_ci(self._fixture_chart()).get_chart_release_tag(
            git_tag_prefix="/charts/ns-configurator/"
        )

        TestCase().assertEqual("charts/ns-configurator/v1.0.0", tag)

    @function
    async def rejects_invalid_git_tag_prefix(self) -> None:
        """Verify non-empty prefixes that normalize to empty or invalid Git refs are rejected."""
        helm_ci = self._helm_ci(self._fixture_chart())
        test_case = TestCase()

        for empty_prefix in ("/", "   ", " / "):
            test_case.assertIn(
                "git_tag_prefix: must not be empty",
                await self._failure_output(helm_ci.get_chart_release_tag(git_tag_prefix=empty_prefix)),
            )
            test_case.assertIn(
                "git_tag_prefix: must not be empty",
                await self._failure_output(
                    helm_ci.publish_chart(
                        target_oci_url="registry.invalid/charts",
                        git_tag_prefix=empty_prefix,
                        git_token=dag.set_secret("helm-ci-test-git-token", "unused"),
                    )
                ),
            )

        for invalid_prefix in ("bad..prefix", "-bad", "charts/bad name", "charts/app.lock"):
            test_case.assertIn(
                "invalid Git release tag",
                await self._failure_output(helm_ci.get_chart_release_tag(git_tag_prefix=invalid_prefix)),
            )
            test_case.assertIn(
                "invalid Git release tag",
                await self._failure_output(
                    helm_ci.publish_chart(
                        target_oci_url="registry.invalid/charts",
                        git_tag_prefix=invalid_prefix,
                    )
                ),
            )

    @function
    async def publish_chart_uses_chart_source_override(self) -> None:
        """Verify publish metadata is read from an explicit chart source override."""
        helm_ci = self._helm_ci(self._fixture_chart())
        error = await self._failure_output(
            helm_ci.publish_chart(
                target_oci_url="registry.invalid/charts",
                git_tag_prefix="charts/missing",
                git_token=dag.set_secret("helm-ci-test-override-git-token", "unused"),
                chart_source=self._non_chart_directory(),
            )
        )

        TestCase().assertIn("chart_source: not a Helm chart (missing Chart.yaml)", error)

    @function
    async def publish_chart_requires_registry_credentials_together(self) -> None:
        """Verify registry authentication inputs are supplied as a pair."""
        helm_ci = self._helm_ci(self._fixture_chart())
        error = await self._failure_output(
            helm_ci.publish_chart(
                target_oci_url="registry.invalid/charts",
                git_tag_prefix="charts/ns-configurator",
                git_token=dag.set_secret("helm-ci-paired-auth-git-token", "unused"),
                registry_login="registry-user",
                with_dependency_update=False,
            )
        )

        TestCase().assertIn("registry_login and registry_password must be supplied together", error)

    @function
    async def publish_chart_with_skip_git_tag_publishes_and_skips(self) -> None:
        """Publish and idempotently skip via OCI when skip_git_tag is true without Git metadata."""
        registry, oci_url = await self._oci_registry()
        try:
            helm_ci = self._helm_ci(self._fixture_chart(), helm_container_user_id="12345")
            published = await helm_ci.publish_chart(
                target_oci_url=oci_url,
                git_tag_prefix="/",
                skip_git_tag=True,
                insecure=True,
                registry_service=registry,
                with_dependency_update=False,
            )
            skipped = await helm_ci.publish_chart(
                target_oci_url=oci_url,
                git_tag_prefix="bad..prefix",
                chart_source=self._chart_with_unreachable_dependency(),
                skip_git_tag=True,
                insecure=True,
                registry_service=registry,
                with_dependency_update=True,
            )

            test_case = TestCase()
            test_case.assertEqual("published: ns-configurator-1.0.0.tgz", published)
            test_case.assertEqual(
                f"skipped: chart already published\nchart: oci://{oci_url}/ns-configurator:1.0.0",
                skipped,
            )
        finally:
            await registry.stop()

    @function
    async def publish_chart_publishes_and_skips_when_tag_and_chart_exist(self) -> None:
        """Publish unprefixed and prefixed releases and skip when both tag on HEAD and OCI chart exist."""
        registry, oci_url = await self._oci_registry()
        try:
            unprefixed_repo = self._git_repository()
            helm_ci = self._helm_ci(unprefixed_repo, helm_container_user_id="12345", git_container_user_id="12346")
            published_unprefixed = await helm_ci.publish_chart(
                target_oci_url=oci_url,
                chart_source=self._fixture_chart(),
                insecure=True,
                registry_service=registry,
                with_dependency_update=False,
            )

            tagged_unprefixed_repo = self._git_repository(remote_tag="v1.0.0")
            skipped_unprefixed = await self._helm_ci(
                tagged_unprefixed_repo, helm_container_user_id="12345", git_container_user_id="12346"
            ).publish_chart(
                target_oci_url=oci_url,
                git_tag_prefix="",
                chart_source=self._chart_with_unreachable_dependency(),
                insecure=True,
                registry_service=registry,
                with_dependency_update=True,
            )

            prefixed_oci_url = f"{oci_url}-prefixed"
            prefixed_repo = self._git_repository()
            published_prefixed = await self._helm_ci(
                prefixed_repo, helm_container_user_id="12345", git_container_user_id="12346"
            ).publish_chart(
                target_oci_url=prefixed_oci_url,
                git_tag_prefix="charts/ns-configurator",
                chart_source=self._fixture_chart(),
                insecure=True,
                registry_service=registry,
                with_dependency_update=False,
            )

            tagged_prefixed_repo = self._git_repository(remote_tag="charts/ns-configurator/v1.0.0")
            skipped_prefixed = await self._helm_ci(
                tagged_prefixed_repo, helm_container_user_id="12345", git_container_user_id="12346"
            ).publish_chart(
                target_oci_url=prefixed_oci_url,
                git_tag_prefix="charts/ns-configurator",
                chart_source=self._chart_with_unreachable_dependency(),
                insecure=True,
                registry_service=registry,
                with_dependency_update=True,
            )

            test_case = TestCase()
            test_case.assertEqual("published: ns-configurator-1.0.0.tgz\nrelease tag: v1.0.0", published_unprefixed)
            test_case.assertEqual(
                (
                    "skipped: chart and release tag already exist\n"
                    f"chart: oci://{oci_url}/ns-configurator:1.0.0\n"
                    "release tag: v1.0.0"
                ),
                skipped_unprefixed,
            )
            test_case.assertEqual(
                "published: ns-configurator-1.0.0.tgz\nrelease tag: charts/ns-configurator/v1.0.0",
                published_prefixed,
            )
            test_case.assertEqual(
                (
                    "skipped: chart and release tag already exist\n"
                    f"chart: oci://{prefixed_oci_url}/ns-configurator:1.0.0\n"
                    "release tag: charts/ns-configurator/v1.0.0"
                ),
                skipped_prefixed,
            )
        finally:
            await registry.stop()

    @function
    async def publish_chart_rejects_existing_tag_on_different_commit(self) -> None:
        """Fail before pushing to OCI when the release tag already points to an older commit."""
        registry, oci_url = await self._oci_registry()
        try:
            repository = self._git_repository(remote_tag="charts/ns-configurator/v1.0.0", advance_head=True)
            head_sha = await self._git_rev(repository, "HEAD")
            tagged_sha = await self._git_rev(repository, "HEAD~1")

            error = await self._failure_output(
                self._helm_ci(repository).publish_chart(
                    target_oci_url=oci_url,
                    git_tag_prefix="charts/ns-configurator",
                    chart_source=self._fixture_chart(),
                    insecure=True,
                    registry_service=registry,
                    with_dependency_update=False,
                )
            )
            # Confirm the conflicting call did not push the chart to OCI.
            after = await self._helm_ci(self._fixture_chart()).publish_chart(
                target_oci_url=oci_url,
                skip_git_tag=True,
                insecure=True,
                registry_service=registry,
                with_dependency_update=False,
            )

            test_case = TestCase()
            test_case.assertIn(
                (
                    "release tag refs/tags/charts/ns-configurator/v1.0.0 "
                    f"points to {tagged_sha}, expected commit {head_sha}"
                ),
                error,
            )
            test_case.assertEqual("published: ns-configurator-1.0.0.tgz", after)
        finally:
            await registry.stop()

    @function
    async def publish_chart_recovers_partial_releases(self) -> None:
        """Recover both partial release states: tag on HEAD without OCI chart, and OCI chart without tag."""
        registry, oci_url = await self._oci_registry()
        try:
            tagged_repo = self._git_repository(remote_tag="charts/ns-configurator/v1.0.0")
            pushed_with_existing_tag = await self._helm_ci(tagged_repo).publish_chart(
                target_oci_url=oci_url,
                git_tag_prefix="charts/ns-configurator",
                chart_source=self._fixture_chart(),
                insecure=True,
                registry_service=registry,
                with_dependency_update=False,
            )

            untagged_repo = self._git_repository()
            reused_existing_chart = await self._helm_ci(untagged_repo).publish_chart(
                target_oci_url=oci_url,
                chart_source=self._chart_with_unreachable_dependency(),
                insecure=True,
                registry_service=registry,
                with_dependency_update=True,
            )

            test_case = TestCase()
            test_case.assertEqual(
                "published: ns-configurator-1.0.0.tgz\nrelease tag: charts/ns-configurator/v1.0.0",
                pushed_with_existing_tag,
            )
            test_case.assertEqual(
                f"reused: oci://{oci_url}/ns-configurator:1.0.0\nrelease tag: v1.0.0",
                reused_existing_chart,
            )
        finally:
            await registry.stop()

    @function
    async def publish_chart_reports_published_chart_when_tag_push_fails(self) -> None:
        """Report both the published chart reference and Git failure when tag push is rejected."""
        registry, oci_url = await self._oci_registry()
        try:
            repository = self._git_repository(reject_push=True)
            error = await self._failure_output(
                self._helm_ci(repository).publish_chart(
                    target_oci_url=oci_url,
                    git_tag_prefix="charts/ns-configurator",
                    chart_source=self._fixture_chart(),
                    insecure=True,
                    registry_service=registry,
                    with_dependency_update=False,
                )
            )
            # Confirm the chart was already pushed to OCI before the tag failure.
            skipped = await self._helm_ci(self._fixture_chart()).publish_chart(
                target_oci_url=oci_url,
                skip_git_tag=True,
                insecure=True,
                registry_service=registry,
                with_dependency_update=False,
            )

            test_case = TestCase()
            test_case.assertIn("chart published as ns-configurator-1.0.0.tgz", error)
            test_case.assertIn(f"oci://{oci_url}/ns-configurator:1.0.0", error)
            test_case.assertIn("release tag charts/ns-configurator/v1.0.0 failed", error)
            test_case.assertIn("fixture rejected release tag push", error)
            test_case.assertEqual(
                f"skipped: chart already published\nchart: oci://{oci_url}/ns-configurator:1.0.0",
                skipped,
            )
        finally:
            await registry.stop()

    @function
    async def repackages_base_chart(self) -> None:
        """Verify and publish an overlay chart repackaged onto a base OCI chart."""
        registry, oci_url = await self._oci_registry()
        base_chart_oci_url = f"{oci_url}/base-universal:3.2.5"
        target_oci_url = f"{oci_url}/published"
        overlay = self._helm_ci(self._test_chart("repackage-overlay"))
        try:
            await self._helm_ci(self._test_chart("repackage-base")).publish_chart(
                target_oci_url=oci_url,
                skip_git_tag=True,
                insecure=True,
                registry_service=registry,
                with_dependency_update=False,
            )
            verified = await overlay.verify_chart(
                base_chart_oci_url=f"oci://{base_chart_oci_url}", insecure=True, registry_service=registry
            )
            # Publish twice, with and without the oci:// prefix; the second call finds the published chart.
            published, skipped = [
                await overlay.publish_chart(
                    target_oci_url=url,
                    base_chart_oci_url=base_chart_oci_url,
                    skip_git_tag=True,
                    insecure=True,
                    registry_service=registry,
                )
                for url in (f"oci://{target_oci_url}", target_oci_url)
            ]
            pulled = (
                scenario(dag.directory(), registry)
                .updatecli_container()
                .with_exec(
                    ["helm", "pull", f"oci://{target_oci_url}/kelm-overlay", "--version", "0.3.0"]
                    + ["--untar", "--untardir", "/tmp/pulled", "--plain-http"]
                )
                .directory("/tmp/pulled/kelm-overlay")
            )
            chart = yaml.safe_load(await pulled.file("Chart.yaml").contents())
            values = yaml.safe_load(await pulled.file("values.yaml").contents())
            dashboard = await pulled.file("dashboards/kelm.json").contents()
        finally:
            await registry.stop()

        test_case = TestCase()
        for expected in (
            "chart: kelm-overlay-0.3.0",
            'appVersion: "0.3.0"',
            "keep: base-val",
            "override: overlay-new",
            "overlay-dashboard",
            "subdep-enabled: sub-from-overlay",
        ):
            test_case.assertIn(expected, verified)
        test_case.assertEqual("published: kelm-overlay-0.3.0.tgz", published)
        test_case.assertEqual(
            f"skipped: chart already published\nchart: oci://{target_oci_url}/kelm-overlay:0.3.0", skipped
        )
        # Overlay metadata replaces the base metadata; base-only icon and maintainers are dropped.
        dependencies = chart.pop("dependencies")
        overlay_chart = yaml.safe_load(await self._test_chart("repackage-overlay").file("Chart.yaml").contents())
        test_case.assertEqual(overlay_chart, chart)
        test_case.assertEqual([("subdep", "subdep.enabled")], [(dep["name"], dep["condition"]) for dep in dependencies])
        test_case.assertEqual(
            {
                "nested": {"keep": "base-val", "override": "overlay-new", "removeMe": None},
                "subdep": {"enabled": True, "label": "sub-from-overlay"},
            },
            values,
        )
        test_case.assertIn("overlay-dashboard", dashboard)

    @function
    async def repackage_rejects_invalid_urls(self) -> None:
        """Reject base chart references without an explicit version and an empty target OCI URL."""
        helm_ci = self._helm_ci(self._test_chart("repackage-overlay"))
        test_case = TestCase()
        for invalid_base in (
            "registry.nixys.io/nuc/nxs-universal-chart",
            "oci://registry:5000/nuc/base",
            "registry.nixys.io/nuc/nxs-universal-chart:",
            "   ",
        ):
            test_case.assertIn(
                "base_chart_oci_url:",
                await self._failure_output(helm_ci.verify_chart(base_chart_oci_url=invalid_base)),
            )
        test_case.assertIn(
            "target_oci_url: must not be empty",
            await self._failure_output(helm_ci.publish_chart(target_oci_url="oci://", skip_git_tag=True)),
        )

    @function
    async def gets_oci_registry_host(self) -> None:
        """Verify registry authentication uses the host from the OCI URL."""
        registry_host = await self._helm_ci(self._fixture_chart()).get_oci_registry_host(
            oci_url="oci://ghcr.io/riftonix/libs/"
        )

        TestCase().assertEqual("ghcr.io", registry_host)

    @function
    async def gets_oci_registry_host_with_port(self) -> None:
        """Verify registry host extraction preserves an explicit port."""
        registry_host = await self._helm_ci(self._fixture_chart()).get_oci_registry_host(
            oci_url="registry.example.com:5000/team/charts"
        )

        TestCase().assertEqual("registry.example.com:5000", registry_host)

    def _helm_ci(
        self,
        source: Directory,
        *,
        helm_container_user_id: str | None = None,
        git_container_user_id: str | None = None,
    ):
        return dag.helm_ci(
            source=source,
            helm_image_registry=self.helm_image_registry,
            helm_image_repository=self.helm_image_repository,
            helm_image_tag=self.helm_image_tag,
            helm_container_user_id=self.helm_container_user_id or helm_container_user_id,
            helm_unittest_image_registry=self.helm_unittest_image_registry,
            helm_unittest_image_repository=self.helm_unittest_image_repository,
            helm_unittest_image_tag=self.helm_unittest_image_tag,
            helm_unittest_container_user_id=self.helm_unittest_container_user_id,
            git_image_registry=self.git_image_registry,
            git_image_repository=self.git_image_repository,
            git_image_tag=self.git_image_tag,
            git_container_user_id=self.git_container_user_id or git_container_user_id,
        )

    def _non_chart_directory(self) -> Directory:
        """Return a directory without Chart.yaml."""
        return dag.directory().with_new_file("README.md", "not a chart")

    def _fixture_chart(self) -> Directory:
        """Return the fixture chart directory."""
        return self._test_chart("ns-configurator")

    def _test_chart(self, name: str) -> Directory:
        """Return a chart directory from the test module charts/ tree."""
        return dag.current_module().source().directory(f"charts/{name}")

    async def _oci_registry(self) -> tuple[Service, str]:
        """Start an ephemeral plain-HTTP OCI registry service and return (service, oci_url)."""
        fixture_id = uuid4().hex
        service = await (
            dag.container()
            .from_(f"{REGISTRY_IMAGE_REGISTRY}/{REGISTRY_IMAGE_REPOSITORY}:{REGISTRY_IMAGE_TAG}")
            .with_env_variable("DAGGER_HELM_CI_REGISTRY_FIXTURE", fixture_id)
            .with_exposed_port(REGISTRY_PORT)
            .as_service(use_entrypoint=True)
            .start()
        )
        return service, f"{REGISTRY_HOST}:{REGISTRY_PORT}/helm-ci-{fixture_id}"

    async def _failure_output(self, call: Awaitable[object]) -> str:
        """Assert that a Dagger call raises QueryError and return its diagnostic text."""
        with TestCase().assertRaises(QueryError) as failure:
            await call
        error = failure.exception
        if isinstance(error, ExecError):
            return f"{error}\n{error.stdout}\n{error.stderr}"
        return str(error)

    async def _git_rev(self, repository: Directory, ref: str) -> str:
        """Resolve a Git ref inside a fixture repository."""
        registry = self.git_image_registry or FIXTURE_GIT_IMAGE_REGISTRY
        name = self.git_image_repository or FIXTURE_GIT_IMAGE_REPOSITORY
        tag = self.git_image_tag or FIXTURE_GIT_IMAGE_TAG
        output = await (
            dag.container()
            .from_(f"{registry}/{name}:{tag}")
            .with_workdir("/work/repo")
            .with_directory("/work/repo", repository)
            .with_exec(["git", "rev-parse", ref])
            .stdout()
        )
        return output.strip()

    def _git_repository(
        self,
        *,
        remote_tag: str | None = None,
        advance_head: bool = False,
        reject_push: bool = False,
    ) -> Directory:
        """Return a Git repository with a local bare origin remote."""
        registry = self.git_image_registry or FIXTURE_GIT_IMAGE_REGISTRY
        repository = self.git_image_repository or FIXTURE_GIT_IMAGE_REPOSITORY
        tag = self.git_image_tag or FIXTURE_GIT_IMAGE_TAG
        commands = [
            "git init --initial-branch main .",
            "git config user.name 'Dagger Test'",
            "git config user.email dagger-test@example.local",
            "printf 'release\\n' > README.md",
            "git add README.md",
            "git commit -m release",
        ]
        if remote_tag is not None:
            commands.append(f"git tag -am release {shlex.quote(remote_tag)}")
        commands.extend(
            [
                "mkdir -p .remote",
                "git clone --bare --no-hardlinks . .remote/origin.git",
                "git remote add origin .remote/origin.git",
            ]
        )
        if remote_tag is not None:
            commands.append(f"git tag -d {shlex.quote(remote_tag)}")
        if advance_head:
            commands.append("git commit --allow-empty -m next")

        container = (
            dag.container()
            .from_(f"{registry}/{repository}:{tag}")
            .with_workdir("/work/repo")
            .with_exec(["sh", "-ec", "\n".join(commands)])
        )
        if reject_push:
            container = container.with_new_file(
                "/work/repo/.remote/origin.git/hooks/pre-receive",
                '#!/bin/sh\necho "fixture rejected release tag push" >&2\nexit 1\n',
                permissions=0o755,
            )
        return container.directory("/work/repo")

    def _chart_with_unreachable_dependency(self) -> Directory:
        """Return a copy of the fixture chart whose dependency update would fail if executed."""
        return self._fixture_chart().with_new_file(
            "Chart.yaml",
            (
                "apiVersion: v2\n"
                "name: ns-configurator\n"
                "version: 1.0.0\n"
                "type: application\n"
                "dependencies:\n"
                "  - name: missing-dep\n"
                "    version: 1.0.0\n"
                "    repository: https://registry.invalid\n"
            ),
        )

    def _fixture_library_chart(self) -> Directory:
        """Return a copy of the fixture chart with library type metadata."""
        return (
            dag.current_module()
            .source()
            .directory("charts/ns-configurator")
            .with_new_file(
                "Chart.yaml",
                "apiVersion: v2\nname: ns-configurator\nversion: 0.1.0\ntype: library\n",
            )
        )

    def _chart_with_passing_suite(self, path: str) -> Directory:
        """Return a fixture chart with a passing suite at the requested path."""
        return self._fixture_chart().with_new_file(path, self._passing_suite("selected suite"))

    def _passing_suite(self, name: str) -> str:
        """Return a passing Helm unittest suite."""
        return (
            f"suite: {name}\n"
            "templates:\n"
            "  - templates/limit-range.yaml\n"
            "tests:\n"
            "  - it: renders the configured limit range\n"
            "    asserts:\n"
            "      - equal:\n"
            "          path: metadata.name\n"
            "          value: limit-range\n"
        )

    def _failing_suite(self) -> str:
        """Return a failing Helm unittest suite."""
        return (
            "suite: selected failure\n"
            "templates:\n"
            "  - templates/limit-range.yaml\n"
            "tests:\n"
            "  - it: propagates a selected failure\n"
            "    asserts:\n"
            "      - equal:\n"
            "          path: metadata.name\n"
            "          value: unexpected-name\n"
        )
