from unittest import TestCase

import dagger

from .fixtures import SyntheticGitRepos


class ComponentTests(SyntheticGitRepos):
    """Component discovery behavior tests."""

    async def all(self) -> None:
        await self.components_from_explicit_roots()
        await self.components_from_glob_like_roots()
        await self.changed_components_from_component_roots()
        await self.changed_components_from_deletions_and_moves()
        await self.shared_path_change_returns_all_components()
        await self.single_component_change_returns_repository_root()
        await self.changed_components_filtered_by_component_files()
        await self.changed_components_filtered_by_component_file_globs()
        await self.component_files_preserves_shared_paths_override()
        await self.component_files_in_single_component_mode()
        await self.component_files_ignores_changed_file_equal_to_component()
        await self.invalid_component_files_patterns_fail()

    async def components_from_explicit_roots(self) -> None:
        """Return existing explicit component roots in stable sorted order."""
        git = self.git(self.repo_with_components().directory("/work/repo"))

        components = await git.get_components(
            component_roots=[
                "services/web",
                "services/missing",
                "services/api",
                "./packages/shared/",
                "services/api",
            ]
        )

        test_case = TestCase()
        test_case.assertEqual(["packages/shared", "services/api", "services/web"], components)

    async def components_from_glob_like_roots(self) -> None:
        """Return component roots discovered from glob-like patterns."""
        git = self.git(self.repo_with_components().directory("/work/repo"))

        components = await git.get_components(component_roots=["services/*", "packages/*", "deploy/*"])
        nested_components = await git.get_components(component_roots=["environments/*/apps/*"])

        test_case = TestCase()
        test_case.assertEqual(["packages/shared", "services/api", "services/web"], components)
        test_case.assertEqual(["environments/dev/apps/api", "environments/prod/apps/api"], nested_components)

    async def changed_components_from_component_roots(self) -> None:
        """Return discovered components whose files changed between refs."""
        git = self.git(self.repo_with_changed_components().directory("/work/repo"))

        explicit_components = await git.get_changed_components(
            base_ref="main",
            head_ref="feature",
            component_roots=["services/api", "services/web", "packages/shared"],
        )
        glob_components = await git.get_changed_components(
            base_ref="main",
            head_ref="feature",
            component_roots=["services/*", "packages/*"],
        )
        unchanged_components = await git.get_changed_components(
            base_ref="main",
            head_ref="feature",
            component_roots=["services/web"],
        )

        test_case = TestCase()
        test_case.assertEqual(["packages/shared", "services/api"], explicit_components)
        test_case.assertEqual(["packages/shared", "services/api"], glob_components)
        test_case.assertEqual([], unchanged_components)

    async def changed_components_from_deletions_and_moves(self) -> None:
        """Select components for removed files and both ends of a move."""
        repo = (
            self.repo_with_changed_components()
            .with_exec(["git", "checkout", "-b", "move", "main"])
            .with_exec(["git", "mv", "services/web/old.py", "services/api/moved.py"])
            .with_exec(["git", "rm", "packages/shared/old.py"])
            .with_exec(["git", "commit", "-m", "remove and move files"])
        )
        components = await self.git(repo.directory("/work/repo")).get_changed_components(
            base_ref="main", head_ref="move", component_roots=["services/*", "packages/*"]
        )

        TestCase().assertEqual(["packages/shared", "services/api", "services/web"], components)

    async def shared_path_change_returns_all_components(self) -> None:
        """Return all discovered components when a shared path changes."""
        git = self.git(self.repo_with_shared_path_change().directory("/work/repo"))

        components = await git.get_changed_components(
            base_ref="main",
            head_ref="feature",
            component_roots=["services/*", "packages/*"],
            shared_paths=["shared"],
        )
        file_components = await git.get_changed_components(
            base_ref="main",
            head_ref="feature",
            component_roots=["services/api", "services/web", "packages/shared"],
            shared_paths=["shared/config.yaml"],
        )

        test_case = TestCase()
        test_case.assertEqual(["packages/shared", "services/api", "services/web"], components)
        test_case.assertEqual(["packages/shared", "services/api", "services/web"], file_components)

    async def single_component_change_returns_repository_root(self) -> None:
        """Return the repository root component when matching files change in single-component mode."""
        git = self.git(self.repo_with_single_component_changes().directory("/work/repo"))

        source_components = await git.get_changed_components(
            base_ref="main",
            head_ref="feature",
            component_roots=["src"],
            single_component=True,
        )
        root_components = await git.get_changed_components(
            base_ref="main",
            head_ref="feature",
            component_roots=["."],
            single_component=True,
        )
        unchanged_components = await git.get_changed_components(
            base_ref="main",
            head_ref="docs-only",
            component_roots=["src"],
            single_component=True,
        )
        shared_components = await git.get_changed_components(
            base_ref="main",
            head_ref="docs-only",
            component_roots=["src"],
            shared_paths=["docs"],
            single_component=True,
        )

        test_case = TestCase()
        test_case.assertEqual(["."], source_components)
        test_case.assertEqual(["."], root_components)
        test_case.assertEqual([], unchanged_components)
        test_case.assertEqual(["."], shared_components)

    async def changed_components_filtered_by_component_files(self) -> None:
        """Select only components with changes matching component-relative exact file paths."""
        git = self.git(self.repo_with_component_file_changes().directory("/work/repo"))

        exact_match = await git.get_changed_components(
            base_ref="main",
            head_ref="mixed",
            component_roots=["charts/*", "libs/*"],
            component_files=["Chart.yaml"],
        )
        normalized_prefix = await git.get_changed_components(
            base_ref="main",
            head_ref="mixed",
            component_roots=["charts/*", "libs/*"],
            component_files=["././Chart.yaml"],
        )
        recursive_match = await git.get_changed_components(
            base_ref="main",
            head_ref="mixed",
            component_roots=["charts/*", "libs/*"],
            component_files=["**/Chart.yaml"],
        )
        empty_filter = await git.get_changed_components(
            base_ref="main",
            head_ref="mixed",
            component_roots=["charts/*", "libs/*"],
            component_files=[],
        )

        test_case = TestCase()
        test_case.assertEqual(["charts/appchart"], exact_match)
        test_case.assertEqual(["charts/appchart"], normalized_prefix)
        test_case.assertEqual(["charts/appchart", "charts/nested"], recursive_match)
        test_case.assertEqual(["charts/appchart", "charts/nested", "libs/common"], empty_filter)

    async def changed_components_filtered_by_component_file_globs(self) -> None:
        """Apply single-segment '*' and recursive '**' POSIX glob matching relative to components."""
        git = self.git(self.repo_with_component_file_changes().directory("/work/repo"))

        single_segment = await git.get_changed_components(
            base_ref="main",
            head_ref="globs",
            component_roots=["charts/*", "libs/*"],
            component_files=["templates/*.yaml"],
        )
        recursive = await git.get_changed_components(
            base_ref="main",
            head_ref="globs",
            component_roots=["charts/*", "libs/*"],
            component_files=["templates/**/*.yaml"],
        )
        multiple_patterns = await git.get_changed_components(
            base_ref="main",
            head_ref="globs",
            component_roots=["charts/*", "libs/*"],
            component_files=["templates/*.yaml", "README.md"],
        )

        test_case = TestCase()
        test_case.assertEqual(["charts/appchart"], single_segment)
        test_case.assertEqual(["charts/appchart", "charts/nested"], recursive)
        test_case.assertEqual(["charts/appchart", "libs/common"], multiple_patterns)

    async def component_files_preserves_shared_paths_override(self) -> None:
        """Return all discovered components when a shared path changes even with component_files set."""
        git = self.git(self.repo_with_component_file_changes().directory("/work/repo"))

        components = await git.get_changed_components(
            base_ref="main",
            head_ref="shared-only",
            component_roots=["charts/*", "libs/*"],
            shared_paths=["shared"],
            component_files=["Chart.yaml"],
        )

        TestCase().assertEqual(["charts/appchart", "charts/nested", "libs/common"], components)

    async def component_files_in_single_component_mode(self) -> None:
        """Evaluate component_files relative to repository root '.' when single_component=true."""
        git = self.git(self.repo_with_single_component_file_changes().directory("/work/repo"))

        root_match = await git.get_changed_components(
            base_ref="main",
            head_ref="root-chart",
            component_roots=["."],
            single_component=True,
            component_files=["Chart.yaml"],
        )
        root_non_match = await git.get_changed_components(
            base_ref="main",
            head_ref="root-readme",
            component_roots=["."],
            single_component=True,
            component_files=["Chart.yaml"],
        )
        nested_component_relative_does_not_match = await git.get_changed_components(
            base_ref="main",
            head_ref="nested-chart",
            component_roots=["charts/kelm"],
            single_component=True,
            component_files=["Chart.yaml"],
        )
        nested_root_relative_exact = await git.get_changed_components(
            base_ref="main",
            head_ref="nested-chart",
            component_roots=["charts/kelm"],
            single_component=True,
            component_files=["charts/kelm/Chart.yaml"],
        )
        nested_root_relative_glob = await git.get_changed_components(
            base_ref="main",
            head_ref="nested-chart",
            component_roots=["charts/kelm"],
            single_component=True,
            component_files=["**/Chart.yaml"],
        )
        nested_root_relative_non_match = await git.get_changed_components(
            base_ref="main",
            head_ref="nested-readme",
            component_roots=["charts/kelm"],
            single_component=True,
            component_files=["**/Chart.yaml"],
        )
        nested_multi_component_mode = await git.get_changed_components(
            base_ref="main",
            head_ref="nested-chart",
            component_roots=["charts/kelm"],
            single_component=False,
            component_files=["Chart.yaml"],
        )
        shared_override = await git.get_changed_components(
            base_ref="main",
            head_ref="shared-change",
            component_roots=["charts/kelm"],
            shared_paths=["shared"],
            single_component=True,
            component_files=["charts/kelm/Chart.yaml"],
        )

        test_case = TestCase()
        test_case.assertEqual(["."], root_match)
        test_case.assertEqual([], root_non_match)
        test_case.assertEqual([], nested_component_relative_does_not_match)
        test_case.assertEqual(["."], nested_root_relative_exact)
        test_case.assertEqual(["."], nested_root_relative_glob)
        test_case.assertEqual([], nested_root_relative_non_match)
        test_case.assertEqual(["charts/kelm"], nested_multi_component_mode)
        test_case.assertEqual(["."], shared_override)

    async def component_files_ignores_changed_file_equal_to_component(self) -> None:
        """Never treat a changed file whose path equals the component root as a file inside it."""
        git = self.git(self.repo_with_file_replaced_by_component_dir().directory("/work/repo"))

        components = await git.get_changed_components(
            base_ref="main",
            head_ref="feature",
            component_roots=["charts/*"],
            component_files=["charts/appchart", "Chart.yaml"],
        )

        TestCase().assertEqual([], components)

    async def invalid_component_files_patterns_fail(self) -> None:
        """Reject empty, whitespace, absolute, trailing-slash, dot, empty-segment, parent, and NUL patterns."""
        git = self.git(self.repo_with_component_file_changes().directory("/work/repo"))
        invalid_patterns = [
            "",
            "   ",
            "/Chart.yaml",
            "templates/",
            ".",
            "./.",
            "./",
            "templates//deployment.yaml",
            "..",
            "../Chart.yaml",
            "templates/../Chart.yaml",
            "Chart\0.yaml",
        ]

        test_case = TestCase()
        for invalid_pattern in invalid_patterns:
            with test_case.assertRaises(dagger.QueryError):
                await git.get_changed_components(
                    base_ref="main",
                    head_ref="mixed",
                    component_roots=["charts/*", "libs/*"],
                    component_files=[invalid_pattern],
                )
