#!/usr/bin/env python3
"""Comment out push/pull_request/workflow_run triggers in GitHub workflow files."""

from __future__ import annotations

import re
import sys
from pathlib import Path

BILLING_COMMENT = (
    "# Auto-triggers disabled while org GitHub Actions billing/spending limits block\n"
    "# hosted runners. Run manually via workflow_dispatch until billing is restored.\n"
)

DISABLE_KEYS = {"push", "pull_request", "workflow_run"}


def top_level_on_keys(lines: list[str], on_index: int) -> list[tuple[int, str, int]]:
    on_indent = len(lines[on_index]) - len(lines[on_index].lstrip())
    child_indent = on_indent + 2
    keys: list[tuple[int, str, int]] = []
    i = on_index + 1
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        indent = len(line) - len(stripped)
        if indent <= on_indent:
            break
        if indent == child_indent and re.match(r"[\w-]+:", stripped):
            key = stripped.split(":", 1)[0].strip()
            keys.append((i, key, indent))
        i += 1
    return keys


def block_end(lines: list[str], start: int, key_indent: int) -> int:
    i = start + 1
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        if not stripped:
            i += 1
            continue
        indent = len(line) - len(stripped)
        if indent <= key_indent and re.match(r"[\w-]+:", stripped):
            break
        i += 1
    return i


def has_active_key(keys: list[tuple[int, str, int]]) -> bool:
    return any(key in DISABLE_KEYS for _, key, _ in keys)


def has_workflow_dispatch(keys: list[tuple[int, str, int]]) -> bool:
    return any(key == "workflow_dispatch" for _, key, _ in keys)


def process_file(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    on_index = None
    for idx, line in enumerate(lines):
        if re.match(r"^on:\s*$", line.rstrip()):
            on_index = idx
            break
    if on_index is None:
        return False

    keys = top_level_on_keys(lines, on_index)
    if not has_active_key(keys):
        return False

    on_indent = len(lines[on_index]) - len(lines[on_index].lstrip())
    child_indent = on_indent + 2

    insert_comment = True
    if on_index + 1 < len(lines) and "billing/spending limits block" in lines[on_index + 1]:
        insert_comment = False

    new_lines = lines[: on_index + 1]
    if insert_comment:
        new_lines.append(
            " " * child_indent
            + BILLING_COMMENT.rstrip().replace("\n", "\n" + " " * child_indent)
            + "\n"
        )

    i = on_index + 1
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        if not stripped:
            new_lines.append(line)
            i += 1
            continue
        indent = len(line) - len(stripped)
        if indent <= on_indent:
            new_lines.extend(lines[i:])
            break
        if indent == child_indent and re.match(r"[\w-]+:", stripped):
            key = stripped.split(":", 1)[0].strip()
            end = block_end(lines, i, indent)
            if key in DISABLE_KEYS:
                for j in range(i, end):
                    commented = lines[j]
                    new_lines.append(
                        commented if commented.lstrip().startswith("#") else "#" + commented
                    )
                i = end
                continue
        new_lines.append(line)
        i += 1

    updated_keys = top_level_on_keys(new_lines, on_index)
    if not has_workflow_dispatch(updated_keys):
        insert_at = on_index + 1
        while insert_at < len(new_lines):
            s = new_lines[insert_at].lstrip()
            if s and not s.startswith("#"):
                indent = len(new_lines[insert_at]) - len(s)
                if indent == child_indent and re.match(r"[\w-]+:", s):
                    break
            insert_at += 1
        new_lines.insert(insert_at, " " * child_indent + "workflow_dispatch:\n")

    new_text = "".join(new_lines)
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")
        return True
    return False


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    changed = []
    for wf in sorted((root / ".github" / "workflows").glob("*.yml")):
        if process_file(wf):
            changed.append(wf.name)
    print(f"Updated {len(changed)} workflow(s)")
    for name in changed:
        print(f"  - {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
