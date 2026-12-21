import pytest

from registry_build.rules import in_profile, path_glob, resolve, rule_matches


@pytest.mark.parametrize("pattern, value, expected", [
    ("vessels/**", "vessels", True),
    ("vessels/**", "vessels/compartments", True),
    ("vessels/**", "vessels/a/b", True),
    ("vessels/**", "vesselsX", False),
    ("vessels/**", "heart", False),
    ("vessels/*", "vessels", False),
    ("vessels/*", "vessels/compartments", True),
    ("vessels/*", "vessels/a/b", False),
    ("heart", "heart", True),
    ("heart", "heart/valve", False),
    ("**/ion_channels", "cell/ion_channels", True),
    ("**", "anything/at/all", True),
    ("i_Na/*", "i_Na/hh_v01", True),
    ("i_Na/*", "i_NaK/hh_v01", False),
])
def test_path_glob(pattern, value, expected):
    assert path_glob(pattern, value) is expected


MODULE = {
    "id": "lab:i_Na/hh_v01", "repository": "lab", "category": "cell/ion_channels", "module_type": "i_Na",
    "version": "hh_v01", "keywords": ["sodium", "channel"],
    "annotations": [{"iri": "http://purl.obolibrary.org/obo/GO_0005248", "label": ""}],
}


@pytest.mark.parametrize("rule, expected", [
    ({}, True),
    ({"repository": "lab"}, True),
    ({"repository": "other"}, False),
    ({"repository": "la*"}, True),
    ({"category": "cell/**"}, True),
    ({"category": "cell"}, False),
    ({"module_type": "i_Na"}, True),
    ({"module_type": "i_*"}, True),
    ({"module_type": "i_K"}, False),
    ({"id": "i_Na/hh_v01"}, True),
    ({"id": "i_Na/*"}, True),
    ({"id": "i_Na/other"}, False),
    ({"keyword": "sodium"}, True),
    ({"keyword": "chan*"}, True),
    ({"keyword": "potassium"}, False),
    ({"annotation": "http://purl.obolibrary.org/obo/GO_0005248"}, True),
    ({"annotation": "http://purl.obolibrary.org/obo/GO_*"}, True),
    ({"annotation": "https://identifiers.org/*"}, False),
    ({"category": "cell/**", "module_type": "i_Na"}, True),
    ({"category": "cell/**", "module_type": "i_K"}, False),
])
def test_each_matcher(rule, expected):
    assert rule_matches(rule, MODULE) is expected


def test_keyword_and_annotation_need_one_hit():
    bare = MODULE | {"keywords": [], "annotations": []}
    assert not rule_matches({"keyword": "*"}, bare)
    assert not rule_matches({"annotation": "*"}, bare)


def test_include_and_exclude():
    modules = [
        MODULE,
        MODULE | {"id": "lab:i_K/v1", "module_type": "i_K", "version": "v1"},
        MODULE | {"id": "lab:arterial/v1", "module_type": "arterial", "version": "v1", "category": "vessels/compartments"},
    ]
    profile = {"include": [{"category": "cell/**"}, {"module_type": "arterial"}], "exclude": [{"module_type": "i_K"}]}
    assert resolve(profile, modules) == ["lab:i_Na/hh_v01", "lab:arterial/v1"]
    assert not in_profile({"include": [{"module_type": "i_Na"}], "exclude": [{}]}, MODULE)
    assert in_profile({"include": [{"module_type": "i_Na"}]}, MODULE)
