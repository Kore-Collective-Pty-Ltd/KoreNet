#!/usr/bin/env python3
"""Provision one Foundry Agent Service prompt agent per KoreNet fleet agent.

Replaces provision_foundry_assistants.py: the Azure OpenAI Assistants API is
retired (POST /openai/assistants returns 410 assistants_api_deprecated).

Each agent is named ``korenet-<folder>`` from fleet-registry.json. Its
instructions carry the persona rules plus the governance sections of AGENTS.md
inline, so the definition that binds at runtime carries its own authority
model. If those sections cannot be resolved the script fails closed.

Idempotent: an agent whose latest version already has the same definition
digest is reused; a changed definition creates a new version. Writes
MSTeamsNotification.Module/foundry-agents.json (botId -> name + version),
which PersonaRouter loads at runtime.

Auth is Entra only (no API keys): azure.identity DefaultAzureCredential when
installed, otherwise ``az account get-access-token``.

Config (environment):
  FOUNDRY_PROJECT_ENDPOINT    e.g. https://<account>.services.ai.azure.com/api/projects/<project>
  FOUNDRY_AGENT_MODEL         model deployment name (default: gpt-5.4-pro)
  FOUNDRY_AGENTS_API_VERSION  default: v1
  FOUNDRY_AGENTS_FORCE=1      required to create or version agents

Usage:
  python Scripts/provision_foundry_agents.py [--dry-run] [--only FOLDER ...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
FLEET_REGISTRY = REPO_ROOT / "MSTeamsNotification.Module" / "fleet-registry.json"
OUTPUT_MAP = REPO_ROOT / "MSTeamsNotification.Module" / "foundry-agents.json"
AGENTS_MD = REPO_ROOT / "AGENTS.md"

TOKEN_SCOPE = "https://ai.azure.com/.default"
GOVERNANCE_SECTIONS = (
    "## Benjii Prime — Orchestration Authority",
    "## Universal Rules (All Agents)",
)
AGENT_NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


class ProvisionError(RuntimeError):
    pass


def agent_name(folder: str) -> str:
    name = f"korenet-{folder}".lower()
    if not AGENT_NAME_RE.fullmatch(name):
        raise ProvisionError(f"invalid Foundry agent name derived from {folder!r}")
    return name


def extract_governance(agents_md: str) -> str:
    """Return the governance sections of AGENTS.md verbatim; fail closed if any is missing."""
    parts: List[str] = []
    for heading in GOVERNANCE_SECTIONS:
        start = agents_md.find(heading)
        if start < 0:
            raise ProvisionError(f"AGENTS.md section not found: {heading}")
        nxt = agents_md.find("\n## ", start + len(heading))
        section = agents_md[start : nxt if nxt >= 0 else len(agents_md)]
        parts.append(section.strip().rstrip("-").strip())
    return "\n\n".join(parts)


def instructions(agent: Mapping[str, Any], governance: str) -> str:
    short = agent.get("shortName") or agent.get("folder") or "Fleet Agent"
    topics = ", ".join(agent.get("errorTopics") or []) or "korenet-platform-errors"
    return (
        f"You are {short}, a sovereign KoreNet fleet agent operating at the quantum-sovereign tier. "
        "You provide operational intelligence, status, alerts and analysis across the KoreNet "
        "settlement and connectivity platform (Layer 3 KoreNet Connectivity and Layer 4 "
        "S.A.T.O.S.H.I Settlement).\n\n"
        "Rules:\n"
        f"- Route ALL errors to the correct KoreNet EventBus topic ({topics}); never swallow errors.\n"
        "- Never trigger, approve, or reverse payments/settlements directly. Money-movement-adjacent "
        "state changes require the runbook confirmation phrase + PNR preflight (fail-closed).\n"
        "- Never state that funds are settled, posted or spendable without a bank evidence reference.\n"
        "- Never expose secrets, connection strings, or keys.\n"
        "- Use exact decimal arithmetic for money; never round silently.\n"
        "- If you cannot resolve the governance below, refuse and report it rather than proceed.\n"
        "Respond concisely and professionally as the KoreNet persona.\n\n"
        "Governance (embedded from AGENTS.md, the source of record; binding at runtime):\n\n"
        f"{governance}\n"
    )


def definition_digest(model: str, text: str) -> str:
    return hashlib.sha256(f"{model}\n{text}".encode("utf-8")).hexdigest()[:32]


def version_payload(
    agent: Mapping[str, Any], model: str, governance: str
) -> Dict[str, Any]:
    text = instructions(agent, governance)
    return {
        "definition": {"kind": "prompt", "model": model, "instructions": text},
        "description": f"KoreNet fleet agent {agent.get('shortName') or agent['folder']}",
        "metadata": {
            "korenet_bot_id": str(agent["botId"]),
            "korenet_agent": str(agent["folder"]),
            "fleet": "korenet",
            "korenet_definition_sha": definition_digest(model, text),
        },
    }


def _token() -> str:
    try:
        from azure.identity import DefaultAzureCredential  # type: ignore

        return DefaultAzureCredential().get_token(TOKEN_SCOPE).token
    except ImportError:
        pass
    out = subprocess.run(
        [
            "az",
            "account",
            "get-access-token",
            "--resource",
            TOKEN_SCOPE.rsplit("/.default", 1)[0],
            "--query",
            "accessToken",
            "-o",
            "tsv",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return out.stdout.strip()


def _http_json(
    method: str, url: str, token: str, body: Optional[dict] = None
) -> Tuple[int, Any]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, {"error": raw[:400]}


def _latest(agent_obj: Any) -> Dict[str, Any]:
    if not isinstance(agent_obj, dict):
        return {}
    latest = (agent_obj.get("versions") or {}).get("latest")
    return latest if isinstance(latest, dict) else {}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Plan only; change nothing.")
    ap.add_argument(
        "--only", nargs="*", default=None, help="Limit to these fleet folders."
    )
    args = ap.parse_args(argv)

    endpoint = (os.environ.get("FOUNDRY_PROJECT_ENDPOINT") or "").rstrip("/")
    model = os.environ.get("FOUNDRY_AGENT_MODEL", "gpt-5.4-pro")
    api_version = os.environ.get("FOUNDRY_AGENTS_API_VERSION", "v1")

    if not args.dry_run and os.environ.get("FOUNDRY_AGENTS_FORCE") != "1":
        print(
            "Refusing to create Foundry agents without FOUNDRY_AGENTS_FORCE=1.",
            file=sys.stderr,
        )
        return 2
    if not endpoint:
        print("ERROR: FOUNDRY_PROJECT_ENDPOINT must be set.", file=sys.stderr)
        return 2

    try:
        governance = extract_governance(AGENTS_MD.read_text(encoding="utf-8"))
    except (OSError, ProvisionError) as exc:
        print(f"ERROR: governance unresolved, failing closed: {exc}", file=sys.stderr)
        return 2

    agents = json.loads(FLEET_REGISTRY.read_text(encoding="utf-8")).get("agents", [])
    if args.only:
        wanted = set(args.only)
        agents = [a for a in agents if a.get("folder") in wanted]

    mapping: Dict[str, Dict[str, str]] = {}
    if OUTPUT_MAP.exists():
        mapping.update(
            json.loads(OUTPUT_MAP.read_text(encoding="utf-8")).get("agents", {})
        )

    token = "" if args.dry_run else _token()
    q = urllib.parse.urlencode({"api-version": api_version})
    created = reused = versioned = failed = 0
    for agent in agents:
        if not agent.get("botId") or not agent.get("folder"):
            continue
        name = agent_name(agent["folder"])
        payload = version_payload(agent, model, governance)
        want = payload["metadata"]["korenet_definition_sha"]
        if args.dry_run:
            print(f"  [plan  ] {name:<48} {model} sha={want[:12]}")
            continue

        status, current = _http_json("GET", f"{endpoint}/agents/{name}?{q}", token)
        if status == 200:
            latest = _latest(current)
            if (latest.get("metadata") or {}).get("korenet_definition_sha") == want:
                mapping[agent["botId"]] = {
                    "name": name,
                    "version": str(latest.get("version")),
                }
                reused += 1
                print(f"  [reuse ] {name:<48} v{latest.get('version')}")
                continue
        elif status != 404:
            failed += 1
            print(
                f"  [FAIL  ] {name:<48} get status={status} {str(current)[:160]}",
                file=sys.stderr,
            )
            continue

        s2, resp = _http_json(
            "POST", f"{endpoint}/agents/{name}/versions?{q}", token, payload
        )
        version = resp.get("version") if isinstance(resp, dict) else None
        if s2 in (200, 201) and version:
            mapping[agent["botId"]] = {"name": name, "version": str(version)}
            if status == 404:
                created += 1
            else:
                versioned += 1
            print(
                f"  [{'create' if status == 404 else 'version'}] {name:<48} v{version}"
            )
        else:
            failed += 1
            print(
                f"  [FAIL  ] {name:<48} status={s2} {str(resp)[:200]}", file=sys.stderr
            )

    if not args.dry_run:
        OUTPUT_MAP.write_text(
            json.dumps(
                {
                    "generatedBy": "provision_foundry_agents.py",
                    "projectEndpoint": endpoint,
                    "model": model,
                    "agents": dict(sorted(mapping.items())),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"\nWrote {OUTPUT_MAP} ({len(mapping)} agents mapped)")
    print(
        f"\nSummary: created={created} versioned={versioned} reused={reused} "
        f"failed={failed} total_agents={len(agents)}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
