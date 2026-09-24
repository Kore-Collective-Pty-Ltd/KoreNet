"""Rebuild agent manifests from origin/main, converting block tools to flat strings.

Works from committed blobs rather than the working tree, because the working tree
holds an older 30-tool-per-agent form while origin/main carries the full declared
grant in the block-mapping format that resolves to zero usable tools.

Conversion is lossless; only the representation changes. Refuses to write any file
whose result does not parse back to a non-empty list of strings.
"""

from __future__ import annotations

import subprocess
import sys

import yaml

sys.path.insert(0, "Scripts")
from flatten_agent_tool_grants import BUILTIN_ORDER, to_selector  # noqa: E402


def committed(path: str) -> bytes:
    result = subprocess.run(["git", "show", f"origin/main:{path}"], capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"cannot read origin/main:{path}")
    return result.stdout


def main() -> int:
    listing = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", "origin/main", "--", ".github/agents"],
        capture_output=True,
    ).stdout.decode("utf-8", "replace").splitlines()
    files = [f for f in listing if f.endswith(".agent.md")]

    converted = 0
    unchanged = 0
    failures = []
    total = 0

    for path in files:
        raw = committed(path)
        newline = "\r\n" if b"\r\n" in raw else "\n"
        text = raw.decode("utf-8").replace("\r\n", "\n")

        end = text.find("\n---", 3)
        front = yaml.safe_load(text[3:end]) or {}
        tools = front.get("tools")
        if not isinstance(tools, list) or not tools:
            failures.append((path, "tools missing or not a list"))
            continue

        if all(isinstance(t, str) for t in tools):
            open(path, "wb").write(raw)
            unchanged += 1
            total += len(tools)
            continue

        selectors = []
        for entry in tools:
            sel = to_selector(entry)
            if sel is None:
                failures.append((path, f"unmappable entry {entry!r}"))
                break
            if sel not in selectors:
                selectors.append(sel)
        else:
            builtins = [s for s in BUILTIN_ORDER if s in selectors]
            rest = sorted(s for s in selectors if s not in set(BUILTIN_ORDER))
            ordered = builtins + rest
            new_line = "tools: [" + ", ".join(f"'{s}'" for s in ordered) + "]"

            lines = text.split("\n")
            close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
            start = next(i for i in range(1, close) if lines[i].startswith("tools:"))
            stop = start + 1
            while stop < close and (lines[stop].startswith((" ", "\t")) or not lines[stop].strip()):
                stop += 1

            out = newline.join(lines[:start] + [new_line] + lines[stop:]).encode("utf-8")

            check = yaml.safe_load(out.decode("utf-8").replace("\r\n", "\n").split("\n---")[0][3:])
            got = check.get("tools")
            if not (isinstance(got, list) and got and all(isinstance(t, str) for t in got)):
                failures.append((path, "post-write verification failed"))
                continue

            open(path, "wb").write(out)
            converted += 1
            total += len(ordered)

    print(f"   files      : {len(files)}")
    print(f"   converted  : {converted}")
    print(f"   already ok : {unchanged}")
    print(f"   failures   : {len(failures)}")
    for path, why in failures:
        print(f"      ! {path}: {why}")
    print(f"   total real grants: {total}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
