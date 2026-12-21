import json

import pytest

from conftest import REPOS, repository
from registry_build.build import BuildError, build_catalogue, build_search_index, load_registry, schema_errors, write
from registry_build.sources import LocalSource

ALL = {"id": "all", "name": "All", "description": "Everything.", "include": [{}]}


def build(repositories, profiles=(ALL,), root=REPOS):
    return build_catalogue(repositories, list(profiles), LocalSource(root))


def test_valid_repository():
    catalogue = build([repository("alpha")])
    assert schema_errors(catalogue, "catalogue.schema.json") == []
    [repo] = catalogue["repositories"]
    assert repo["commit"] == "a" * 40
    assert repo["manifest"] == "manifests/phlynx-manifest.json"
    assert repo["templates"] == ["manifests/template_modules.cellml"]
    ids = [m["id"] for m in catalogue["modules"]]
    assert ids == ["alpha:arterial/simple_v01", "alpha:chamber/elastance_v01", "alpha:i_Na/hh_v01", "alpha:i_stim_periodic/v01"]
    artery = catalogue["modules"][0]
    assert artery["repository"] == "alpha" and artery["commit"] == "a" * 40
    assert artery["files"]["cellml"].endswith("arterial_simple_v01_modules.cellml")
    assert artery["annotations"] == []
    assert catalogue["profiles"] == [{"id": "all", "name": "All", "description": "Everything.", "modules": ids}]


def test_annotations_file_gives_terms_with_labels():
    catalogue = build([repository("alpha")])
    i_na = next(m for m in catalogue["modules"] if m["module_type"] == "i_Na")
    assert i_na["annotations"] == [
        {"iri": "http://purl.obolibrary.org/obo/GO_0005248", "label": "voltage-gated sodium channel activity"},
        {"iri": "https://identifiers.org/uniprot/P35499", "label": ""},
    ]


def test_profile_on_annotation():
    profile = {"id": "go", "name": "GO", "description": "d", "include": [{"annotation": "http://purl.obolibrary.org/obo/GO_*"}]}
    catalogue = build([repository("alpha")], [profile])
    assert catalogue["profiles"][0]["modules"] == ["alpha:i_Na/hh_v01"]


def test_same_module_in_two_repositories_keeps_both():
    catalogue = build([repository("alpha"), repository("beta")])
    arteries = [m for m in catalogue["modules"] if m["module_type"] == "arterial"]
    assert [(m["id"], m["commit"][0], m["title"]) for m in arteries] == [
        ("alpha:arterial/simple_v01", "a", "Simple artery"),
        ("beta:arterial/simple_v01", "b", "Beta's artery"),
    ]
    assert len({m["id"] for m in catalogue["modules"]}) == len(catalogue["modules"])


def test_invalid_manifest_fails_the_build():
    with pytest.raises(BuildError) as error:
        build([repository("invalid")])
    message = str(error.value)
    assert "invalid (lab/invalid@main, ccccccc)" in message
    assert "does not match the manifest v2 schema" in message
    assert "'title' is a required property" in message


def test_missing_manifest_fails_the_build():
    with pytest.raises(BuildError, match=r"missing \(lab/missing@main, ddddddd\): no manifest at manifests/phlynx-manifest.json"):
        build([repository("missing")])


def test_manifest_path_is_configurable():
    with pytest.raises(BuildError, match="no manifest at other.json"):
        build([repository("alpha", manifest="other.json")])


def test_unknown_repository_fails_the_build():
    with pytest.raises(BuildError, match=r"nowhere \(lab/nowhere@main\): cannot resolve"):
        build([repository("nowhere")])


def test_broken_annotations_fail_the_build():
    with pytest.raises(BuildError, match="broken.ttl is not valid Turtle"):
        build([repository("badttl")])


