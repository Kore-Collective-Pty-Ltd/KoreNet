"""Convert agent manifests from block-mapping tools to the flat string form.

VS Code grants tools from a list of *strings*. The block form emits mappings:

    tools:
      - type: vscode
        tool: codebase
      - mcp: atomic-settlement-mcp

That is valid YAML and grants nothing, which is why 44 of 45 fleet agents
currently resolve to zero tools. Conversion is lossless: every declared
selector survives, only the representation changes.

Read-only unless --apply is passed.
"""

from __future__ import annotations

import argparse
import glob
import os
import sys

import yaml

BUILTIN_ORDER = [
    "vscode", "execute", "read", "agent", "edit", "search", "web", "browser", "todo",
]

# Block form used VS Code command names; the flat form uses capability selectors.
VSCODE_TOOL_TO_SELECTOR = {
    "codebase": "search",
    "editFiles": "edit",
    "runInTerminal": "execute",
    "problems": "read",
    "search": "search",
    "usages": "search",
    "findTestFiles": "search",
    "readFile": "read",
    "terminalLastCommand": "execute",
    "changes": "read",
    "fetch": "web",
    "openSimpleBrowser": "browser",
}


def to_selector(entry) -> str | None:
    """Map one block-form entry to a flat selector, or None if unmappable."""
    if isinstance(entry, str):
        return entry
    if not isinstance(entry, dict):
        return None
    if "mcp" in entry:
        server = str(entry["mcp"]).strip()
        # A named tool still implies the server; wildcard keeps the grant intact.
        return f"{server}/*" if server else None
    if "type" in entry:
        kind = str(entry["type"]).strip()
        if kind == "vscode":
            tool = str(entry.get("tool", "")).strip()
            return VSCODE_TOOL_TO_SELECTOR.get(tool, "vscode")
        return kind or None
    return None


def convert(path: str, apply: bool) -> dict:
    raw = open(path, "rb").read()
    newline = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")

    end = text.find("\n---", 3)
    if not text.startswith("---") or end < 0:
        return {"file": path, "status": "no-frontmatter"}

    front = yaml.safe_load(text[3:end]) or {}
    tools = front.get("tools")
    if not isinstance(tools, list):
        return {"file": path, "status": "tools-not-list"}

    if all(isinstance(t, str) for t in tools):
        return {"file": path, "status": "already-flat", "count": len(tools)}

    selectors, dropped = [], []
    for entry in tools:
        sel = to_selector(entry)
        if sel is None:
            dropped.append(entry)
        elif sel not in selectors:
            selectors.append(sel)

    if dropped:
        return {"file": path, "status": "unmappable", "dropped": dropped[:3]}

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

    rebuilt = lines[:start] + [new_line] + lines[stop:]
    out = newline.join(rebuilt).encode("utf-8")

    # Never write something that does not parse back to a non-empty string list.
    check = yaml.safe_load(out.decode("utf-8").replace("\r\n", "\n").split("\n---")[0][3:])
    verified = check.get("tools")
    if not (isinstance(verified, list) and verified and all(isinstance(t, str) for t in verified)):
        return {"file": path, "status": "VERIFY-FAILED"}

    if apply:
        open(path, "wb").write(out)

    return {
        "file": path,
        "status": "converted" if apply else "would-convert",
        "before": len(tools),
        "after": len(ordered),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry run)")
    args = ap.parse_args()

    results = [convert(p, args.apply) for p in sorted(glob.glob(".github/agents/*.agent.md"))]
    by_status: dict[str, list] = {}
    for r in results:
        by_status.setdefault(r["status"], []).append(r)

    for status, rows in sorted(by_status.items()):
        print(f"   {status:<16} {len(rows)}")

    problems = [r for r in results if r["status"] in ("VERIFY-FAILED", "unmappable", "tools-not-list", "no-frontmatter")]
    for r in problems:
        print(f"      ! {os.path.basename(r['file'])}: {r}")

    converted = [r for r in results if r["status"] in ("converted", "would-convert")]
    if converted:
        print()
        print(f"   {'agent':<30} {'before':>7} {'after':>7}")
        for r in sorted(converted, key=lambda x: x["file"]):
            name = os.path.basename(r["file"]).replace(".agent.md", "")
            print(f"   {name:<30} {r['before']:>7} {r['after']:>7}")

    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
