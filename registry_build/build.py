"""Build the catalogue from the registry: resolve each repository, read its manifest, apply the profiles."""

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

from . import annotations, rules

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schemas"
DEFAULT_MANIFEST = "manifests/phlynx-manifest.json"


class BuildError(Exception):
    """The registry or a repository is broken; the message lists every problem found."""


def load_schema(name):
    return json.loads((SCHEMAS / name).read_text())


def schema_errors(instance, schema_name):
    validator = Draft202012Validator(load_schema(schema_name))
    return [
        f"{'/'.join(str(p) for p in error.absolute_path) or '(top)'}: {error.message}"
        for error in sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))
    ]


def load_registry(registry_dir):
    """repositories.json and the profiles, checked against their schemas. Raises BuildError."""
    registry_dir = Path(registry_dir)
    problems = []
    repositories = json.loads((registry_dir / "repositories.json").read_text())
    problems += [f"repositories.json: {e}" for e in schema_errors(repositories, "repositories.schema.json")]
    ids = [r.get("id") for r in repositories.get("repositories", [])]
    problems += [f"repositories.json: repository id {i!r} is used more than once" for i in sorted({i for i in ids if ids.count(i) > 1})]

    profiles = []
    for file in sorted((registry_dir / "profiles").glob("*.json")):
        profile = json.loads(file.read_text())
        errors = schema_errors(profile, "profile.schema.json")
        problems += [f"profiles/{file.name}: {e}" for e in errors]
        if not errors and profile["id"] != file.stem:
            problems.append(f"profiles/{file.name}: id {profile['id']!r} differs from the file name")
        profiles.append(profile)
    if problems:
        raise BuildError("\n".join(problems))
    return repositories["repositories"], profiles


def read_repository(repository, source):
    """The repository's catalogue entry and modules at its resolved commit. Raises BuildError."""
    github, ref = repository["github"], repository["ref"]
    manifest_path = repository.get("manifest", DEFAULT_MANIFEST)
    where = f"{repository['id']} ({github}@{ref}"
    try:
        commit = source.resolve(github, ref)
    except LookupError as error:
        raise BuildError(f"{where}): {error}") from error
    where += f", {commit[:7]})"

    raw = source.read(github, commit, manifest_path)
    if raw is None:
        raise BuildError(f"{where}: no manifest at {manifest_path}")
    try:
        manifest = json.loads(raw)
    except ValueError as error:
        raise BuildError(f"{where}: {manifest_path} is not JSON: {error}") from error
    errors = schema_errors(manifest, "vendor/phlynx_manifest.schema.json")
    if errors:
        raise BuildError(f"{where}: {manifest_path} does not match the manifest v2 schema:\n  " + "\n  ".join(errors[:20]))

    problems, modules, seen = [], [], set()
    for entry in manifest["modules"]:
        if entry["id"] in seen:
            problems.append(f"{where}: module id {entry['id']} is listed more than once")
        seen.add(entry["id"])
        terms = []
        path = entry["files"].get("annotations")
        if path:
            turtle = source.read(github, commit, path)
            if turtle is None:
                problems.append(f"{where}: {entry['id']}: no annotations file at {path}")
            else:
                try:
                    terms = annotations.terms(turtle, f"https://github.com/{github}/blob/{commit}/{path}")
                except Exception as error:  # rdflib raises several parser errors
                    problems.append(f"{where}: {entry['id']}: {path} is not valid Turtle: {error}")
        modules.append({
            **entry,
            "id": f"{repository['id']}:{entry['id']}",
            "repository": repository["id"],
            "commit": commit,
            "annotations": terms,
        })
    if problems:
        raise BuildError("\n".join(problems))
    entry = {**repository, "manifest": manifest_path, "commit": commit, "templates": manifest.get("templates", [])}
    return entry, modules


def build_catalogue(repositories, profiles, source, now=None):
    """The catalogue for the registry. Raises BuildError listing every broken repository or empty profile."""
    generated = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    problems, entries, modules = [], [], []
    for repository in repositories:
        try:
            entry, found = read_repository(repository, source)
        except BuildError as error:
            problems.append(str(error))
            continue
        entries.append(entry)
        modules += found
    if problems:
        raise BuildError("\n".join(problems))

    resolved = []
    for profile in profiles:
        ids = rules.resolve(profile, modules)
        if not ids:
            problems.append(f"profiles/{profile['id']}.json matches no module")
        resolved.append({k: profile[k] for k in ("id", "name", "description")} | {"modules": ids})
    if problems:
        raise BuildError("\n".join(problems))

    catalogue = {
        "schemaVersion": 1,
        "generatedAt": generated,
        "repositories": entries,
        "modules": modules,
        "profiles": resolved,
    }
    errors = schema_errors(catalogue, "catalogue.schema.json")
    if errors:
        raise BuildError("the catalogue does not match its schema:\n  " + "\n  ".join(errors[:20]))
    return catalogue


TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text):
    return {t for t in TOKEN.findall(text.lower()) if len(t) > 1}


def build_search_index(catalogue):
    """Token -> ids of the modules whose id, title, description, keywords, category, citation keys or
    annotation labels contain it."""
    index = {}
    for module in catalogue["modules"]:
        fields = [module["id"], module["title"], module["description"], module["category"],
                  *module["keywords"], *module["required_citations"], *(a["label"] for a in module["annotations"])]
        for token in set().union(*(tokens(f) for f in fields)):
            index.setdefault(token, []).append(module["id"])
    return {"schemaVersion": 1, "generatedAt": catalogue["generatedAt"], "tokens": dict(sorted(index.items()))}


INDEX_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Module registry</title></head>
<body>
<h1>Module registry</h1>
<p>Generated {generated} from {repositories} repositories: {modules} module versions.</p>
<ul>
<li><a href="catalogue.json">catalogue.json</a></li>
<li><a href="search-index.json">search-index.json</a></li>
<li>Schemas: {schemas}</li>
</ul>
</body></html>
"""


def write(catalogue, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    search = build_search_index(catalogue)
    errors = schema_errors(search, "search-index.schema.json")
    if errors:
        raise BuildError("the search index does not match its schema:\n  " + "\n  ".join(errors[:20]))
    (out / "catalogue.json").write_text(json.dumps(catalogue, indent=1) + "\n")
    (out / "search-index.json").write_text(json.dumps(search, separators=(",", ":")) + "\n")
    schemas = sorted(SCHEMAS.glob("*.schema.json"))
    (out / "schemas").mkdir(exist_ok=True)
    for schema in schemas:
        shutil.copyfile(schema, out / "schemas" / schema.name)
    (out / "index.html").write_text(INDEX_HTML.format(
        generated=catalogue["generatedAt"],
        repositories=len(catalogue["repositories"]),
        modules=len(catalogue["modules"]),
        schemas=", ".join(f'<a href="schemas/{s.name}">{s.name}</a>' for s in schemas),
    ))
