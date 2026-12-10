"""Scoped Git publication; never commit previously staged files."""
from pathlib import Path
import subprocess


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


def publish(root, paths, message, branch, source_guard=None):
    root = Path(root).resolve()
    normalized = []
    for item in paths:
        target = (root / item).resolve()
        if target == root or root not in target.parents:
            raise ValueError("Publication path escapes repository")
        normalized.append(target.relative_to(root).as_posix())
    if not normalized:
        raise ValueError("Publication requires explicit paths")
    if git(root, "diff", "--cached", "--name-only"):
        raise RuntimeError("Unexpected staged changes; refusing publication")
    if source_guard:
        source_guard()
    else:
        # Standalone evaluator runs have no coordinator snapshot guard. Refuse
        # any dirty path outside the explicit publication scope.
        for entry in git(root, "status", "--porcelain", "--untracked-files=all").splitlines():
            name = entry[3:].strip('"').replace("\\", "/")
            if not any(name == allowed or name.startswith(allowed + "/") for allowed in normalized):
                raise RuntimeError(f"Unexpected modified or untracked path: {name}")
    git(root, "add", "--", *normalized)
    staged = git(root, "diff", "--cached", "--name-only").splitlines()
    if any(not any(p == allowed or p.startswith(allowed + "/") for allowed in normalized) for p in staged):
        raise RuntimeError("Staged paths exceed publication scope")
    if staged:
        git(root, "commit", "--only", "-m", message, "--", *normalized)
    # A prior commit can exist locally even if its push failed.
    git(root, "push", "origin", f"HEAD:refs/heads/{branch}")
