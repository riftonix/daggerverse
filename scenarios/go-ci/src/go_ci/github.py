"""Prepare JReleaser configuration for Go binaries."""

import json

from dagger import File, dag

from go_ci.release import ReleaseVersion


def release_config(repository: str, version: ReleaseVersion, branch: str, filenames: list[str]) -> File:
    """Publish just the prebuilt executables and their shared checksum list."""
    owner, name = repository.split("/", 1)
    github = {
        "owner": owner,
        "name": name,
        "branch": branch,
        "branchPush": branch,
        "tagName": version.git_tag,
        "skipTag": True,
        "makeLatest": "legacy",
        "draft": False,
        "overwrite": False,
        "update": {"enabled": True, "sections": ["ASSETS"]},
        "changelog": {"enabled": False},
        "releaseNotes": {"enabled": False},
        "milestone": {"close": False},
        "issues": {"enabled": False},
    }
    config = {
        # A SemVer ending in -SNAPSHOT still belongs to the exact Git tag supplied by go-ci.
        "project": {"name": name, "version": version.image_tag, "snapshot": {"pattern": "(?!)"}},
        "release": {"github": github},
        "files": {"artifacts": [{"path": f"/release-assets/{filename}"} for filename in filenames]},
    }
    return dag.directory().with_new_file("jreleaser.json", json.dumps(config)).file("jreleaser.json")
