"""Guard: no nested git repository may live inside this repo.

A second `git clone` into a subfolder duplicates the whole object store (~10 GB
here) and is invisible to the outer repo - `git status` reports nothing for
paths under it, so edits made there look like they vanished. Use
`git worktree add ../<name>` instead: it shares the object store and costs only
the checked-out files.

This caught `LogicAppsNew/`, a stale clone of KoreNet inside KoreNet that had
grown to 28 GB (37% of the repo folder) while holding zero unique commits.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# Directories that legitimately contain vendored .git metadata or are too costly
# to walk. Worktrees are NOT here: they live outside the repo by convention.
SKIP = {"node_modules", ".venv", "venv", "__pycache__", ".tmp", "dist", "build"}


def _nested_git_dirs(root: Path, max_depth: int = 3) -> list[Path]:
    found: list[Path] = []

    def walk(directory: Path, depth: int) -> None:
        if depth > max_depth:
            return
        try:
            entries = list(directory.iterdir())
        except OSError:
            return
        for entry in entries:
            if not entry.is_dir():
                continue
            if entry.name in SKIP or entry.name.startswith(".tmp-"):
                continue
            if entry.name == ".git":
                if entry.parent != root:
                    found.append(entry.parent)
                continue
            walk(entry, depth + 1)

    walk(root, 0)
    return found


def test_no_nested_git_repository_inside_the_repo() -> None:
    nested = _nested_git_dirs(ROOT)
    if not nested:
        return

    lines = []
    for path in nested:
        rel = path.relative_to(ROOT)
        size = sum(
            f.stat().st_size for f in (path / ".git").rglob("*") if f.is_file()
        )
        lines.append(f"  {rel}  (.git = {size / 1024**3:.1f} GB)")

    pytest.fail(
        "Nested git repository found inside the repo:\n"
        + "\n".join(lines)
        + "\n\nA nested clone duplicates the object store and hides its own edits "
        "from the outer repo.\nUse `git worktree add ../<name> <branch>` instead - "
        "it shares objects and costs only the checkout."
    )
