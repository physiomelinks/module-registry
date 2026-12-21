# Module registry

A list of repositories of physiome modules, and named profiles over them. GitHub Actions builds a static
**catalogue** from it every night and on every change, and publishes it on GitHub Pages:

    https://physiomelinks.github.io/module-registry/catalogue.json
    https://physiomelinks.github.io/module-registry/search-index.json

PhLynx reads the catalogue to list modules, load them at a fixed commit, and offer profiles. There is no server:
a repository is registered, or a profile added, by a reviewed pull request here.

## What is in it

| Path | What |
|---|---|
| `registry/repositories.json` | The registered repositories ([schema](schemas/repositories.schema.json)) |
| `registry/profiles/<id>.json` | One profile each ([schema](schemas/profile.schema.json)) |
| `schemas/` | JSON Schemas for the files above and for the catalogue and search index the build writes |
| `schemas/vendor/` | The manifest v2 schema from physiome-modules, at the commit in `PINNED.json` |
| `registry_build/` | The build (Python, standard library + `jsonschema` + `rdflib`) |

## The registry

A repository entry:

```json
{
  "id": "physiome-modules",
  "github": "physiomelinks/physiome-modules",
  "ref": "main",
  "manifest": "manifests/phlynx-manifest.json",
  "maintainer": "FinbarArgus",
  "description": "Physiome modules: CellML modules for circulation, heart, cells, control and respiration, each version tested and cited.",
  "licence_note": "Each module version names its own SPDX licence (CC0-1.0 or CC-BY-4.0); the repository's tooling is Apache-2.0."
}
```

- `id`: short slug, unique here. It prefixes the repository's module ids in the catalogue.
- `ref`: the branch or tag the catalogue follows. Each build resolves it to a commit, and every module in the
  catalogue names that commit, so what PhLynx loads doesn't change under it until the next build.
- `manifest`: the repository's manifest v2 (default `manifests/phlynx-manifest.json`). physiome-modules
  writes it with `python -m physiome_modules_testing.manifests`.

A profile:

```json
{
  "id": "electrophysiology",
  "name": "Electrophysiology",
  "description": "Cell models and ion channels, with the periodic current stimulus that drives them.",
  "include": [
    {"category": "cell/**"},
    {"category": "boundary_conditions", "module_type": "i_stim_*"}
  ],
  "exclude": []
}
```

A module is in a profile when an `include` rule matches it and no `exclude` rule does. A rule matches when every
matcher it names matches; `{}` matches everything. The matchers:

| Matcher | Matches | Example |
|---|---|---|
| `repository` | glob on the repository id | `physiome-modules` |
| `category` | path glob on the category: `*` within one level, `**` any number (`vessels/**` is `vessels` and below) | `vessels/**` |
| `module_type` | glob on the module type | `i_stim_*` |
| `id` | path glob on `<module_type>/<version>` | `arterial/*` |
| `keyword` | glob that one of the module's keywords matches | `sodium` |
| `annotation` | glob that one of its annotation term IRIs matches | `http://purl.obolibrary.org/obo/GO_*` |

The profiles now: `default` and `vitalworkshop` (vessels and the heart, what physiome-modules' `index.json` and
`vitalworkshop.json` list), `electrophysiology`, and `all`.

## The catalogue

`catalogue.json` ([schema](schemas/catalogue.schema.json)) has `schemaVersion: 1`, `generatedAt`, the
`repositories` (each with its resolved `commit` and its `templates`), the `modules`, and the `profiles`, each
with the ids of its modules, so a reader needs no rule engine. A module is its manifest entry with:

- `id` as `<repository>:<module_type>/<version>`, unique across repositories;
- `repository` and `commit`: fetch its `files` from that repository at that commit;
- `annotations`: the terms (`iri`, `label`) of its annotations file, when the manifest lists one (`files.annotations`,
  Turtle). A term is an IRI used as an object (not as an `rdf:type`) that the file doesn't describe; its label is
  its `rdfs:label` or `skos:prefLabel` in the file, or empty. Labels are not fetched from ontologies.

```json
{
  "id": "physiome-modules:arterial/pp",
  "category": "vessels/compartments",
  "module_type": "arterial",
  "version": "pp",
  "format": "cellml",
  "title": "",
  "description": "",
  "keywords": [],
  "licence": "CC0-1.0",
  "required_citations": ["safaei2016roadmap", "argus2026circulatory"],
  "default_parameterisation": "default",
  "files": {
    "config": "modules/vessels/compartments/arterial/versions/pp/arterial_pp_modules_config.json",
    "cellml": "modules/vessels/compartments/arterial/versions/pp/arterial_pp_modules.cellml",
    "units": "modules/vessels/compartments/arterial/versions/pp/arterial_pp_units.cellml"
  },
  "repository": "physiome-modules",
  "commit": "d3ef3cc14dcbb13ed06502fd503e3b152eb1f647",
  "annotations": []
}
```

`search-index.json` ([schema](schemas/search-index.schema.json)) maps each lower-case token (two characters or
more) of a module's id, title, description, keywords, category, citation keys and annotation labels to the ids
of the modules that have it.

The build fails, naming the repository and commit, when a ref can't be resolved, a manifest is missing, isn't
JSON or doesn't match the manifest v2 schema, an id is listed twice, an annotations file is missing or isn't
Turtle, or a profile matches no module.

## Building and testing

    python -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python -m registry_build --out dist       # reads GitHub; set GITHUB_TOKEN for a higher rate limit
    .venv/bin/pytest                                    # offline: fixture repositories and a recorded copy
    .venv/bin/pytest -m network                         # reads GitHub

`python -m registry_build --local DIR` reads repositories from `DIR/<owner>/<repo>/` (with a `COMMIT` file)
instead of GitHub.

The offline tests use fixture repositories in `tests/fixtures/repos/` and a recorded copy of physiome-modules'
manifests in `tests/data/` (checked against GitHub by the network tests): `default` and `vitalworkshop` must
pick exactly the versions `index.json` and `vitalworkshop.json` list.

CI (`.github/workflows/`): every pull request runs both test sets and builds the catalogue, without
deploying. Pushes to `main`, a nightly run and a manual run build it and publish `dist/` to Pages.

When physiome-modules changes the manifest schema, `test_vendored_schema_is_current` fails: copy the new
schema into `schemas/vendor/`, update `PINNED.json`, and re-record `tests/data/` at that commit.

## Licence

The build code is Apache-2.0 (`LICENSE`). Each module's licence is in its catalogue entry.
