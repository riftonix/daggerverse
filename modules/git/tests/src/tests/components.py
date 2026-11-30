from unittest import TestCase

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
