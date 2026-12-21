"""Profile rules: which catalogue modules a profile holds.

A rule is an object of matchers; it matches a module when every matcher it names matches (a rule with none
matches everything). A module is in a profile when an include rule matches it and no exclude rule does.

- repository, module_type: glob on the value.
- category, id: path glob, where * stays within one level and ** spans any number of levels
  (``vessels/**`` matches ``vessels`` and everything below it). ``id`` is ``<module_type>/<version>``.
- keyword, annotation: glob that one of the module's keywords, or annotation term IRIs, matches.
"""

from fnmatch import fnmatchcase


def path_glob(pattern, value):
    """Match a /-separated value against a pattern of /-separated globs, with ** for any number of levels."""
    return _match_parts(pattern.split("/"), value.split("/"))


def _match_parts(pattern, parts):
    if not pattern:
        return not parts
    head, rest = pattern[0], pattern[1:]
    if head == "**":
        return any(_match_parts(rest, parts[i:]) for i in range(len(parts) + 1))
    return bool(parts) and fnmatchcase(parts[0], head) and _match_parts(rest, parts[1:])


def _local_id(module):
    return f"{module['module_type']}/{module['version']}"


MATCHERS = {
    "repository": lambda pattern, m: fnmatchcase(m["repository"], pattern),
    "category": lambda pattern, m: path_glob(pattern, m["category"]),
    "module_type": lambda pattern, m: fnmatchcase(m["module_type"], pattern),
    "id": lambda pattern, m: path_glob(pattern, _local_id(m)),
    "keyword": lambda pattern, m: any(fnmatchcase(k, pattern) for k in m["keywords"]),
    "annotation": lambda pattern, m: any(fnmatchcase(a["iri"], pattern) for a in m["annotations"]),
}


def rule_matches(rule, module):
    return all(MATCHERS[name](pattern, module) for name, pattern in rule.items())


def in_profile(profile, module):
    return any(rule_matches(r, module) for r in profile["include"]) and not any(
        rule_matches(r, module) for r in profile.get("exclude", [])
    )


def resolve(profile, modules):
    """The ids of the modules in the profile, in catalogue order."""
    return [m["id"] for m in modules if in_profile(profile, m)]
