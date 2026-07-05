#!/usr/bin/env python3
"""Wire every KoreNet fleet agent to the canonical "apex elite" tool set.

Source of truth is the Sovereign Cloud apex agent. This script rewrites the
``tools:`` frontmatter block of every ``.github/agents/*.agent.md`` to the
identical full tool surface (including every ``korenet.*`` tool), while
preserving each agent's ``name``, ``description``, ``model``, and body.

Idempotent: running it repeatedly produces byte-identical output.
"""
from __future__ import annotations

import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
AGENTS_DIR = REPO_ROOT / ".github" / "agents"

# Canonical apex-elite tool block (mirrors sovereign-cloud.agent.md exactly).
CANONICAL_TOOLS = """tools:
  # -- VS Code built-in tools --
  - type: vscode
    tool: codebase
  - type: vscode
    tool: editFiles
  - type: vscode
    tool: runInTerminal
  - type: vscode
    tool: problems
  - type: vscode
    tool: search
  # -- atomic-settlement-mcp (all tools) --
  - mcp: atomic-settlement-mcp
  # -- azure-mcp (all tools) --
  - mcp: azure-mcp
  # -- control-plane-mcp (all tools) --
  - mcp: control-plane-mcp
  # -- devin-mcp --
  - mcp: devin-mcp
    tool: devin.createSession
  - mcp: devin-mcp
    tool: devin.getSession
  - mcp: devin-mcp
    tool: devin.postMessage
  # -- docker (all tools) --
  - mcp: docker
  # -- escrow-smart-contracts-mcp (all tools) --
  - mcp: escrow-smart-contracts-mcp
  # -- eventbus-mcp --
  - mcp: eventbus-mcp
    tool: eventbus.publish
  - mcp: eventbus-mcp
    tool: eventbus.peek
  - mcp: eventbus-mcp
    tool: eventbus.receive
  - mcp: eventbus-mcp
    tool: eventbus.complete
  - mcp: eventbus-mcp
    tool: eventbus.abandon
  - mcp: eventbus-mcp
    tool: eventbus.deadletter
  # -- fabric-proxy-mcp --
  - mcp: fabric-proxy-mcp
    tool: fabric.query
  - mcp: fabric-proxy-mcp
    tool: fabric.execute
  - mcp: fabric-proxy-mcp
    tool: fabric.confirmRoute
  - mcp: fabric-proxy-mcp
    tool: fabric.postgresExecute
  # -- filesystem (all tools) --
  - mcp: filesystem
  # -- foundry-toolkit-mcp --
  - mcp: foundry-toolkit-mcp
    tool: foundry.listModels
  - mcp: foundry-toolkit-mcp
    tool: foundry.invoke
  - mcp: foundry-toolkit-mcp
    tool: foundry.evalStatus
  # -- github (all tools) --
  - mcp: github
  # -- github-mcp (all tools) --
  - mcp: github-mcp
  # -- graph-mcp --
  - mcp: graph-mcp
    tool: msgraph.postTeamsMessage
  # -- korenet-fleet-topology-mcp --
  - mcp: korenet-fleet-topology-mcp
    tool: korenet.getFleetTopology
  - mcp: korenet-fleet-topology-mcp
    tool: korenet.getAgentHeartbeats
  # -- korenet-mcp --
  - mcp: korenet-mcp
    tool: korenet.getSettlementTotals
  - mcp: korenet-mcp
    tool: korenet.getPendingSettlements
  - mcp: korenet-mcp
    tool: korenet.getReconciliationSummary
  - mcp: korenet-mcp
    tool: korenet.getExceptionSummary
  - mcp: korenet-mcp
    tool: korenet.getSlaStatus
  # -- koreoracle-mcp (all tools) --
  - mcp: koreoracle-mcp
  # -- kubernetes (all tools) --
  - mcp: kubernetes
  # -- memory (all tools) --
  - mcp: memory
  # -- microsoft-sentinel (all tools) --
  - mcp: microsoft-sentinel
  # -- payments-mcp (all tools) --
  - mcp: payments-mcp
  # -- playwright (all tools) --
  - mcp: playwright
  # -- postgres-mcp --
  - mcp: postgres-mcp
    tool: postgres.query
  - mcp: postgres-mcp
    tool: postgres.listSchemas
  - mcp: postgres-mcp
    tool: postgres.listTables
  - mcp: postgres-mcp
    tool: postgres.describeTable
  # -- redis-mcp --
  - mcp: redis-mcp
    tool: redis.get
  - mcp: redis-mcp
    tool: redis.set
  - mcp: redis-mcp
    tool: redis.publish
  # -- runbook-mcp --
  - mcp: runbook-mcp
    tool: runbooks.execute
  - mcp: runbook-mcp
    tool: runbooks.listRunbooks
  # -- sequential-thinking (all tools) --
  - mcp: sequential-thinking
  # -- settlement-mcp (all tools) --
  - mcp: settlement-mcp
  # -- ull-mcp (all tools) --
  - mcp: ull-mcp""".split("\n")


def transform(text: str, name: str) -> str:
    lines = text.split("\n")

    # Locate frontmatter boundaries (first two lines equal to '---').
    fence_idx = [i for i, ln in enumerate(lines) if ln.strip() == "---"]
    if len(fence_idx) < 2:
        raise ValueError(f"{name}: could not find frontmatter fences")
    start, end = fence_idx[0], fence_idx[1]

    frontmatter = lines[start + 1 : end]
    body = lines[end + 1 :]

    # Keep every frontmatter key before the first 'tools:' line.
    header: list[str] = []
    found_tools = False
    for ln in frontmatter:
        if ln.startswith("tools:"):
            found_tools = True
            break
        header.append(ln)
    if not found_tools:
        raise ValueError(f"{name}: no 'tools:' key in frontmatter")

    new_lines = ["---", *header, *CANONICAL_TOOLS, "---", *body]
    return "\n".join(new_lines)


def read_agent(path: pathlib.Path) -> str:
    """Read an agent file as text, tolerating BOMs and legacy cp1252 bytes."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def main() -> int:
    if not AGENTS_DIR.is_dir():
        print(f"ERROR: {AGENTS_DIR} not found", file=sys.stderr)
        return 1

    changed = 0
    unchanged = 0
    for path in sorted(AGENTS_DIR.glob("*.agent.md")):
        original = read_agent(path)
        updated = transform(original, path.name)
        current_bytes = path.read_bytes()
        updated_bytes = updated.encode("utf-8")
        if updated_bytes != current_bytes:
            path.write_bytes(updated_bytes)
            print(f"WIRED  {path.name}")
            changed += 1
        else:
            print(f"ok     {path.name}")
            unchanged += 1

    print(f"\nApex-elite wiring complete: {changed} updated, {unchanged} unchanged, "
          f"{changed + unchanged} total agents")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
