#!/usr/bin/env python3
"""
Resolve Git conflict markers in Python files by preferring the HEAD (main) block.

Usage:
  python scripts/resolve_conflicts_prefer_main.py         # dry-run, lists conflicts
  python scripts/resolve_conflicts_prefer_main.py --apply # apply edits in-place
  python scripts/resolve_conflicts_prefer_main.py --apply --commit # apply and git commit

The script is conservative: by default it only reports files and conflict counts.
When `--apply` is used it replaces the conflict markers and keeps the top block (HEAD/main).
When `--commit` is supplied the script runs `git add` on modified files and commits with a message.
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys


CONFLICT_START = re.compile(r'^<<<<<<< .*$', re.M)
CONFLICT_MID = re.compile(r'^=======$', re.M)
CONFLICT_END = re.compile(r'^>>>>>>> .*$', re.M)


def find_conflicts_in_text(text):
    # returns list of (start_idx, mid_idx, end_idx) in string offsets
    starts = [m.start() for m in CONFLICT_START.finditer(text)]
    conflicts = []
    idx = 0
    for s in starts:
        mid_m = CONFLICT_MID.search(text, s)
        end_m = CONFLICT_END.search(text, (mid_m.end() if mid_m else s))
        if mid_m and end_m:
            conflicts.append((s, mid_m.start(), end_m.end()))
    return conflicts


def resolve_preferring_head(text):
    out = []
    pos = 0
    conflicts = find_conflicts_in_text(text)
    for s, m, e in conflicts:
        out.append(text[pos:s])
        # slice the three parts
        # start line
        start_block = text[s:m]
        # mid+second block+end
        mid_end_block = text[m:e]
        # extract head content: between first line and '======='
        # remove first line (<<<<<<< ...)
        head_lines = start_block.splitlines(True)[1:]
        # if head_lines ends with newline(s), keep as-is
        head_text = ''.join(head_lines)
        out.append(head_text)
        pos = e
    out.append(text[pos:])
    return ''.join(out)


def scan_repo(root: Path):
    pyfiles = list(root.rglob('*.py'))
    found = []
    for p in pyfiles:
        try:
            txt = p.read_text(encoding='utf-8')
        except Exception:
            continue
        if CONFLICT_START.search(txt):
            conflicts = find_conflicts_in_text(txt)
            found.append((p, len(conflicts)))
    return found


def apply_changes(files, root: Path, commit=False):
    modified = []
    for p, count in files:
        txt = p.read_text(encoding='utf-8')
        new = resolve_preferring_head(txt)
        if new != txt:
            # write backup
            backup = p.with_suffix(p.suffix + '.orig')
            if not backup.exists():
                p.rename(backup)
                backup.write_text(txt, encoding='utf-8')
                # restore original name for writing
                backup.replace(p)
            p.write_text(new, encoding='utf-8')
            modified.append(p)
            print(f"Applied: {p} ({count} conflicts)")
    if commit and modified:
        try:
            subprocess.run(['git', 'add'] + [str(p) for p in modified], check=True)
            subprocess.run(['git', 'commit', '-m', 'Resolve merge conflicts: prefer main/HEAD blocks'], check=True)
            print('Committed changes')
        except subprocess.CalledProcessError as e:
            print('Git commit failed:', e)
    return modified


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true', help='Apply fixes in-place')
    parser.add_argument('--commit', action='store_true', help='Git add and commit modified files (implies --apply)')
    parser.add_argument('--root', type=str, default='.', help='Repository root')
    args = parser.parse_args()

    root = Path(args.root).resolve()
    found = scan_repo(root)
    if not found:
        print('No conflict markers found in Python files.')
        return

    print('Files with conflicts:')
    for p, c in found:
        print(f' - {p} : {c} conflict(s)')

    if args.commit and not args.apply:
        args.apply = True

    if not args.apply:
        print('\nDry-run only. To apply fixes run with --apply. To commit run with --apply --commit')
        return

    modified = apply_changes(found, root, commit=args.commit)
    print(f'Finished. Modified {len(modified)} files.')


if __name__ == '__main__':
    main()
