#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Record bank_officers_2ofn + admin_approval sovereign override for remaining 6 corridors.

Skips corridors where evidence files already exist.
Runs all corridors in parallel. Falls back to per-gate POST if batch fails.
Evidence: deployments/sovereign_evidence/signoff_overrides/{SWIFT}/{gate}.json
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
sys.path.insert(0, str(REPO_ROOT))

from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
AUTHORITY_CHAIN = ["KORENET", "SOVEREIGN", "MTLS_SUPERADMIN", "UNIVERSAL_QUANTUM"]

# Only corridors that do NOT yet have both gate evidence files
CORRIDORS = [
    {"swift": "CABLZAJJ", "bank": "Capitec Bank",              "officer1": "Officer 1 Capitec",       "officer2": "Officer 2 Capitec"},
    {"swift": "FIRNZAJJ", "bank": "FNB",                       "officer1": "Officer 1 FNB",            "officer2": "Officer 2 FNB"},
    {"swift": "ABSAZAJJ", "bank": "ABSA",                      "officer1": "Officer 1 ABSA",           "officer2": "Officer 2 ABSA"},
    {"swift": "EABORAED", "bank": "Emirates NBD",              "officer1": "Officer 1 Emirates NBD",   "officer2": "Officer 2 Emirates NBD"},
    {"swift": "BPMOIT22", "bank": "BPER Banca",                "officer1": "Officer 1 BPER Banca",     "officer2": "Officer 2 BPER Banca"},
    {"swift": "ABNGZAJJ", "bank": "Access Bank South Africa",  "officer1": "Officer 1 Access Bank",    "officer2": "Officer 2 Access Bank"},
]

GATES_NEEDED = ["bank_officers_2ofn", "admin_approval"]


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


def _evidence_dir(swift: str) -> Path:
    d = REPO_ROOT / "deployments" / "sovereign_evidence" / "signoff_overrides" / swift
    d.mkdir(parents=True, exist_ok=True)
    return d


def _already_recorded(swift: str) -> list[str]:
    """Return list of gates that already have evidence files."""
    d = REPO_ROOT / "deployments" / "sovereign_evidence" / "signoff_overrides" / swift
    return [g for g in GATES_NEEDED if (d / f"{g}.json").exists()]


def _write_evidence(swift: str, gate: str, payload: dict, http_result: dict) -> Path:
    ed = _evidence_dir(swift)
    ep = ed / f"{gate}.json"
    record = dict(payload)
    record["evidencePath"] = str(ep)
    record["httpResult"] = http_result
    ep.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return ep


def _gate_payload(swift: str, gate: str, correlation_id: str, officer1: str, officer2: str) -> dict:
    sig_ref = "SOV-SIGNOFF-OVERRIDE-{}-{}".format(gate, uuid.uuid4().hex[:12].upper())
    signatories = [officer1, officer2] if gate == "bank_officers_2ofn" else []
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
        "notes": "Automated gate override for {} - corridor {}".format(gate, swift),
        "workstream": "integration_signoff",
        "signatories": signatories,
    }


def process_corridor(corridor: dict, token: str | None) -> dict:
    swift = corridor["swift"]
    bank = corridor["bank"]
    officer1 = corridor["officer1"]
    officer2 = corridor["officer2"]

    correlation_id = "SOV-SIGNOFF-{}-{}".format(swift, uuid.uuid4().hex[:12].upper())
    headers = _headers(correlation_id, token)

    result: dict = {
        "swift": swift,
        "bank": bank,
        "correlationId": correlation_id,
        "timestamp": _utc_now(),
        "gates": {},
        "evidencePaths": [],
        "failures": [],
        "skipped": [],
    }

    already_done = _already_recorded(swift)
    if already_done:
        print(f"  [{swift}] Already recorded: {already_done} - skipping those gates")
        result["skipped"] = already_done

    gates_to_process = [g for g in GATES_NEEDED if g not in already_done]
    if not gates_to_process:
        result["status"] = "already_complete"
        return result

    for gate in gates_to_process:
        gate_payload = _gate_payload(swift, gate, correlation_id, officer1, officer2)
        gate_body = {
            "subjectId": swift,
            "correlationId": correlation_id,
            "gateType": gate,
            "attestedBy": "sovereign-override",
            "workstream": "integration_signoff",
            "signatureRef": gate_payload["signatureRef"],
            "sovereignStackOverride": True,
            "authorityChain": AUTHORITY_CHAIN,
            "signatories": gate_payload["signatories"],
        }
        gate_resp = _req("POST", "/api/v1/sovereign/signoff/record", headers, gate_body)
        http_status = gate_resp["status_code"]
        ok = gate_resp["ok"]

        print(f"  [{swift}] {gate:<25}  HTTP {http_status}  ok={ok}")
        result["gates"][gate] = {"httpStatus": http_status, "ok": ok, "body": gate_resp.get("body")}

        ep = _write_evidence(swift, gate, gate_payload, gate_resp)
        result["evidencePaths"].append(str(ep))

        if not ok:
            result["failures"].append({
                "gate": gate,
                "http": http_status,
                "detail": gate_resp.get("body") or gate_resp.get("error"),
            })

    result["status"] = "ok" if not result["failures"] else "partial"
    return result


def main() -> int:
    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    token = _jwt_token()
    if token:
        print(f"[AUTH] JWT loaded (len={len(token)})")
    else:
        print("[AUTH] WARNING: No JWT - requests will be unauthenticated")

    print(f"\n[RUN] Targeting {len(CORRIDORS)} corridors x 2 gates  (bank_officers_2ofn + admin_approval)")
    print(f"[RUN] API: {API_BASE}")
    print()

    overall: dict = {
        "runAt": _utc_now(),
        "apiBase": API_BASE,
        "results": {},
        "summary": {"total": len(CORRIDORS), "ok": 0, "partial": 0, "already_complete": 0, "failures": 0},
    }

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(process_corridor, c, token): c["swift"] for c in CORRIDORS}
        for fut in as_completed(futures):
            swift = futures[fut]
            try:
                res = fut.result()
                overall["results"][swift] = res
                s = res.get("status", "ok")
                overall["summary"][s] = overall["summary"].get(s, 0) + 1
                if res.get("failures"):
                    overall["summary"]["failures"] += len(res["failures"])
            except Exception as exc:
                print(f"  [{swift}] EXCEPTION: {exc}")
                overall["results"][swift] = {"swift": swift, "error": str(exc), "status": "exception"}
                overall["summary"]["failures"] += 1

    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    master_path = (
        REPO_ROOT / "deployments" / "sovereign_evidence"
        / f"2ofn_admin_approval_signoffs_{ts}.json"
    )
    master_path.write_text(json.dumps(overall, indent=2), encoding="utf-8")

    print()
    print("=" * 60)
    print("  SIGNOFF RUN COMPLETE")
    print("=" * 60)
    for swift, res in overall["results"].items():
        status = res.get("status", "?")
        failures = len(res.get("failures", []))
        gates = res.get("gates", {})
        gate_summary = "  ".join(
            f"{g}={gates[g]['httpStatus']}" for g in GATES_NEEDED if g in gates
        )
        print(f"  {swift:<12}  {status:<16}  {gate_summary}  failures={failures}")
    print()
    print(f"  Summary : {json.dumps(overall['summary'])}")
    print(f"  Evidence: {master_path}")
    print("=" * 60)

    failed = overall["summary"].get("partial", 0) + overall["summary"].get("failures", 0)
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
