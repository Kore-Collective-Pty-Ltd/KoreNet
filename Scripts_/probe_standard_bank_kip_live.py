#!/usr/bin/env python3
"""Live KIP sequence probe for Standard Bank SBZAZAJJ / STANDBANK_ZAR_CORRIDOR."""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
SWIFT = "SBZAZAJJ"
VAULT = "STANDBANK_ZAR_CORRIDOR"

PHASE_ROUTES = [
    ("HANDSHAKE", "/api/v1/kip/handshake"),
    ("CAPABILITY_PROBE", "/api/v1/kip/capability-probe"),
    ("STATE_SNAPSHOT", "/api/v1/kip/state-snapshot"),
    ("DIFF_CALCULATION", "/api/v1/kip/diff-calculation"),
    ("PROOF_OF_TRUTH", "/api/v1/kip/proof-of-truth"),
]


def _jwt_token() -> str | None:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(correlation_id: str, token: str | None) -> dict:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
        "X-Swift-Code": SWIFT,
        "X-Entity-Id": VAULT,
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _body(correlation_id: str, kip_session: str) -> dict:
    return {
        "correlationId": correlation_id,
        "kipSessionId": kip_session,
        "koreId": VAULT,
        "vaultId": VAULT,
        "entityId": VAULT,
        "uetr": f"KIP-LIVE-{correlation_id}",
        "swiftCode": SWIFT,
        "bic": SWIFT,
        "ledgerBalanceZar": float(os.getenv("STD_BANK_LEDGER_BALANCE_ZAR", "0")),
        "failGate": False,
    }


def _req(method: str, path: str, headers: dict, body: dict, api_base: str) -> dict:
    url = f"{api_base.rstrip('/')}{path}"
    try:
        resp = requests.request(method, url, headers=headers, json=body, timeout=120)
        try:
            payload = resp.json()
        except Exception:
            payload = {"raw": resp.text[:1500]}
        return {
            "phase": None,
            "path": path,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "body": payload,
        }
    except Exception as exc:
        return {"path": path, "ok": False, "error": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-base", default=API_BASE)
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--evidence-out", default=None)
    parser.add_argument("--orchestrate", action="store_true", help="Also probe stack orchestrate-all")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    correlation_id = args.correlation_id or f"KIP-SBZ-{uuid.uuid4().hex[:12].upper()}"
    kip_session = f"KIP-{SWIFT}-{correlation_id[:8]}"
    body = _body(correlation_id, kip_session)
    headers = apply_lick_headers(_headers(correlation_id, _jwt_token()), body)

    phase_results = []
    for phase_name, route in PHASE_ROUTES:
        r = _req("POST", route, headers, body, args.api_base)
        r["phase"] = phase_name
        phase_results.append(r)
        if not r.get("ok"):
            break

    aggregate = _req(
        "POST",
        "/api/v1/kip/live-sequence",
        headers,
        body,
        args.api_base,
    )
    aggregate["phase"] = "LIVE_SEQUENCE_AGGREGATE"

    stack_result = None
    if args.orchestrate:
        orch_body = {
            **body,
            "entityId": VAULT,
            "applicationId": f"BANK-ONBOARD-{SWIFT}",
            "bankApplicationId": f"BANK-ONBOARD-{SWIFT}",
        }
        stack_result = _req(
            "POST",
            "/api/v1/sovereign/stack/orchestrate-all",
            apply_lick_headers(headers, orch_body),
            orch_body,
            args.api_base,
        )
        stack_result["phase"] = "ORCHESTRATE_ALL"

    report = {
        "bank": "Standard Bank of South Africa",
        "swift": SWIFT,
        "vaultId": VAULT,
        "corridor": "STANDBANK_ZAR_CORRIDOR",
        "correlationId": correlation_id,
        "kipSessionId": kip_session,
        "apiBase": args.api_base,
        "probedAt": datetime.now(timezone.utc).isoformat(),
        "phaseOrder": [p[0] for p in PHASE_ROUTES],
        "phaseResults": phase_results,
        "liveSequenceAggregate": aggregate,
        "orchestrateAll": stack_result,
        "endpointMap": {name: route for name, route in PHASE_ROUTES},
    }

    out = args.evidence_out
    if not out:
        evidence_dir = REPO_ROOT / "deployments" / "sovereign_evidence" / "kip_standard_bank"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        out = str(evidence_dir / f"kip-live-probe-{correlation_id}.json")
    Path(out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["evidencePath"] = out

    print(json.dumps(report, indent=2))
    all_ok = all(r.get("ok") for r in phase_results) and aggregate.get("ok")
    return 0 if all_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
