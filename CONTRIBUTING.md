# Contributing

Everything here changes by pull request. CI builds the catalogue on every pull request, so a broken
registration can't merge.

## Register a repository

1. Lay the repository out like physiome-modules (`modules/<category>/<module_type>/versions/<version>/`) and
   commit a manifest v2 to it. With physiome-modules' tooling:

       python -m physiome_modules_testing.manifests

   It must match [the manifest v2 schema](schemas/vendor/phlynx_manifest.schema.json).
2. Add an entry to `registry/repositories.json`:

   ```json
   {
     "id": "my-lab-modules",
     "github": "my-lab/modules",
     "ref": "main",
     "manifest": "manifests/phlynx-manifest.json",
     "maintainer": "my-github-login",
     "description": "What the modules model, in a sentence.",
     "licence_note": "How the modules are licensed."
   }
   ```

3. Run `python -m registry_build --out dist` and check the counts it prints, then open a pull request.

### What the reviewer checks

- [ ] CI is green: the manifest is present at `ref`, and valid.
- [ ] The repository is public, and every module version names a licence that lets PhLynx users load and share it.
- [ ] `maintainer` is a real GitHub login, reachable through the repository's issues.
- [ ] `id` is short and says whose modules these are; it isn't one already used.
- [ ] `ref` is a branch or tag the maintainer keeps working (the catalogue follows it nightly).
- [ ] No existing profile changes unexpectedly: compare the counts the build prints with `main`'s.

## Add or change a profile

Add `registry/profiles/<id>.json` (the file name is its `id`):

```json
{
  "id": "respiration",
  "name": "Respiration",
  "description": "Lung mechanics and gas exchange.",
  "include": [{"category": "respiratory"}, {"module_type": "CO2_O2_generator"}],
  "exclude": [{"id": "lung_mechanics/old_*"}]
}
```

The rules and matchers are in the [README](README.md#the-registry). A profile that matches no module fails
the build. In the pull request, say who the profile is for, and give the count the build prints for it.
Profiles a PhLynx user keeps for themselves belong in PhLynx, not here.
