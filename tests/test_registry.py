"""The real registry, against a recorded copy of physiome-modules' manifests at commit d3ef3cc1."""

import json
import shutil

import pytest

from conftest import RECORDED
from registry_build.build import ROOT, build_catalogue, load_registry, schema_errors
from registry_build.sources import LocalSource

COMMIT = "d3ef3cc14dcbb13ed06502fd503e3b152eb1f647"


@pytest.fixture(scope="module")
def catalogue(tmp_path_factory):
    repositories, profiles = load_registry(ROOT / "registry")
    root = tmp_path_factory.mktemp("repos")
    repo = root / "physiomelinks/physiome-modules"
    (repo / "manifests").mkdir(parents=True)
    (repo / "COMMIT").write_text(COMMIT)
    shutil.copyfile(RECORDED / "phlynx-manifest.json", repo / "manifests/phlynx-manifest.json")
    return build_catalogue(repositories, profiles, LocalSource(root))


def profile(catalogue, name):
    ids = next(p["modules"] for p in catalogue["profiles"] if p["id"] == name)
    by_id = {m["id"]: m for m in catalogue["modules"]}
    return [by_id[i] for i in ids]


def recorded_configs(name):
    return {e["path"] for e in json.loads((RECORDED / name).read_text())["collections"]["configs"]}


def test_profiles_in_the_registry(catalogue):
    assert [p["id"] for p in catalogue["profiles"]] == ["all", "default", "electrophysiology", "vitalworkshop"]
    assert schema_errors(catalogue, "catalogue.schema.json") == []


def test_all_is_everything(catalogue):
    assert len(profile(catalogue, "all")) == len(catalogue["modules"]) == 369


@pytest.mark.parametrize("name, listing", [("default", "index.json"), ("vitalworkshop", "vitalworkshop.json")])
def test_profile_matches_the_listing_it_replaces(catalogue, name, listing):
    assert {m["files"]["config"] for m in profile(catalogue, name)} == recorded_configs(listing)


def test_electrophysiology(catalogue):
    modules = profile(catalogue, "electrophysiology")
    assert {m["category"] for m in modules} == {"cell", "cell/ion_channels", "boundary_conditions"}
    assert {m["module_type"] for m in modules if m["category"] == "boundary_conditions"} == {"i_stim_periodic"}
    assert len(modules) == 102
