"""python -m registry_build [--out dist] [--registry registry] [--local DIR]"""

import argparse
import sys

from .build import BuildError, build_catalogue, load_registry, write
from .sources import GitHubSource, LocalSource


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m registry_build", description=__doc__)
    parser.add_argument("--registry", default="registry", help="folder with repositories.json and profiles/")
    parser.add_argument("--out", default="dist", help="where to write catalogue.json and search-index.json")
    parser.add_argument("--local", help="read repositories from <DIR>/<owner>/<repo>/ instead of GitHub")
    args = parser.parse_args(argv)
    source = LocalSource(args.local) if args.local else GitHubSource()
    try:
        repositories, profiles = load_registry(args.registry)
        catalogue = build_catalogue(repositories, profiles, source)
        write(catalogue, args.out)
    except BuildError as error:
        print(f"Build failed:\n{error}", file=sys.stderr)
        return 1
    print(f"{len(catalogue['modules'])} modules from {len(catalogue['repositories'])} repositories")
    for profile in catalogue["profiles"]:
        print(f"  {profile['id']}: {len(profile['modules'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
