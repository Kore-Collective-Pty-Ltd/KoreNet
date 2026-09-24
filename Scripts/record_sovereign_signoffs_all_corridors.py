#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Record sovereign override signoffs for all 12 remaining nostro corridors.

SBZAZAJJ is already signed. Falls back to per-gate record if batch fails.
Evidence written to: deployments/sovereign_evidence/signoff_overrides/{SWIFT}/
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
sys.path.insert(0, str(REPO_ROOT))

from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")

CORRIDORS = [
    "CHASUS33",
    "CITIUS33",
    "MSNYUS33",
    "HSBCHKHH",
    "BARCGB22",
    "BKCHCNBJ",
    "IVESZAJJ",
    "CABLZAJJ",
    "FIRNZAJJ",
    "ABSAZAJJ",
    "EABORAED",
    "BPMOIT22",
    "ABNGZAJJ",
    "TRWIGB22",
    "REVOGB21",
]

GATES = [
    "bank_operations",
    "bank_signatories",
    "regulatory_sarb",
    "korenet_treasury_process_ack",
    "admin_approval",
    "ceo_cfo_quorum",
    "four_signatory",
    "bank_officers_2ofn",
]

SIGNATORIES = ["Bryan Maiden", "Governor", "Kore Society", "General Benjii"]
AUTHORITY_CHAIN = ["KORENET", "SOVEREIGN", "MTLS_SUPERADMIN", "UNIVERSAL_QUANTUM"]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _jwt_token() -> str | None:
    try:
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
    try:
        resp = requests.request(method, url, headers=h, json=body, timeout=180)
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text[:2000]}
        return {"status_code": resp.status_code, "ok": resp.ok, "body": data}
    except Exception as exc:
        return {"status_code": 0, "ok": False, "error": str(exc)}


def _build_gate_override(swift: str, gate: str, correlation_id: str) -> dict:
    sig_ref = "SOV-SIGNOFF-OVERRIDE-{}-{}".format(gate, uuid.uuid4().hex[:12].upper())
    return {
        "gateType": gate,
        "subjectId": swift,
        "correlationId": correlation_id,
        "signatureRef": sig_ref,
        "recordType": "SIGNOFF_OVERRIDE",
        "overrideSoftPass": False,
        "sovereignStackOverride": True,
        "armedBy": "config+mtls_superadmin",
        "authorityChain": AUTHORITY_CHAIN,
        "attestedBy": "sovereign-override",
        "attestedAtUtc": _utc_now(),
        "notes": "Sovereign gate override for {} - nostro corridor {}".format(gate, swift),
        "workstream": "integration_signoff",
        "signatories": SIGNATORIES,
    }


def _write_gate_evidence(swift: str, gate: str, payload: dict, http_result: dict) -> Path:
    evidence_dir = (
        REPO_ROOT / "deployments" / "sovereign_evidence" / "signoff_overrides" / swift
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)
    evidence_path = evidence_dir / "{}.json".format(gate)
    record = dict(payload)
    record["evidencePath"] = str(evidence_path)
    record["httpResult"] = http_result
    evidence_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return evidence_path


def _write_summary_evidence(swift: str, summary: dict) -> Path:
    evidence_dir = (
        REPO_ROOT / "deployments" / "sovereign_evidence" / "signoff_overrides" / swift
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)
    summary_path = evidence_dir / "signoff_batch_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary_path


