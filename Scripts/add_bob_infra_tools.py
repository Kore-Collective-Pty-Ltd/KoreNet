"""Add deployment-verified infrastructure tools to bob-the-builder's grant."""

import io
import pathlib
import re

import yaml

TARGET = pathlib.Path(".github/agents/bob-the-builder.agent.md")

# Every one verified deployed and 1/1 ready before being granted.
NEW_TOOLS = [
    "bicep/*",
    "capacity-intelligence-mcp/*",
    "config-drift-intelligence-mcp/*",
    "dr-intelligence-mcp/*",
    "finops-intelligence-mcp/*",
    "obs-coverage-intelligence-mcp/*",
    "release-intelligence-mcp/*",
    "resilience-intelligence-mcp/*",
    "secrets-intelligence-mcp/*",
    "self-healing-mcp/*",
    "slo-intelligence-mcp/*",
    "supplychain-intelligence-mcp/*",
]

# Order the file already uses: built-ins first, then MCP selectors alphabetically.
BUILTIN_ORDER = [
    "vscode", "execute", "read", "agent", "edit", "search", "web", "browser", "todo",
]

raw = TARGET.read_bytes()
newline = "\r\n" if b"\r\n" in raw else "\n"
text = raw.decode("utf-8").replace("\r\n", "\n")

end = text.find("\n---", 3)
front = yaml.safe_load(text[3:end])
current = [str(t) for t in (front.get("tools") or [])]

forbidden = {"bank-mcp/*"}  # ensure-manifest: curated builder holds no bank rails
blocked = sorted(forbidden.intersection(NEW_TOOLS))
if blocked:
    raise SystemExit(f"refusing: would grant forbidden tools {blocked}")

merged = set(current) | set(NEW_TOOLS)
builtins = [t for t in BUILTIN_ORDER if t in merged]
rest = sorted(t for t in merged if t not in set(BUILTIN_ORDER))
ordered = builtins + rest

quoted = ", ".join(f"'{t}'" for t in ordered)
new_line = f"tools: [{quoted}]"

lines = text.split("\n")
close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
hit = next(i for i in range(1, close) if lines[i].startswith("tools:"))
lines[hit] = new_line

TARGET.write_bytes(newline.join(lines).encode("utf-8"))

added = sorted(set(NEW_TOOLS) - set(current))
print(f"   before : {len(current)} tools")
print(f"   after  : {len(ordered)} tools")
print(f"   added  : {len(added)}")
for t in added:
    print(f"      + {t}")
print(f"   bank-mcp/* present: {'bank-mcp/*' in ordered}")
