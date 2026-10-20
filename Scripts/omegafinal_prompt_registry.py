#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OMEGAFINAL_PROMPT_REGISTRY — hashes every .github/agents/*.agent.md into a
versioned registry. Prompt drift = hash change vs committed registry; the
control-plane engine diffs this file on each run to detect unmanaged drift."""
import json, hashlib, re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "config/library/prompt-registry.json"

def main() -> None:
    entries = []
    for f in sorted((ROOT / ".github/agents").glob("*.agent.md")):
        raw = f.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        m = re.search(r"name:\s*([\w .-]+)", text.split("---", 2)[1] if text.startswith("---") else text)
        entries.append({
            "promptId": "PROMPT." + hashlib.sha256(f.stem.encode()).hexdigest()[:12].upper(),
            "agent": (m.group(1).strip() if m else f.stem),
            "file": str(f.relative_to(ROOT)),
            "purpose": "fleet-agent-definition",
            "hash": "sha256:" + hashlib.sha256(raw).hexdigest(),
            "owner": "omegafinal-librarian",
            "environment": "PROD",
            "status": "ACTIVE",
            "evaluationSuite": "AGENT_COMPLIANCE",
            "certificationImpact": "MATERIAL",
        })
    registry = {
        "schema": "omegafinal.prompt.registry.v1",
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds") + "Z",
        "entries": entries,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(registry, indent=1), encoding="utf-8")
    print(f"{len(entries)} prompts registered -> {OUT}")

if __name__ == "__main__":
    main()
