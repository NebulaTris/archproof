"""Print what the skill needs to know about a repo as JSON.

Usage: python3 repo_info.py <repo-dir>

Maps are kept in $ARCHPROOF_HOME/maps (default ~/.archproof/maps).

Fields: name, path, branch, linkBranch, commit, sourceBase, sourceStyle, mapPath,
mapExists, mappedCommit, htmlPath. sourceBase points at linkBranch: the current
branch when it is long-lived, else the remote's default branch. It is empty when the remote is not on GitHub, GitLab or
Bitbucket; the chart then links to local files instead.
"""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys


def archproof_home():
    """Where maps and brands live: $ARCHPROOF_HOME, else ~/.archproof (sandboxes point it at a writable folder)."""
    env = os.environ.get("ARCHPROOF_HOME", "").strip()
    return pathlib.Path(env).expanduser() if env else pathlib.Path.home() / ".archproof"


MAPS = archproof_home() / "maps"


def git(repo, *args):
    try:
        out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def web_base(remote, branch, prefix):
    m = re.match(r"^(?:\w+://)?(?:[^@/]+@)?([^/:]+)(?::\d+/|[:/])(.+?)(?:\.git)?/?$", remote)
    if not m or not branch:
        return "", ""
    host, slug = m.group(1).lower(), m.group(2)
    if "github" in host:
        return f"https://{host}/{slug}/blob/{branch}/{prefix}", "github"
    if "gitlab" in host:
        return f"https://{host}/{slug}/-/blob/{branch}/{prefix}", "gitlab"
    if "bitbucket" in host:
        return f"https://{host}/{slug}/src/{branch}/{prefix}", "bitbucket"
    return "", ""


def map_path(name, path):
    p = MAPS / f"{name}.json"
    if p.exists():
        try:
            if json.loads(p.read_text()).get("repo", {}).get("path") not in (None, path):
                p = MAPS / f"{name}-{hashlib.sha1(path.encode()).hexdigest()[:6]}.json"
        except (OSError, ValueError):
            pass
    return p


def main():
    repo = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    branch = "" if branch == "HEAD" else branch
    # Long-lived branches (on the remote, no "/" like 5.x or main) keep their own links;
    # feature branches link to the default branch so links survive the branch being deleted.
    default = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").removeprefix("origin/")
    long_lived = branch and "/" not in branch and git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}")
    link_branch = branch if long_lived else (default or branch)
    prefix = git(repo, "rev-parse", "--show-prefix")
    base, style = web_base(git(repo, "remote", "get-url", "origin"), link_branch, prefix)
    mp = map_path(repo.name, str(repo))
    mapped = ""
    if mp.exists():
        try:
            mapped = json.loads(mp.read_text()).get("repo", {}).get("commit", "")
        except (OSError, ValueError):
            pass
    print(json.dumps({
        "name": repo.name,
        "path": str(repo),
        "branch": branch,
        "linkBranch": link_branch,
        "commit": git(repo, "rev-parse", "HEAD"),
        "sourceBase": base,
        "sourceStyle": style,
        "mapPath": str(mp),
        "mapExists": mp.exists(),
        "mappedCommit": mapped,
        "htmlPath": str(repo / f"{repo.name}.archproof.html"),
    }, indent=2))


if __name__ == "__main__":
    main()
