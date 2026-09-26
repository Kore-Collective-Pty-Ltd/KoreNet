#!/usr/bin/env python3
"""
Resolve Git conflict markers in Python files by preferring the HEAD (main) block.

Usage:
  python Scripts/resolve_conflicts_prefer_main.py         # dry-run, lists conflicts
  python Scripts/resolve_conflicts_prefer_main.py --apply # apply edits in-place
  python Scripts/resolve_conflicts_prefer_main.py --apply --commit # apply and git commit

The script is conservative: by default it only reports files and conflict counts.
When `--apply` is used it replaces the conflict markers and keeps the top block (HEAD/main).
When `--commit` is supplied the script runs `git add` on modified files and commits with a message.
"""
import argparse
import subprocess
from pathlib import Path

MARK_START = "<<<<<<<"
MARK_MID = "======="
MARK_END = ">>>>>>>"


def resolve_text_preferring_head(text: str) -> tuple[bool, str]:
    lines = text.splitlines(keepends=True)
    out = []
    i = 0
    changed = False
    while i < len(lines):
        line = lines[i]
        if line.startswith(MARK_START):
            changed = True
            i += 1
            head_block = []
            other_block = []
            # collect head section until =======
            while i < len(lines) and not lines[i].startswith(MARK_MID):
                head_block.append(lines[i])
                i += 1
            # skip the ======= line
            if i < len(lines) and lines[i].startswith(MARK_MID):
                i += 1
            # collect other section until >>>>>>>
            while i < len(lines) and not lines[i].startswith(MARK_END):
                other_block.append(lines[i])
                i += 1
            # skip the >>>>>>> line
            if i < len(lines) and lines[i].startswith(MARK_END):
                i += 1
            # prefer HEAD (top) section
            out.extend(head_block)
        else:
            out.append(line)
            i += 1
    return changed, "".join(out)


def find_conflicted_files(root: Path) -> list[Path]:
    candidates = []
    for p in root.rglob("*.py"):
        # skip venvs and hidden dirs
        parts = {x.lower() for x in p.parts}
        if ".venv" in parts or "venv" in parts or ".git" in parts:
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if MARK_START in txt and MARK_END in txt:
            candidates.append(p)
    return candidates


def main():
    ap = argparse.ArgumentParser(
        description="Auto-resolve git conflict markers preferring HEAD (top) block."
    )
    ap.add_argument("--apply", action="store_true", help="Apply changes in place.")
    ap.add_argument(
        "--commit", action="store_true", help="git add/commit after applying."
    )
    args = ap.parse_args()

    root = Path(".").resolve()
    files = find_conflicted_files(root)
    if not files:
        print("No files with conflict markers found.")
        return

    print(f"Found {len(files)} files with conflict markers:")
    for f in files:
        print(f" - {f}")

    if not args.apply:
        print("\nDry run complete. Re-run with --apply to write changes.")
        return

    changed_any = False
    for f in files:
        txt = f.read_text(encoding="utf-8", errors="ignore")
        changed, new_txt = resolve_text_preferring_head(txt)
        if changed and new_txt != txt:
            backup = f.with_suffix(f.suffix + ".orig")
            try:
                if not backup.exists():
                    backup.write_text(txt, encoding="utf-8")
            except Exception:
                pass
            f.write_text(new_txt, encoding="utf-8")
            print(f"Resolved: {f} (backup: {backup.name})")
            changed_any = True

    if args.commit and changed_any:
        subprocess.run(["git", "add", "-A"], check=False)
        subprocess.run(
            [
                "git",
                "commit",
                "-m",
                "chore: auto-resolve conflicts preferring main (HEAD)",
            ],
            check=False,
        )
        print("Changes committed.")
    elif args.commit:
        print("No changes to commit.")


if __name__ == "__main__":
    main()
