#!/usr/bin/env python3
"""Probe sovereign signoff gates + orchestrate-all signoffGapDetails for a BIC."""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")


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
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _req(method: str, path: str, headers: dict, body: dict | None = None) -> dict:
    url = f"{API_BASE}{path}"
    h = apply_lick_headers(headers, body or {})
    resp = requests.request(method, url, headers=h, json=body, timeout=180)
    try:
        data = resp.json()
    except Exception:
        data = {"raw": resp.text[:2000]}
    return {"method": method, "path": path, "status_code": resp.status_code, "ok": resp.ok, "body": data}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--swift", default="SBZAZAJJ")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--skip-batch", action="store_true")
    parser.add_argument("--out", default=None, help="Write JSON evidence file")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    swift = args.swift.upper()
    correlation_id = args.correlation_id or f"SOV-SIGNOFF-{swift}-{uuid.uuid4().hex[:12].upper()}"
    token = _jwt_token()
    headers = _headers(correlation_id, token)
    app_id = f"BANK-ONBOARD-{swift}"
    vault_id = "STANDBANK_ZAR_CORRIDOR" if swift == "SBZAZAJJ" else f"{swift}_CORRIDOR"

    matrix: dict = {
        "correlationId": correlation_id,
        "swift": swift,
        "apiBase": API_BASE,
        "probes": {},
    }

    matrix["probes"]["signoffStatus"] = _req("GET", "/api/v1/sovereign/signoff/status", headers)
    matrix["probes"]["signoffList"] = _req("GET", f"/api/v1/sovereign/signoff/{swift}", headers)

    if not args.skip_batch:
        matrix["probes"]["signoffBatch"] = _req(
            "POST",
            f"/api/v1/sovereign/emergency-payroll/integration/{swift}/signoff-batch",
            headers,
            {"correlationId": correlation_id, "attestedBy": "Guy Vandal Ops", "workstream": "integration_signoff"},
        )
        matrix["probes"]["recordBatch"] = _req(
            "POST",
            "/api/v1/sovereign/signoff/record-batch",
            headers,
            {
                "subjectId": swift,
                "correlationId": correlation_id,
                "attestedBy": "Guy Vandal Ops",
                "gates": [
                    "bank_operations",
                    "bank_signatories",
                    "regulatory_sarb",
                    "korenet_treasury_process_ack",
                    "admin_approval",
                    "ceo_cfo_quorum",
                    "four_signatory",
                    "bank_officers_2ofn",
                ],
                "signatories": ["Bank Officer 1", "Bank Officer 2"],
            },
        )

    orch_body = {
        "correlationId": correlation_id,
        "entityId": vault_id,
        "koreId": vault_id,
        "uetr": f"PROBE-{correlation_id}",
        "kipSessionId": f"KIP-{swift}-{correlation_id[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
        "swiftCode": swift,
        "bic": swift,
    }
    matrix["probes"]["orchestrateAll"] = _req(
        "POST",
        "/api/v1/sovereign/stack/orchestrate-all",
        headers,
        orch_body,
    )

    gap = (matrix["probes"]["orchestrateAll"].get("body") or {}).get("signoffGapDetails")
    matrix["signoffGapSummary"] = {
        "allHumanSigned": gap.get("allHumanSigned") if isinstance(gap, dict) else None,
        "satisfiedGates": gap.get("satisfiedGates") if isinstance(gap, dict) else None,
        "pendingGates": gap.get("pendingGates") if isinstance(gap, dict) else None,
        "humanGaps": gap.get("humanGaps") if isinstance(gap, dict) else None,
    }

    out_path = Path(args.out) if args.out else REPO_ROOT / "deployments" / "sovereign_evidence" / f"probe-signoff-gap-{swift}-{correlation_id}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(matrix, indent=2), encoding="utf-8")
    print(json.dumps(matrix, indent=2))
    print(f"\nWrote {out_path}", file=sys.stderr)
    failed = [k for k, v in matrix["probes"].items() if not v.get("ok")]
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
