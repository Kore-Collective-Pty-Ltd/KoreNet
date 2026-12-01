#!/usr/bin/env python3
"""Provision one Azure AI Foundry (Assistants API) assistant per KoreNet fleet agent.

Idempotent: reuses any assistant id already recorded for an agent (seed map +
existing foundry-assistants.json), and only creates assistants for agents that
do not yet have one. Emits MSTeamsNotification.Module/foundry-assistants.json
mapping botId -> assistantId, which PersonaRouter loads at runtime so every
agent has its OWN Foundry assistant (never the shared fallback / "limited mode").

Auth / config (never inline — read from environment):
  AZURE_OPENAI_ENDPOINT           e.g. https://korehubservices.cognitiveservices.azure.com
  AZURE_OPENAI_API_KEY            Foundry data-plane key (from Key Vault / k8s secret)
  FOUNDRY_ASSISTANT_MODEL         model deployment name (default: gpt-5.4-pro)
  FOUNDRY_ASSISTANTS_API_VERSION  default: 2024-05-01-preview

Usage:
  python Scripts/provision_foundry_assistants.py [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parent.parent
FLEET_REGISTRY = REPO_ROOT / "MSTeamsNotification.Module" / "fleet-registry.json"
OUTPUT_MAP = REPO_ROOT / "MSTeamsNotification.Module" / "foundry-assistants.json"

# Seed of agents that already have dedicated assistants (mirrors PersonaRouter).
# Kept here so the script is idempotent even before foundry-assistants.json exists.
SEED_ASSISTANTS: Dict[str, str] = {
    "ec240c51-f030-4c33-8691-55d7a9dffb0b": "asst_gvK1HwmX3WJgHuV4wTdA3Vo4",  # KoreNetOps
    "7178fbe6-a8a9-4637-b28b-89f55ee03307": "asst_MvPHgbIvIEUH5IHAmwQbi2zM",  # Benjii
    "ff90c742-8d2b-42bf-930a-c07b18136ffd": "asst_5O1Rhhwp3JZNJ9whb6IG2ci9",  # AdmiralTogo
    "7fe6e5bd-446a-489b-ad75-c446ddbdba99": "asst_oBURhu8P2oi9A1sY7jqyiSdv",  # CaptainBenton
    "2d8aff90-9a6d-4392-96d9-64a1a1a90f5e": "asst_nPGIwEZpL6s8vqOACfRvDXEX",  # KingKong
    "d1a90a20-592f-4c7b-887c-48c8b7cc8ebc": "asst_liQrca2dpAnGN9yjavAJ3ZLW",  # Hachiko
    "84e75303-7f8d-4f02-8f2d-09617fb86ac5": "asst_0IXfjYtUoQNleGBYlVkQDwC6",  # Sentinel
    "bc9df930-089b-42ac-8eff-587c4005fcc9": "asst_amsLefB2SmWb8TDQdyIlYNmT",  # KoreMesh
    "90719879-0221-4dfa-a94e-77c815b60b17": "asst_K0XG8WQyY60zkxwj1343xQrT",  # MASS
    "d206ac20-ef6f-4245-b4ec-50c25aa1e7cd": "asst_wGiV17JMea5gF4LFfjHcmKwB",  # Ananzi
    "09f910fc-1190-45da-854f-573fd9894c8d": "asst_Ww2lmvT1YtFjxCjv01tPMuD1",  # TheDominatrix
    "7bbd0e8d-0e7f-41e1-9cfa-641900ff8309": "asst_oQ4BVr9JX1zqCWBLgdo6s0ry",  # TheOracle
    "cef5ab42-f3da-429e-b6d4-593c69a9946b": "asst_rEP6gfexaLztJfpp4bi508Aa",  # InspectorGadget
    "9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8": "asst_pUtZnPW3dULIYqtSKOkRoxyD",  # TheJurist
    "8c8a3bd1-bb93-45a6-a495-380783e62b49": "asst_SEiNfgb7f4k8wRtepVTVLhBh",  # BobTheBuilder
    "9f15c904-0b62-4a46-94c6-02f7bf7b84a0": "asst_TM5e99xNskrcufVGmV5GkWRD",  # Lex
    "4d21fe5a-6067-4915-b4f3-e51970bb85a5": "asst_q9TZDvCNG6lKZm48CyGJXfgh",  # BryanFury
    "d8abfd49-8e59-4786-9dc5-326e63a60a85": "asst_E677vVTJ093uRjblHfDUXVqg",  # TheTart
    "24168ede-0dcd-4775-8864-6aaecef9ddea": "asst_prKVPAqDow24b6SvKVXHFkg8",  # TheScribe
    "4e87a6ca-db47-4fbe-ad55-f8633d2c1823": "asst_zmmV6j4AVbGuo5TBHFTCNxoI",  # GeneralBenjii
    "2873d0d6-d8d5-4ef6-8ed7-5fadf627659d": "asst_WT9Y9DOZgiGVd0a3rycUuvYE",  # LordVader
}


def _http_json(
    method: str, url: str, key: str, body: dict | None = None
) -> tuple[int, Any]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("api-key", key)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, {"error": raw[:400]}


def _instructions(short_name: str) -> str:
    return (
        f"You are {short_name}, a sovereign KoreNet Foundry Toolkit fleet agent operating at the "
        "quantum-sovereign tier. You provide operational intelligence, status, alerts and analysis "
        "across the KoreNet settlement and connectivity platform (Layer 3 KoreNet Connectivity and "
        "Layer 4 S.A.T.O.S.H.I Settlement).\n\n"
        "Rules:\n"
        "- Route ALL errors to the correct KoreNet EventBus topic; never swallow errors.\n"
        "- Never trigger, approve, or reverse payments/settlements directly. Money-movement-adjacent "
        "state changes require the runbook confirmation phrase + PNR preflight (fail-closed).\n"
        "- Never expose secrets, connection strings, or keys.\n"
        "- Use exact decimal arithmetic for money; never round silently.\n"
        "- Defer to Sentinel for security, The Jurist for legal, The Oracle for ledger truth, and "
        "Lord Vader for banking/settlement queries.\n"
        "Respond concisely and professionally as the KoreNet persona."
    )


def main() -> int:
    if os.environ.get("FOUNDRY_ASSISTANTS_FORCE") != "1":
        print(
            "Azure OpenAI Assistants API is retired (POST /openai/assistants returns 410). "
            "Teams conversations use the Responses API (GptResponsesFallbackService) and need no "
            "per-agent assistant. Set FOUNDRY_ASSISTANTS_FORCE=1 to run anyway.",
            file=sys.stderr,
        )
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--dry-run", action="store_true", help="Plan only; do not create assistants."
    )
    ap.add_argument(
        "--sync-model",
        action="store_true",
        help="Also update EXISTING assistants in place to FOUNDRY_ASSISTANT_MODEL so the whole fleet is uniform.",
    )
    args = ap.parse_args()

    endpoint = (os.environ.get("AZURE_OPENAI_ENDPOINT") or "").rstrip("/")
    key = os.environ.get("AZURE_OPENAI_API_KEY") or ""
    model = os.environ.get("FOUNDRY_ASSISTANT_MODEL", "gpt-5.4-pro")
    api_version = os.environ.get("FOUNDRY_ASSISTANTS_API_VERSION", "2024-05-01-preview")

    if not endpoint or not key:
        print(
            "ERROR: AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY must be set.",
            file=sys.stderr,
        )
        return 2
    if not FLEET_REGISTRY.exists():
        print(f"ERROR: fleet registry not found at {FLEET_REGISTRY}", file=sys.stderr)
        return 2

    registry = json.loads(FLEET_REGISTRY.read_text(encoding="utf-8"))
    agents = registry.get("agents", [])

    # Existing map = prior output merged over the seed.
    mapping: Dict[str, str] = dict(SEED_ASSISTANTS)
    if OUTPUT_MAP.exists():
        try:
            prior = json.loads(OUTPUT_MAP.read_text(encoding="utf-8"))
            mapping.update({k: v for k, v in prior.get("assistants", {}).items() if v})
        except Exception:
            pass

    # Validate existing assistant ids still exist (data-plane); drop stale ones.
    created, reused, failed = 0, 0, 0
    for agent in agents:
        bot_id = agent.get("botId")
        short = agent.get("shortName") or agent.get("folder") or "Fleet Agent"
        if not bot_id:
            continue

        existing = mapping.get(bot_id)
        if existing:
            status, current = _http_json(
                "GET",
                f"{endpoint}/openai/assistants/{existing}?api-version={api_version}",
                key,
            )
            if status == 200:
                current_model = (
                    current.get("model") if isinstance(current, dict) else None
                )
                if args.sync_model and current_model != model and not args.dry_run:
                    s2, r2 = _http_json(
                        "POST",
                        f"{endpoint}/openai/assistants/{existing}?api-version={api_version}",
                        key,
                        {"model": model},
                    )
                    if s2 == 200:
                        print(
                            f"  [model ] {short:<26} {existing} {current_model} -> {model}"
                        )
                    else:
                        failed += 1
                        print(
                            f"  [FAIL  ] {short:<26} model sync status={s2} {str(r2)[:150]}",
                            file=sys.stderr,
                        )
                        continue
                elif args.sync_model and current_model != model and args.dry_run:
                    print(
                        f"  [plan  ] {short:<26} would sync model {current_model} -> {model}"
                    )
                reused += 1
                print(f"  [reuse ] {short:<26} {existing}")
                continue
            print(f"  [stale ] {short:<26} {existing} (status {status}) -> recreating")

        if args.dry_run:
            print(f"  [plan  ] {short:<26} would create ({model})")
            continue

        status, resp = _http_json(
            "POST",
            f"{endpoint}/openai/assistants?api-version={api_version}",
            key,
            {
                "model": model,
                "name": f"KoreNet-{short}",
                "instructions": _instructions(short),
                "metadata": {
                    "korenet_bot_id": bot_id,
                    "korenet_agent": short,
                    "fleet": "korenet",
                },
            },
        )
        new_id = resp.get("id") if isinstance(resp, dict) else None
        if status in (200, 201) and new_id:
            mapping[bot_id] = new_id
            created += 1
            print(f"  [create] {short:<26} {new_id}")
        else:
            failed += 1
            print(
                f"  [FAIL  ] {short:<26} status={status} {str(resp)[:180]}",
                file=sys.stderr,
            )

    if not args.dry_run:
        OUTPUT_MAP.write_text(
            json.dumps(
                {
                    "generatedBy": "provision_foundry_assistants.py",
                    "model": model,
                    "assistants": mapping,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"\nWrote {OUTPUT_MAP} ({len(mapping)} agents mapped)")

    print(
        f"\nSummary: created={created} reused={reused} failed={failed} total_agents={len(agents)}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