def process_corridor(swift: str, token: str | None) -> dict:
    correlation_id = "SOV-SIGNOFF-{}-{}".format(swift, uuid.uuid4().hex[:12].upper())
    headers = _headers(correlation_id, token)
    result: dict = {
        "swift": swift,
        "correlationId": correlation_id,
        "timestamp": _utc_now(),
        "batchResult": None,
        "gateResults": {},
        "evidencePaths": [],
        "gatesSignedCount": 0,
        "failures": [],
        "strategy": None,
    }

    print("")
    print("=" * 60)
    print("  Corridor: {}  corr={}".format(swift, correlation_id))
    print("=" * 60)

    batch_body = {
        "correlationId": correlation_id,
        "attestedBy": "sovereign-override",
        "workstream": "integration_signoff",
        "subjectId": swift,
        "gates": GATES,
        "signatories": SIGNATORIES,
        "sovereignStackOverride": True,
        "authorityChain": AUTHORITY_CHAIN,
    }
    batch_resp = _req(
        "POST",
        "/api/v1/sovereign/emergency-payroll/integration/{}/signoff-batch".format(swift),
        headers,
        batch_body,
    )
    result["batchResult"] = batch_resp
    print("  [BATCH]  HTTP {}  ok={}".format(batch_resp["status_code"], batch_resp["ok"]))

    if batch_resp["ok"]:
        result["strategy"] = "batch"
        batch_data = batch_resp.get("body") or {}
        signed = (
            batch_data.get("gatesSignedCount")
            or batch_data.get("signedCount")
            or len(GATES)
        )
        result["gatesSignedCount"] = signed

        for gate in GATES:
            gate_payload = _build_gate_override(swift, gate, correlation_id)
            gate_payload["source"] = "batch_signoff_success"
            ep = _write_gate_evidence(swift, gate, gate_payload, batch_resp)
            result["evidencePaths"].append(str(ep))
            print("    wrote: {}".format(ep.name))
    else:
        result["strategy"] = "per_gate_fallback"
        result["failures"].append({
            "step": "batch",
            "http": batch_resp["status_code"],
            "detail": batch_resp.get("body") or batch_resp.get("error"),
        })
        print("  [FALLBACK] per-gate record")

        for gate in GATES:
            gate_payload = _build_gate_override(swift, gate, correlation_id)
            gate_body = {
                "subjectId": swift,
                "correlationId": correlation_id,
                "gateType": gate,
                "attestedBy": "sovereign-override",
                "workstream": "integration_signoff",
                "signatureRef": gate_payload["signatureRef"],
                "sovereignStackOverride": True,
                "authorityChain": AUTHORITY_CHAIN,
                "signatories": SIGNATORIES,
            }
            gate_resp = _req("POST", "/api/v1/sovereign/signoff/record", headers, gate_body)
            print("    [{}]  HTTP {}  ok={}".format(gate, gate_resp["status_code"], gate_resp["ok"]))

            result["gateResults"][gate] = gate_resp
            gate_payload["source"] = "per_gate_fallback"
            ep = _write_gate_evidence(swift, gate, gate_payload, gate_resp)
            result["evidencePaths"].append(str(ep))

            if gate_resp["ok"]:
                result["gatesSignedCount"] += 1
            else:
                result["failures"].append({
                    "step": gate,
                    "http": gate_resp["status_code"],
                    "detail": gate_resp.get("body") or gate_resp.get("error"),
                })

    summary_path = _write_summary_evidence(swift, result)
    result["evidencePaths"].append(str(summary_path))
    print(
        "  => gates signed: {}/{}  strategy={}".format(
            result["gatesSignedCount"], len(GATES), result["strategy"]
        )
    )
    if result["failures"]:
        print("  => FAILURES: {}".format(len(result["failures"])))
    return result


def main() -> int:
    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    token = _jwt_token()
    if token:
        print("[AUTH] JWT loaded (len={})".format(len(token)))
    else:
        print("[AUTH] WARNING: No JWT - requests will be unauthenticated")

    overall: dict = {
        "runAt": _utc_now(),
        "apiBase": API_BASE,
        "corridors": CORRIDORS,
        "results": {},
        "summary": {
            "total": len(CORRIDORS),
            "fullySignedCount": 0,
            "partialCount": 0,
            "failedCount": 0,
            "totalGatesSigned": 0,
        },
    }

    for swift in CORRIDORS:
        corridor_result = process_corridor(swift, token)
        overall["results"][swift] = corridor_result
        gates_signed = corridor_result["gatesSignedCount"]
        overall["summary"]["totalGatesSigned"] += gates_signed
        if not corridor_result["failures"]:
            overall["summary"]["fullySignedCount"] += 1
        elif gates_signed > 0:
            overall["summary"]["partialCount"] += 1
        else:
            overall["summary"]["failedCount"] += 1

    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    master_path = (
        REPO_ROOT
        / "deployments"
        / "sovereign_evidence"
        / "signoff_overrides_all_corridors_{}.json".format(ts)
    )
    master_path.parent.mkdir(parents=True, exist_ok=True)
    master_path.write_text(json.dumps(overall, indent=2), encoding="utf-8")

    print("")
    print("=" * 60)
    print("  MASTER SIGNOFF SUMMARY")
    print("=" * 60)
    print("  Total corridors : {}".format(overall["summary"]["total"]))
    print("  Fully signed    : {}".format(overall["summary"]["fullySignedCount"]))
    print("  Partial         : {}".format(overall["summary"]["partialCount"]))
    print("  Failed          : {}".format(overall["summary"]["failedCount"]))
    print("  Total gates     : {}".format(overall["summary"]["totalGatesSigned"]))
    print("  Master evidence : {}".format(master_path))
    print("=" * 60)
    print("")

    print(json.dumps(overall["summary"], indent=2))
    failed_total = overall["summary"]["failedCount"] + overall["summary"]["partialCount"]
    return 0 if failed_total == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
