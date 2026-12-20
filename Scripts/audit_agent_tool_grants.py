#!/usr/bin/env python3
"""Agent tool-grant ratchet: no silent widening of gated capabilities.

AGENTS.md gates write/state-changing tool families to named agents under its
"### Authorized ..." sections. Agent manifests (.github/agents/*.agent.md)
declare MCP tool grants in YAML frontmatter. A wildcard server grant
(server/*) includes that server's write operations, so it counts as holding
the gated capability.

This script extracts the authorized agents per gated family from AGENTS.md,
scans every manifest, and reports violations: agents holding a gated grant
without being on the corresponding authorized list.

config/audit/agent-tool-grant-baseline.json is the burn-down list of known
violations; CI fails on any NEW violation. Entries leave the baseline only
by narrowing the grant or by owner amendment of AGENTS.md - never by silence.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# gated family -> (AGENTS.md authorized-section heading substring, manifest tool patterns)
GATED = {
    "eventbus-consume": (
        "Authorized Consumer Agents",
        [
            r"^eventbus-mcp/(\*|eventbus_(receive|complete|abandon|deadletter))$",
            r"^servicebus-mcp/\*$",
        ],
    ),
    "golive-orchestration": (
        "Authorized Go-Live Orchestration Agents",
        [
            r"^(golive|mcp-golive)-mcp/(\*|golive_proposeRolloutRunbook)$",
            r"^(golive|mcp-golive)/",
        ],
    ),
    "github-write": (
        "Authorized GitHub Write Agents",
        [
            r"^github-mcp/(\*|github_commentOnIssue)$",
            r"^github-mcp-server/(\*|github_commentOnIssue)$",
            r"^mcp-github/",
        ],
    ),
    "devin-automation": (
        "Authorized Devin Automation Agents",
        [r"^devin-mcp/(\*(?!.*getSession)|devin_createSession|devin_sendMessage)$"],
    ),
    "koreoracle-consume": (
        "Authorized KoreOracle Consumer Agents",
        [r"^koreoracle-mcp/\*$"],
    ),
    "azure-sql-fabric-consume": (
        "Authorized Azure SQL / Fabric Data Consumer Agents",
        [r"^sql-mcp/\*$", r"^fabric-proxy-mcp/\*$"],
    ),
}


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def authorized_agents(agents_md: str, heading: str) -> set[str]:
    """Bullet-listed agent display names under an Authorized section."""
    i = agents_md.find("### " + heading)
    if i < 0:
        i = agents_md.find(heading)
    if i < 0:
        return set()
    # section ends at the next heading of same-or-higher level or horizontal rule
    tail = agents_md[i:]
    end = re.search(r"\n### |\n## |\n---", tail[len(heading) :])
    block = tail[: len(heading) + (end.start() if end else len(tail))]
    names: set[str] = set()
    for line in block.splitlines():
        m = re.match(r"\s*-\s+(.+)", line)
        if not m:
            continue
        text = m.group(1)
        # bullets may carry several names separated by commas, with em-dash notes
        names_part = re.split(r"\s+[—-]\s+|\s*\(", text)[0]
        for piece in names_part.split(","):
            piece = piece.strip().strip(".")
            if piece and len(piece) < 60 and not piece[0].islower():
                names.add(piece)
    return names


def display_to_file_slug(agents_md: str) -> dict[str, str]:
    """Fleet table in AGENTS.md maps display names to manifest filenames."""
    out: dict[str, str] = {}
    for m in re.finditer(
        r"\|\s*([^|]+?)\s*\|\s*`?\.github/agents/([a-z0-9-]+)\.agent\.md`?", agents_md
    ):
        out[m.group(1).strip().lower()] = m.group(2)
    return out


def manifest_tools(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return []
    tm = re.search(r"^tools:\s*\[(.*?)\]", m.group(1), re.DOTALL | re.MULTILINE)
    if not tm:
        return []
    return [t.strip().strip("'\"") for t in tm.group(1).split(",") if t.strip()]


def violations() -> dict[str, list[str]]:
    agents_md = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8", errors="ignore")
    display_map = display_to_file_slug(agents_md)

    def to_file_slug(name: str) -> str:
        return display_map.get(name.lower(), slugify(name))

    auth = {
        fam: {to_file_slug(n) for n in authorized_agents(agents_md, heading)}
        for fam, (heading, _) in GATED.items()
    }
    out: dict[str, list[str]] = {}
    for mf in sorted((REPO_ROOT / ".github/agents").glob("*.agent.md")):
        slug = mf.name[: -len(".agent.md")]
        tools = manifest_tools(mf)
        hits = []
        for fam, (_, patterns) in GATED.items():
            pats = [re.compile(p) for p in patterns]
            if any(p.match(t) for t in tools for p in pats):
                if slug not in auth[fam]:
                    hits.append(fam)
        if hits:
            out[slug] = sorted(hits)
    return out


def main() -> int:
    baseline: dict[str, list[str]] = {}
    if "--baseline" in sys.argv:
        bp = Path(sys.argv[sys.argv.index("--baseline") + 1])
        if bp.exists():
            baseline = json.loads(bp.read_text()).get("unremediated", {})
    found = violations()
    if "--json" in sys.argv:
        print(json.dumps(found, indent=2, sort_keys=True))
        return 0
    new = {a: sorted(set(f) - set(baseline.get(a, []))) for a, f in found.items()}
    new = {a: f for a, f in new.items() if f}
    fail = False
    if new:
        fail = True
        print(
            "FAIL new unauthorized gated-tool grants (narrow the grant or amend AGENTS.md, never list):"
        )
        for a, fams in sorted(new.items()):
            print(f"  {a}: {fams}")
    stale = sorted(set(baseline) - set(found))
    if stale:
        print("NOTE baseline entries no longer violating - remove them:")
        for a in stale:
            print(f"  {a}")
    print(
        f"scan: {len(found)} violating agents ({len(baseline)} in baseline, {len(new)} new)"
    )
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