def test_missing_annotations_file_fails_the_build(repos):
    (repos / "lab/alpha/modules/cell/ion_channels/i_Na/versions/hh_v01/i_Na_hh_v01_annotations.ttl").unlink()
    with pytest.raises(BuildError, match="i_Na/hh_v01: no annotations file at"):
        build([repository("alpha")], root=repos)


def test_duplicate_module_in_a_manifest_fails_the_build(repos):
    path = repos / "lab/beta/manifests/phlynx-manifest.json"
    manifest = json.loads(path.read_text())
    manifest["modules"] *= 2
    path.write_text(json.dumps(manifest))
    with pytest.raises(BuildError, match="arterial/simple_v01 is listed more than once"):
        build([repository("beta")], root=repos)


def test_every_broken_repository_is_reported():
    with pytest.raises(BuildError) as error:
        build([repository("alpha"), repository("invalid"), repository("missing")])
    assert "invalid (" in str(error.value) and "missing (" in str(error.value)


def test_profile_that_matches_nothing_fails_the_build():
    empty = {"id": "empty", "name": "E", "description": "d", "include": [{"category": "nothing/**"}]}
    with pytest.raises(BuildError, match=r"profiles/empty.json matches no module"):
        build([repository("alpha")], [ALL, empty])


def test_registry_checks(make_registry):
    good = make_registry([repository("alpha")], [ALL])
    repositories, profiles = load_registry(good)
    assert [r["id"] for r in repositories] == ["alpha"] and [p["id"] for p in profiles] == ["all"]


@pytest.mark.parametrize("repositories, profiles, message", [
    ([repository("alpha"), repository("alpha")], [ALL], "repository id 'alpha' is used more than once"),
    ([repository("alpha", github="no slash")], [ALL], "repositories.json: repositories/0/github"),
    ([{"id": "alpha", "github": "lab/alpha", "ref": "main"}], [ALL], "'maintainer' is a required property"),
    ([repository("alpha")], [ALL | {"include": [{"folder": "x"}]}], "profiles/all.json: include/0"),
    ([repository("alpha")], [ALL | {"include": []}], "profiles/all.json: include"),
])
def test_registry_errors(make_registry, repositories, profiles, message):
    with pytest.raises(BuildError, match=message):
        load_registry(make_registry(repositories, profiles))


def test_profile_id_must_match_file_name(make_registry):
    root = make_registry([repository("alpha")], [ALL])
    (root / "profiles" / "all.json").rename(root / "profiles" / "every.json")
    with pytest.raises(BuildError, match="profiles/every.json: id 'all' differs from the file name"):
        load_registry(root)


def test_search_index():
    index = build_search_index(build([repository("alpha"), repository("beta")]))
    tokens = index["tokens"]
    assert tokens["sodium"] == ["alpha:i_Na/hh_v01"]          # keyword, title and annotation label
    assert tokens["voltage"] == ["alpha:i_Na/hh_v01"]         # annotation label only
    assert tokens["hodgkin1952quantitative"] == ["alpha:i_Na/hh_v01"]
    assert tokens["windkessel"] == ["alpha:arterial/simple_v01"]
    assert tokens["arterial"] == ["alpha:arterial/simple_v01", "beta:arterial/simple_v01"]
    assert tokens["compartments"] == ["alpha:arterial/simple_v01", "beta:arterial/simple_v01"]
    assert "a" not in tokens


def test_write(tmp_path):
    catalogue = build([repository("alpha")])
    write(catalogue, tmp_path / "dist")
    written = json.loads((tmp_path / "dist/catalogue.json").read_text())
    assert written == catalogue
    search = json.loads((tmp_path / "dist/search-index.json").read_text())
    assert schema_errors(search, "search-index.schema.json") == []
    assert {p.name for p in (tmp_path / "dist/schemas").iterdir()} == {
        "catalogue.schema.json", "profile.schema.json", "repositories.schema.json", "search-index.schema.json"}
    assert "4 module versions" in (tmp_path / "dist/index.html").read_text()
