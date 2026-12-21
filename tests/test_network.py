"""Tests that read GitHub: run with pytest -m network (CI does)."""

import json

import pytest

from conftest import RECORDED
from registry_build.build import ROOT, SCHEMAS, build_catalogue, load_registry
from registry_build.sources import GitHubSource

pytestmark = pytest.mark.network
PINNED = json.loads((SCHEMAS / "vendor/PINNED.json").read_text())


def test_vendored_schema_matches_its_source():
    source = GitHubSource()
    upstream = source.read(PINNED["github"], PINNED["commit"], PINNED["path"])
    assert json.loads(upstream) == json.loads((SCHEMAS / "vendor" / PINNED["file"]).read_text())


def test_vendored_schema_is_current():
    """Fails when physiome-modules changes the manifest schema on main: vendor the new one and update PINNED.json."""
    source = GitHubSource()
    head = source.resolve(PINNED["github"], "main")
    upstream = source.read(PINNED["github"], head, PINNED["path"])
    assert json.loads(upstream) == json.loads((SCHEMAS / "vendor" / PINNED["file"]).read_text())


@pytest.mark.parametrize("name", ["phlynx-manifest.json", "index.json", "vitalworkshop.json"])
def test_recorded_copies_match_the_pinned_commit(name):
    upstream = GitHubSource().read("physiomelinks/physiome-modules", PINNED["commit"], f"manifests/{name}")
    assert json.loads(upstream) == json.loads((RECORDED / name).read_text())


def test_real_catalogue_builds():
    repositories, profiles = load_registry(ROOT / "registry")
    catalogue = build_catalogue(repositories, profiles, GitHubSource())
    assert all(len(p["modules"]) for p in catalogue["profiles"])
    assert len(catalogue["modules"]) > 300
