from collections.abc import Callable

import dagger
from dagger import dag

# renovate: datasource=docker depName=alpine/git
DEFAULT_FIXTURE_IMAGE_TAG = "v2.56.1"


class SyntheticGitRepos:
    """Synthetic Git repository fixtures shared by Git module tests."""

    def __init__(self, git: Callable[..., dagger.Git], fixture_image: str) -> None:
        self.git = git
        self.fixture_image = fixture_image

    def repo_with_local_tag(self) -> dagger.Directory:
        """Return a git repo with a local tag."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["git", "tag", "v1.0.0"])
            .directory("/work/repo")
        )

    def repo_on_main_branch(self) -> dagger.Directory:
        """Return a git repo with HEAD attached to the main branch."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .directory("/work/repo")
        )

    def repo_with_detached_head(self) -> dagger.Directory:
        """Return a git repo with HEAD detached at the current commit."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["git", "checkout", "--detach", "HEAD"])
            .directory("/work/repo")
        )

    def repo_with_default_branch_remote(self) -> dagger.Directory:
        """Return a git repo with a local bare origin whose default branch is main."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                ["sh", "-c", "printf 'feature\\n' > feature.txt && git add feature.txt && git commit -m feature"]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["mkdir", "-p", ".remote"])
            .with_exec(["git", "clone", "--bare", ".", ".remote/origin.git"])
            .with_exec(["git", "remote", "add", "origin", ".remote/origin.git"])
            .directory("/work/repo")
        )

    def repo_with_dirty_worktree(self) -> dagger.Directory:
        """Return a git repo with modified tracked and untracked files."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["sh", "-c", "printf 'dirty\\n' > README.md && printf 'new\\n' > untracked.txt"])
            .directory("/work/repo")
        )

    def repo_with_file_versions_at_refs(self) -> dagger.Directory:
        """Return a git repo with different file contents on HEAD and a tag."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                ["sh", "-c", "printf 'old contents\\n' > version.txt && git add version.txt && git commit -m old"]
            )
            .with_exec(["git", "tag", "old-version"])
            .with_exec(
                ["sh", "-c", "printf 'head contents\\n' > version.txt && git add version.txt && git commit -m head"]
            )
            .directory("/work/repo")
        )

    def repo_with_version_tags(self) -> dagger.Directory:
        """Return a git repo with tags that sort differently by version and refname."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["git", "tag", "v1.0.0"])
            .with_exec(["git", "tag", "v1.10.0"])
            .with_exec(["git", "tag", "v1.2.0"])
            .with_exec(["git", "tag", "v2.0.0-rc.1"])
            .with_exec(["git", "tag", "v2.0.0"])
            .with_exec(["git", "tag", "3.0.0-rc.1"])
            .with_exec(["git", "tag", "3.0.0"])
            .with_exec(["git", "tag", "release-2024.2"])
            .with_exec(["git", "tag", "release-2024.10"])
            .with_exec(["git", "tag", "modules/helm/v1.1.1"])
            .with_exec(["git", "tag", "modules/helm/v1.10.0"])
            .with_exec(["git", "tag", "modules/helm/v2.0.0-rc.1"])
            .with_exec(["git", "tag", "modules/helm/v2.0.0"])
            .with_exec(["git", "tag", "modules/plain/1.1.1"])
            .with_exec(["git", "tag", "modules/plain/1.10.0"])
            .with_exec(["git", "tag", "modules/git/v3.0.0"])
            .with_exec(["git", "tag", "service/v2.0.0"])
            .directory("/work/repo")
        )

    def repo_with_tags_on_multiple_refs(self) -> dagger.Directory:
        """Return a git repo with tags pointing at HEAD and a non-HEAD ref."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["git", "tag", "v1.0.0"])
            .with_exec(["git", "tag", "first"])
            .with_exec(["sh", "-c", "printf 'head\\n' > HEAD.md && git add HEAD.md && git commit -m head"])
            .with_exec(["git", "tag", "v2.0.0"])
            .with_exec(["git", "tag", "head"])
            .directory("/work/repo")
        )

    def repo_with_remote_tag(self) -> dagger.Directory:
        """Return a git repo whose local bare remote contains a tag missing locally."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["git", "tag", "v1.0.0"])
            .with_exec(["mkdir", "-p", ".remote"])
            .with_exec(["git", "clone", "--bare", ".", ".remote/origin.git"])
            .with_exec(["git", "tag", "-d", "v1.0.0"])
            .with_exec(["git", "remote", "add", "origin", ".remote/origin.git"])
            .directory("/work/repo")
        )

    def repo_with_missing_remote_branch(self) -> dagger.Directory:
        """Return a git repo whose local bare remote contains a missing branch."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                ["sh", "-c", "printf 'feature\\n' > feature.txt && git add feature.txt && git commit -m feature"]
            )
            .with_exec(["mkdir", "-p", ".remote"])
            .with_exec(["git", "clone", "--bare", ".", ".remote/origin.git"])
            .with_exec(["git", "checkout", "main"])
            .with_exec(["git", "branch", "-D", "feature"])
            .with_exec(["git", "remote", "add", "origin", ".remote/origin.git"])
            .directory("/work/repo")
        )

    def shallow_repo_with_remote_history(self) -> dagger.Directory:
        """Return a shallow clone with a local bare remote that has full history."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/source")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'one\\n' > history.txt && git add . && git commit -m one"])
            .with_exec(["sh", "-c", "printf 'two\\n' > history.txt && git add . && git commit -m two"])
            .with_exec(["sh", "-c", "printf 'three\\n' > history.txt && git add . && git commit -m three"])
            .with_workdir("/work")
            .with_exec(["git", "clone", "--bare", "/work/source", "/work/origin.git"])
            .with_exec(["git", "clone", "--depth", "1", "file:///work/origin.git", "/work/repo"])
            .with_exec(["mkdir", "-p", "/work/repo/.remote"])
            .with_exec(["cp", "-a", "/work/origin.git", "/work/repo/.remote/origin.git"])
            .with_workdir("/work/repo")
            .with_exec(["git", "remote", "set-url", "origin", ".remote/origin.git"])
            .directory("/work/repo")
        )

    def repo_with_diverged_branches(self) -> dagger.Container:
        """Return a git repo with base and feature branches diverged from one commit."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(["sh", "-c", "printf 'initial\\n' > README.md && git add README.md && git commit -m initial"])
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                ["sh", "-c", "printf 'feature\\n' > feature.txt && git add feature.txt && git commit -m feature"]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["sh", "-c", "printf 'main\\n' > main.txt && git add main.txt && git commit -m main"])
        )

    def repo_with_diff_statuses(self) -> dagger.Container:
        """Return a git repo with practical diff status coverage."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p services/api && "
                        "printf 'copy source\\n' > copy-source.txt && "
                        "printf 'before\\n' > modified.txt && "
                        "printf 'rename me\\n' > renamed-from.txt && "
                        "printf 'regular file\\n' > type-change && "
                        "git add . && git commit -m initial"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "printf 'added\\n' > added.txt && "
                        "cp copy-source.txt copied.txt && "
                        "printf 'after\\n' > modified.txt && "
                        "git mv renamed-from.txt renamed.txt && "
                        "rm type-change && ln -s copy-source.txt type-change && "
                        "printf 'handler\\n' > services/api/handler.py && "
                        "mkdir -p services/api/internal/jobs && "
                        "printf 'worker\\n' > services/api/internal/jobs/worker.py && "
                        "git add . && git commit -m feature"
                    ),
                ]
            )
        )

    def repo_with_pull_request_branch(self) -> dagger.Container:
        """Return a git repo shaped like a pull request branch from an older base."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p services/api docs && "
                        "printf 'base\\n' > services/api/app.py && "
                        "printf 'base\\n' > docs/guide.md && "
                        "git add . && git commit -m base"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "printf 'feature\\n' > services/api/app.py && "
                        "printf 'feature\\n' > services/api/feature.py && "
                        "git add . && git commit -m feature"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'main\\n' > docs/main-only.md && git add . && git commit -m main",
                ]
            )
            .with_exec(["git", "checkout", "feature"])
        )

    def repo_with_monorepo_pull_request_branch(self) -> dagger.Container:
        """Return a monorepo-shaped pull request branch with base branch drift."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p services/api services/web packages/shared docs && "
                        "printf 'base\\n' > services/api/app.py && "
                        "printf 'base\\n' > services/web/app.py && "
                        "printf 'base\\n' > packages/shared/lib.py && "
                        "printf 'base\\n' > docs/guide.md && "
                        "git add . && git commit -m base"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "printf 'feature\\n' > services/api/app.py && "
                        "mkdir -p services/api/internal/jobs && "
                        "printf 'feature\\n' > services/api/internal/jobs/worker.py && "
                        "printf 'feature\\n' > services/web/ui.py && "
                        "printf 'feature\\n' > packages/shared/new.py && "
                        "git add . && git commit -m feature"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'main\\n' > docs/main-only.md && git add . && git commit -m main",
                ]
            )
            .with_exec(["git", "checkout", "feature"])
        )

    def repo_with_components(self) -> dagger.Container:
        """Return a monorepo with explicit and pattern-discovered components."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p services/api services/web packages/shared docs "
                        "environments/dev/apps/api environments/prod/apps/api && "
                        "printf 'api\\n' > services/api/app.py && "
                        "printf 'web\\n' > services/web/app.py && "
                        "printf 'shared\\n' > packages/shared/lib.py && "
                        "printf 'docs\\n' > docs/readme.md && "
                        "printf 'dev\\n' > environments/dev/apps/api/config.yaml && "
                        "printf 'prod\\n' > environments/prod/apps/api/config.yaml && "
                        "git add . && git commit -m components"
                    ),
                ]
            )
        )

    def repo_with_changed_components(self) -> dagger.Container:
        """Return a monorepo with changed and unchanged component roots."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p services/api services/web packages/shared docs && "
                        "printf 'api\\n' > services/api/app.py && "
                        "printf 'web\\n' > services/web/app.py && "
                        "printf 'move me\\n' > services/web/old.py && "
                        "printf 'shared\\n' > packages/shared/lib.py && "
                        "printf 'remove me\\n' > packages/shared/old.py && "
                        "printf 'docs\\n' > docs/readme.md && "
                        "git add . && git commit -m base"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "printf 'api feature\\n' > services/api/app.py && "
                        "printf 'shared feature\\n' > packages/shared/lib.py && "
                        "printf 'docs feature\\n' > docs/readme.md && "
                        "git add . && git commit -m feature"
                    ),
                ]
            )
        )

    def repo_with_shared_path_change(self) -> dagger.Container:
        """Return a monorepo where only a shared path changed."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p services/api services/web packages/shared shared && "
                        "printf 'api\\n' > services/api/app.py && "
                        "printf 'web\\n' > services/web/app.py && "
                        "printf 'shared package\\n' > packages/shared/lib.py && "
                        "printf 'shared config\\n' > shared/config.yaml && "
                        "git add . && git commit -m base"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'shared config feature\\n' > shared/config.yaml && git add . && git commit -m feature",
                ]
            )
        )

    def repo_with_single_component_changes(self) -> dagger.Container:
        """Return a single-component repo with matching and non-matching changed paths."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p src docs && "
                        "printf 'app\\n' > src/app.py && "
                        "printf 'docs\\n' > docs/readme.md && "
                        "git add . && git commit -m base"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'feature\\n' > src/app.py && git add . && git commit -m feature",
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["git", "checkout", "-b", "docs-only"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'docs feature\\n' > docs/readme.md && git add . && git commit -m docs",
                ]
            )
        )

    def repo_with_component_file_changes(self) -> dagger.Container:
        """Return a monorepo with mixed component file changes, nested globs, and shared paths."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p charts/appchart/templates charts/nested/sub charts/nested/templates/sub "
                        "libs/common shared && "
                        "printf 'version: 1.0.0\\n' > charts/appchart/Chart.yaml && "
                        "printf 'appchart\\n' > charts/appchart/README.md && "
                        "printf 'kind: Deployment\\n' > charts/appchart/templates/deployment.yaml && "
                        "printf 'version: 1.0.0\\n' > charts/nested/Chart.yaml && "
                        "printf 'version: 1.0.0\\n' > charts/nested/sub/Chart.yaml && "
                        "printf 'kind: Deployment\\n' > charts/nested/templates/sub/deployment.yaml && "
                        "printf 'version: 1.0.0\\n' > libs/common/Chart.yaml && "
                        "printf 'common\\n' > libs/common/README.md && "
                        "printf 'shared: 1\\n' > shared/config.yaml && "
                        "git add . && git commit -m base"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "-b", "mixed"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "printf 'version: 1.1.0\\n' > charts/appchart/Chart.yaml && "
                        "printf 'version: 1.1.0\\n' > charts/nested/sub/Chart.yaml && "
                        "printf 'common updated\\n' > libs/common/README.md && "
                        "git add . && git commit -m mixed"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["git", "checkout", "-b", "globs"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "printf 'kind: Deployment\\n# changed\\n' > charts/appchart/templates/deployment.yaml && "
                        "printf 'kind: Deployment\\n# changed\\n' > charts/nested/templates/sub/deployment.yaml && "
                        "printf 'common glob\\n' > libs/common/README.md && "
                        "git add . && git commit -m globs"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["git", "checkout", "-b", "shared-only"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'shared: 2\\n' > shared/config.yaml && git add . && git commit -m shared",
                ]
            )
        )

    def repo_with_single_component_file_changes(self) -> dagger.Container:
        """Return a repo for testing single_component=true with root-relative component_files."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "mkdir -p charts/kelm shared && "
                        "printf 'version: 1.0.0\\n' > Chart.yaml && "
                        "printf 'root\\n' > README.md && "
                        "printf 'version: 1.0.0\\n' > charts/kelm/Chart.yaml && "
                        "printf 'kelm\\n' > charts/kelm/README.md && "
                        "printf 'shared: 1\\n' > shared/config.yaml && "
                        "git add . && git commit -m base"
                    ),
                ]
            )
            .with_exec(["git", "checkout", "-b", "root-chart"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'version: 1.1.0\\n' > Chart.yaml && git add . && git commit -m root-chart",
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["git", "checkout", "-b", "root-readme"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'root updated\\n' > README.md && git add . && git commit -m root-readme",
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["git", "checkout", "-b", "nested-chart"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'version: 1.1.0\\n' > charts/kelm/Chart.yaml && git add . && git commit -m nested-chart",
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["git", "checkout", "-b", "nested-readme"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'kelm updated\\n' > charts/kelm/README.md && git add . && git commit -m nested-readme",
                ]
            )
            .with_exec(["git", "checkout", "main"])
            .with_exec(["git", "checkout", "-b", "shared-change"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "printf 'shared: 2\\n' > shared/config.yaml && git add . && git commit -m shared-change",
                ]
            )
        )

    def repo_with_file_replaced_by_component_dir(self) -> dagger.Container:
        """Return a repo where a file at a component path is replaced by a directory."""
        return (
            dag.container()
            .from_(self.fixture_image)
            .with_workdir("/work/repo")
            .with_exec(["git", "init", "--initial-branch", "main", "."])
            .with_exec(["git", "config", "user.name", "Dagger Test"])
            .with_exec(["git", "config", "user.email", "dagger-test@example.local"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    "mkdir -p charts && printf 'placeholder\\n' > charts/appchart && git add . && git commit -m base",
                ]
            )
            .with_exec(["git", "checkout", "-b", "feature"])
            .with_exec(
                [
                    "sh",
                    "-c",
                    (
                        "git rm charts/appchart && "
                        "mkdir -p charts/appchart && "
                        "printf 'readme\\n' > charts/appchart/README.md && "
                        "git add . && git commit -m feature"
                    ),
                ]
            )
        )
