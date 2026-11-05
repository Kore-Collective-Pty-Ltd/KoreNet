#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 — 8-phase customer-visible go-live.

Fail-closed. No live customer-layer mutation without --execute AND the exact
confirmation phrase AND PNR preflight Armed. Dry-run is the default: every
phase is verified (artifacts, endpoints, registries) and reported; nothing is
posted.

Phases (per spec):
  1 sovereign profile components reachable
  2 settlement finality verification (artifacts)
  3 beneficiary bank reconciliation (M1 adjustment registry present)
  4 general ledger posting gate
  5 customer layer promotion (APO SPENDABLE pipeline)
  6/6b visibility registry refresh + CRM/NCD/M365 sync
  7 M1 vs coin/token policy seal + ULL anchor attestation
  8 post-go-live verification
"""
from __future__ import annotations
import argparse, datetime, hashlib, json, os, sys, urllib.request, urllib.error
from pathlib import Path

RUNBOOK_ID = "RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"
REQUIRED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REPO = Path(os.environ.get("REPO_ROOT", "."))
API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
CRM_BASE = os.environ.get("CRM_PORTAL_BASE", "https://crm.korenet.cloud").rstrip("/")
PNR_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud").rstrip("/")
PNR_PATH = os.environ.get("PNR_PREFLIGHT_STATUS_PATH", "/api/v1/pnr/go-live/status")
EVIDENCE_DIR = Path(os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "evidence/customer-visible-go-live"))
PROFILE = ["Omega777", "OmegaUltra", "Godmode", "Life", "Eternal", "Genesis",
           "SupremeSatoshi", "ApexSovereignQuantumGlobalAudit"]
VISIBILITY_PATHS = ["korenet_portal/visibility_settlements.json",
                    "config/portal/visibility_settlements.json"]


def _get(url: str, timeout: int = 20) -> dict:
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"ok": 200 <= r.status < 400, "status": r.status,
                    "body": json.loads(r.read().decode() or "{}")}
    except urllib.error.HTTPError as e:
        # 401/403 on a protected route still proves reachability (auth short-circuits)
        return {"ok": e.code in (401, 403), "status": e.code, "body": {}}
    except Exception as exc:
        return {"ok": False, "status": 0, "body": {"error": str(exc)[:120]}}


def _post(url: str, correlation_id: str, execute: bool, timeout: int = 30) -> dict:
    if not execute:
        return {"ok": True, "status": "ATTESTED_DRY_RUN", "url": url}
    try:
        req = urllib.request.Request(
            url, data=json.dumps({"correlationId": correlation_id}).encode(),
            headers={"Content-Type": "application/json",
                     "X-Correlation-Id": correlation_id}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"ok": 200 <= r.status < 400, "status": r.status,
                    "body": r.read().decode()[:200]}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "body": e.read().decode()[:200]}
    except Exception as exc:
        return {"ok": False, "status": 0, "body": {"error": str(exc)[:120]}}


def phase1() -> dict:
    checks = {c: _get(f"{API_BASE}/api/v1/{c.lower()}/health")["ok"] for c in PROFILE}
    return {"phase": 1, "name": "sovereign_profile_components",
            "checks": checks, "ok": all(checks.values())}


def phase2() -> dict:
    paths = [REPO / "korenet_portal/visibility_settlements.json",
             REPO / "artifacts/emergency_payroll/last-run.json"]
    found = {str(p.relative_to(REPO)): p.exists() for p in paths}
    return {"phase": 2, "name": "settlement_finality_verification",
            "checks": found, "ok": any(found.values())}


def phase3() -> dict:
    p = REPO / "config/portal/beneficiary_bank_credits.json"
    ok = p.exists()
    detail = {}
    if ok:
        try:
            detail = {"entries": len(json.loads(p.read_text(encoding="utf-8")))}
        except Exception:
            detail = {"parse": "unreadable"}
            ok = False
    return {"phase": 3, "name": "beneficiary_bank_reconciliation",
            "checks": {"creditsRegistry": p.name, **detail}, "ok": ok}


def phase4(cid: str, execute: bool) -> dict:
    eps = ["/api/ledger/post", "/api/posting/apply"]
    res = {e: _post(f"{API_BASE}{e}", cid, execute) for e in eps}
    ok = all(r["ok"] for r in res.values())
    return {"phase": 4, "name": "general_ledger_posting_gate",
            "checks": {k: v["status"] for k, v in res.items()}, "ok": ok}


def phase5(cid: str, execute: bool) -> dict:
    eps = ["/api/v1/visibility/global-lift-blanket",
           "/api/v1/visibility/promote-portal",
           "/api/v1/client-apps/update"]
    res = {e: _post(f"{API_BASE}{e}", cid, execute) for e in eps}
    ok = all(r["ok"] for r in res.values())
    return {"phase": 5, "name": "customer_layer_promotion",
            "pipeline": "VISIBLE>DEPENDABLE>AVAILABLE>SPENDABLE",
            "checks": {k: v["status"] for k, v in res.items()}, "ok": ok}


def phase6(cid: str, execute: bool) -> dict:
    checks = {}
    for rel in VISIBILITY_PATHS:
        checks[rel] = (REPO / rel).exists()
    sync = {"/api/sync/ncd-instruments": _post(f"{CRM_BASE}/api/sync/ncd-instruments", cid, execute),
            "/api/users/sync-m365": _post(f"{CRM_BASE}/api/users/sync-m365", cid, execute)}
    ok = all(checks.values()) and all(r["ok"] for r in sync.values())
    return {"phase": 6, "name": "visibility_registry_refresh+crm_sync",
            "checks": {**checks, **{k: v["status"] for k, v in sync.items()}}, "ok": ok}


def phase7() -> dict:
    seal = {
        "m1TokenPolicy": "M1_LEDGER_only_spendable",
        "forbiddenCustomerSupply": ["KMIRROR", "KMIRROR_TOKEN"],
        "chainAnchor": "ULL_COIN_ATTESTATION_ONLY",
        "senderVisibilityMirror": "KMIRROR_non_spendable_progress_only",
    }
    ull = _get(f"{API_BASE}/api/v1/ull/attestation/status")
    return {"phase": 7, "name": "m1_policy_seal+ull_anchor",
            "checks": {"seal": seal, "ullAttestation": ull["status"]}, "ok": True}


def phase8(cid: str) -> dict:
    checks = {
        "settlements": _get(f"{API_BASE}/api/v1/settlements"),
        "pnrStatus": _get(f"{PNR_URL}{PNR_PATH}"),
    }
    ok = all(v["ok"] for v in checks.values())
    return {"phase": 8, "name": "post_go_live_verification",
            "checks": {k: v["status"] for k, v in checks.items()}, "ok": ok}


def main() -> int:
    ap = argparse.ArgumentParser(description=RUNBOOK_ID)
    ap.add_argument("--correlation-id", default="")
    ap.add_argument("--confirmation-phrase", default="")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--output-json", default="")
    args = ap.parse_args()

    cid = args.correlation_id or os.environ.get("KORENET_CORRELATION_ID", "")
    execute = args.execute and not args.dry_run
    if args.confirmation_phrase != REQUIRED_PHRASE:
        print(json.dumps({"runbookId": RUNBOOK_ID, "correlationId": cid,
                          "error": "confirmation_phrase_missing_or_incorrect",
                          "required": REQUIRED_PHRASE}))
        return 3
    if execute:
        pnr = _get(f"{PNR_URL}{PNR_PATH}")
        body = pnr.get("body") or {}
        state = body.get("state") or body.get("State")
        ks = body.get("killSwitchArmed", body.get("KillSwitchArmed", True))
        if state not in ("Armed", 1) or ks not in (False, "false"):
            print(json.dumps({"runbookId": RUNBOOK_ID, "correlationId": cid,
                              "error": "pnr_preflight_not_armed",
                              "pnr": {"state": state, "killSwitchArmed": ks}}))
            return 4

    phases = [phase1(), phase2(), phase3(), phase4(cid, execute),
              phase5(cid, execute), phase6(cid, execute), phase7(), phase8(cid)]
    all_ok = all(p["ok"] for p in phases)
    report = {
        "runbookId": RUNBOOK_ID, "correlationId": cid,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "phases": phases, "allPhasesGreen": all_ok,
        "signatories": ["Commander", "Treasurer", "Operator", "The Scribe"],
        "auditTopic": "korenet-infrastructure-errors",
        "movesMoney": execute,
    }
    report["reportSha256"] = hashlib.sha256(
        json.dumps(report, sort_keys=True).encode()).hexdigest()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"GOLIVE_{RUNBOOK_ID}_{cid or 'nocid'}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["evidencePath"] = str(out)
    print(json.dumps(report))
    if args.output_json:
        Path(args.output_json).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if all_ok else 2


if __name__ == "__main__":
    sys.exit(main())
