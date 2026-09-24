#!/usr/bin/env python3
"""
Normalize korenetsacr.azurecr.io image references across the repo.
- Ensures images use tag 7.7.7
- Removes `-module` suffix from repository names where present (e.g. `korenet/flashloan-module` -> `korenet/flashloan`)
- Creates .bak backups of files it modifies
Run with Python 3 on the repo root.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(
    r"(korenetsacr\.azurecr\.io/)([A-Za-z0-9_\-\/]+)"
    r"(?:(?::(?P<tag>[^/\s\"']+))|@(?P<digest>sha256:[0-9a-fA-F]+))?"
    r"(?=[\s,\"'(){}]|$)"
)

MOD_FILES = []


def normalize_repo(repo: str) -> str:
    # remove -module suffix where it appears in path segments
    parts = repo.split("/")
    parts = [p[:-7] if p.endswith("-module") else p for p in parts]
    repo = "/".join(parts)
    return repo


def fix_line(line: str) -> (str, bool):
    changed = False

    def repl(m):
        nonlocal changed
        prefix = m.group(1)
        repo = m.group(2)
        new_repo = normalize_repo(repo)
        # Always rewrite to use the single tag :7.7.7 on the final path.
        out = f"{prefix}{new_repo}:7.7.7"
        if out != m.group(0):
            changed = True
        return out

    new_line = PATTERN.sub(repl, line)
    return new_line, changed


def process_file(path: Path):
    text = path.read_text(encoding="utf-8")
    new_lines = []
    dirty = False
    for line in text.splitlines(keepends=True):
        new_line, changed = fix_line(line)
        if changed:
            dirty = True
        new_lines.append(new_line)
    if dirty:
        bak = path.with_suffix(path.suffix + ".bak")
        path.rename(bak)
        path.write_text("".join(new_lines), encoding="utf-8")
        MOD_FILES.append(str(path.relative_to(ROOT)))


def main():
    exts = [".yaml", ".yml", ".sh", ".py", ".json", ".md", ".txt"]
    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts:
            try:
                process_file(p)
            except Exception as e:
                print(f"Skipping {p}: {e}")
    if MOD_FILES:
        print("Modified files:")
        for f in MOD_FILES:
            print(" -", f)
    else:
        print("No modifications made.")


if __name__ == "__main__":
    main()
