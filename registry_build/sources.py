"""Where repository files come from: GitHub, or a folder of fixture repositories for tests."""

import os
import urllib.error
import urllib.request
from pathlib import Path


class GitHubSource:
    """Resolves a ref with the GitHub API and reads files at a commit from raw.githubusercontent.com.

    Set GITHUB_TOKEN to raise the API's rate limit (GitHub Actions provides one).
    """

    def __init__(self, token=None, timeout=60):
        self.token = token if token is not None else os.environ.get("GITHUB_TOKEN")
        self.timeout = timeout

    def _get(self, url, headers):
        request = urllib.request.Request(url, headers={"User-Agent": "module-registry-build", **headers})
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return response.read()

    def resolve(self, github, ref):
        headers = {"Accept": "application/vnd.github.sha"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            return self._get(f"https://api.github.com/repos/{github}/commits/{ref}", headers).decode().strip()
        except urllib.error.HTTPError as error:
            raise LookupError(f"cannot resolve {github}@{ref}: HTTP {error.code}") from error

    def read(self, github, commit, path):
        """The file's bytes, or None when the repository has no such file at the commit."""
        try:
            return self._get(f"https://raw.githubusercontent.com/{github}/{commit}/{path}", {})
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise


class LocalSource:
    """Repositories on disk at <root>/<owner>/<repo>/, each with a COMMIT file holding its commit SHA."""

    def __init__(self, root):
        self.root = Path(root)

    def resolve(self, github, ref):
        commit_file = self.root / github / "COMMIT"
        if not commit_file.is_file():
            raise LookupError(f"cannot resolve {github}@{ref}: no repository at {self.root / github}")
        return commit_file.read_text().strip()

    def read(self, github, commit, path):
        file = self.root / github / path
        return file.read_bytes() if file.is_file() else None
