"""Git operations shared by the database and photo backup branches."""

import json
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

_GITHUB_REMOTE = re.compile(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$")


class BackupError(Exception):
    pass


def git(
    cwd: Path, *args: str, check: bool = True, stdin: str | None = None
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, input=stdin)
    if check and result.returncode != 0:
        raise BackupError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result


def branch_exists(repo: Path, ref: str) -> bool:
    return git(repo, "rev-parse", "--verify", "--quiet", ref, check=False).returncode == 0


def has_remote(repo: Path) -> bool:
    return bool(git(repo, "remote").stdout.strip())


def ensure_worktree(repo: Path, worktree: Path, branch: str) -> Path:
    if (worktree / ".git").exists():
        return worktree

    git(repo, "worktree", "prune")
    worktree.parent.mkdir(parents=True, exist_ok=True)
    if has_remote(repo):
        # A missing remote branch is normal on the first backup, and a network failure
        # must not stop a local commit.
        git(repo, "fetch", "origin", branch, check=False)
    if branch_exists(repo, branch):
        git(repo, "worktree", "add", str(worktree), branch)
    elif branch_exists(repo, f"origin/{branch}"):
        git(repo, "worktree", "add", "-b", branch, str(worktree), f"origin/{branch}")
    else:
        # Built with plumbing, because "worktree add --orphan" needs Git 2.42 and this
        # also works in a repository with no commits yet.
        empty_tree = git(repo, "mktree", stdin="").stdout.strip()
        root = git(repo, "commit-tree", empty_tree, "-m", f"Start {branch}").stdout.strip()
        git(repo, "branch", branch, root)
        git(repo, "worktree", "add", str(worktree), branch)
    return worktree


def commit_all(worktree: Path, message: str) -> None:
    # Development hooks must not run or block unattended data commits.
    git(worktree, "-c", "core.hooksPath=/dev/null", "commit", "--no-verify", "-m", message)


def assert_remote_not_public(repo: Path) -> None:
    """Refuses to push if the repository can be read without credentials."""
    url = git(repo, "remote", "get-url", "origin").stdout.strip()
    match = _GITHUB_REMOTE.search(url)
    if match is None:
        return
    api_url = f"https://api.github.com/repos/{match.group(1)}/{match.group(2)}"
    try:
        with urllib.request.urlopen(api_url, timeout=10) as response:
            body: bytes = response.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return  # Private repositories look like missing ones to anonymous callers.
        raise BackupError(f"Could not confirm repository visibility: {error}") from error
    except OSError as error:
        raise BackupError(f"Could not confirm repository visibility: {error}") from error
    if not json.loads(body).get("private", False):
        raise BackupError(f"Refusing to push study data to public repository {api_url}")


def ahead_of_remote(worktree: Path, branch: str) -> bool:
    remote_ref = f"origin/{branch}"
    if not branch_exists(worktree, remote_ref):
        return branch_exists(worktree, "HEAD")
    count = git(worktree, "rev-list", "--count", f"{remote_ref}..HEAD").stdout.strip()
    return int(count) > 0


def push(worktree: Path, branch: str) -> subprocess.CompletedProcess[str]:
    return git(worktree, "push", "-u", "origin", branch, check=False)
