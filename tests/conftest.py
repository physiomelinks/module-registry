import json
import shutil
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
FIXTURES = TESTS / "fixtures"
REPOS = FIXTURES / "repos"
RECORDED = TESTS / "data" / "physiome-modules-d3ef3cc1"


def repository(name, **extra):
    """A registry entry for the fixture repository lab/<name>."""
    return {"id": name, "github": f"lab/{name}", "ref": "main", "maintainer": "someone",
            "description": f"Fixture repository {name}.", "licence_note": "CC0-1.0"} | extra


@pytest.fixture
def make_registry(tmp_path):
    """Write a registry folder (repositories.json and profiles) and return its path."""
    def make(repositories, profiles):
        root = tmp_path / "registry"
        (root / "profiles").mkdir(parents=True)
        (root / "repositories.json").write_text(json.dumps({"repositories": repositories}))
        for profile in profiles:
            (root / "profiles" / f"{profile['id']}.json").write_text(json.dumps(profile))
        return root
    return make


@pytest.fixture
def repos(tmp_path):
    """A copy of the fixture repositories that a test may change."""
    root = tmp_path / "repos"
    shutil.copytree(REPOS, root)
    return root
