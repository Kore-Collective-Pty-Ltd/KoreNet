"""Agent Foundry + Skills Foundry catalog (OmegaPrime Wave 008).

Scans the two artifact surfaces the fleet forges from:

- ``.github/agents/*.agent.md``  — agent manifests (deep invariants are
  enforced by ``validate_agent_manifests.py`` + the manifest-guard CI; the
  foundry catalog records structure, tool-grant count and governance marker)
- ``.agents/skills/*/SKILL.md``  — skill packages

Emits a machine-readable catalog (``--json``) and a human summary. Skill
violations fail the run (exit 1); agent deep-validation stays with the
existing guard — the foundry reports, it never rewrites manifests.

Propose-only: this tool reads the repo and reports. It grants no authority,
publishes nothing, and mutates no manifest.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any, Dict, List

REPO = pathlib.Path(__file__).resolve().parents[1]
AGENTS_DIR = REPO / ".github" / "agents"
SKILLS_DIR = REPO / ".agents" / "skills"
GOVERNANCE_MARKER = "korenet:governance:v777"


def _frontmatter(text: str) -> Dict[str, Any]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}
    try:
        import yaml

        data = yaml.safe_load(m.group(1))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _agent_entry(path: pathlib.Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    fm = _frontmatter(text)
    tools = fm.get("tools") or []
    if isinstance(tools, str):
        tools = [t.strip() for t in tools.strip("[]").split(",") if t.strip()]
    return {
        "name": fm.get("name") or path.name.replace(".agent.md", ""),
        "file": f".github/agents/{path.name}",
        "model": fm.get("model"),
        "version": fm.get("version"),
        "toolGrants": len(tools) if isinstance(tools, list) else 0,
        "criticalServers": sorted(
            t for t in (tools if isinstance(tools, list) else [])
            if t in {"koreops-mcp/*", "kors-mcp/*", "pnr-mcp/*",
                     "golive-mcp/*", "gbcc-mcp/*", "sovereign-signing-mcp/*"}
        ),
        "governanceEmbedded": GOVERNANCE_MARKER in text,
        "hasDescription": bool(str(fm.get("description") or "").strip()),
    }


def _skill_violations(path: pathlib.Path) -> List[str]:
    """Structural contract for a skill package."""
    name = path.parent.name
    rel = f".agents/skills/{name}/SKILL.md"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [f"{rel}: unreadable - {exc}"]
    out: List[str] = []
    fm = _frontmatter(text)
    if not fm:
        return [f"{rel}: missing or unparseable YAML frontmatter"]
    if fm.get("name") != name:
        out.append(
            f"{rel}: frontmatter name '{fm.get('name')}' != directory '{name}'"
        )
    if not str(fm.get("description") or "").strip():
        out.append(f"{rel}: description must be a non-empty string")
    return out


def _skill_entry(path: pathlib.Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    fm = _frontmatter(text)
    body_len = len(text.split("---", 2)[-1])
    return {
        "name": fm.get("name") or path.parent.name,
        "file": f".agents/skills/{path.parent.name}/SKILL.md",
        "description": str(fm.get("description") or "")[:160],
        "bodyChars": body_len,
    }


def build_catalog(agents_dir: pathlib.Path = AGENTS_DIR,
                  skills_dir: pathlib.Path = SKILLS_DIR) -> Dict[str, Any]:
    agents = sorted(
        (_agent_entry(p) for p in agents_dir.glob("*.agent.md")),
        key=lambda a: a["name"],
    )
    skill_files = sorted(skills_dir.glob("*/SKILL.md"))
    skills: List[Dict[str, Any]] = []
    violations: List[str] = []
    for p in skill_files:
        violations.extend(_skill_violations(p))
        skills.append(_skill_entry(p))

    ungated_agents = [a["name"] for a in agents if not a["governanceEmbedded"]]
    undescribed = [a["name"] for a in agents if not a["hasDescription"]]

    return {
        "schema": "korenet.agent-skills-foundry/v1",
        "agents": {
            "count": len(agents),
            "entries": agents,
            "missingGovernance": ungated_agents,
            "missingDescription": undescribed,
        },
        "skills": {
            "count": len(skills),
            "entries": skills,
            "violations": violations,
        },
        "summary": {
            "agents": len(agents),
            "skills": len(skills),
            "skillViolations": len(violations),
            "agentsMissingGovernance": len(ungated_agents),
        },
    }


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json", action="store_true", help="emit full catalog JSON")
    p.add_argument("--agents-dir", type=pathlib.Path, default=AGENTS_DIR)
    p.add_argument("--skills-dir", type=pathlib.Path, default=SKILLS_DIR)
    args = p.parse_args(argv)

    catalog = build_catalog(args.agents_dir, args.skills_dir)
    if args.json:
        print(json.dumps(catalog, indent=2))
    else:
        s = catalog["summary"]
        print(f"Agent Foundry: {s['agents']} agent manifests "
              f"({s['agentsMissingGovernance']} missing governance marker)")
        print(f"Skills Foundry: {s['skills']} skills "
              f"({s['skillViolations']} violations)")
        for v in catalog["skills"]["violations"]:
            print(f"  - {v}")
    return 1 if catalog["skills"]["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
