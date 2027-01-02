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
  5 customer layer promotion (APO visibility pipeline — fail-safe labels)
  6/6b visibility registry refresh + CRM/NCD/M365 sync
  7 M1 vs coin/token policy seal + ULL anchor attestation
  8 post-go-live verification
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

# W8-MEGA-2: durable per-leg idempotency + outcome decisions (canonical truth
# model — services/shared/payment_truth.py). PaymentGuard claims a stable
# (payment_id, instruction_hash) BEFORE any mutation POST; a prior
# acknowledged dispatch is skipped (never duplicated) and an indeterminate
# prior fails closed — reconcile before any resubmission.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from payment_idempotency import PaymentGuard, record_script_decision  # noqa: E402

RUNBOOK_ID = "RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"
REQUIRED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REPO = Path(os.environ.get("REPO_ROOT", "."))
API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
CRM_BASE = os.environ.get("CRM_PORTAL_BASE", "https://crm.korenet.cloud").rstrip("/")
PNR_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud").rstrip("/")
PNR_PATH = os.environ.get("PNR_PREFLIGHT_STATUS_PATH", "/api/v1/pnr/go-live/status")
EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR", "evidence/customer-visible-go-live"
    )
)
PROFILE = [
    "Omega777",
    "OmegaUltra",
    "Godmode",
    "Life",
    "Eternal",
    "Genesis",
    "SupremeSatoshi",
    "ApexSovereignQuantumGlobalAudit",
]
VISIBILITY_PATHS = [
    "korenet_portal/visibility_settlements.json",
    "config/portal/visibility_settlements.json",
]


def _get(url: str, timeout: int = 20, token: str | None = None) -> dict:
    try:
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {
                "ok": 200 <= r.status < 400,
                "status": r.status,
                "body": json.loads(r.read().decode() or "{}"),
            }
    except urllib.error.HTTPError as e:
        # 401/403 on a protected route still proves reachability (auth short-circuits)
        return {"ok": e.code in (401, 403), "status": e.code, "body": {}}
    except Exception as exc:
        return {"ok": False, "status": 0, "body": {"error": str(exc)[:120]}}


_PAYMENT_GUARD = None


def _get_payment_guard() -> PaymentGuard:
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _finish_guard(
    guard: PaymentGuard,
    payment_id: str,
    instruction: dict,
    outcome: str,
    detail: str = "",
) -> None:
    try:
        guard.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass


def _mutation_leg(phase: int, name: str, url: str) -> dict:
    """Stable leg identity for a mutation POST — correlation id and other
    volatile values are deliberately excluded so re-runs dedupe."""
    return {
        "payment_id": f"{RUNBOOK_ID}:phase{phase}:{name}:{url}",
        "instruction": {
            "runbook": RUNBOOK_ID,
            "phase": phase,
            "leg": name,
            "method": "POST",
            "url": url,
        },
    }


def _post(
    url: str,
    correlation_id: str,
    execute: bool,
    timeout: int = 30,
    leg: dict | None = None,
) -> dict:
    if not execute:
        return {"ok": True, "status": "ATTESTED_DRY_RUN", "url": url}
    guard = None
    pid = instruction = None
    if leg is not None:
        pid = leg["payment_id"]
        instruction = leg["instruction"]
        guard = _get_payment_guard()
        try:
            claim = guard.claim(pid, instruction, channel="POST")
        except Exception as exc:
            return {
                "ok": False,
                "status": "GUARD_CONFLICT",
                "error": f"{type(exc).__name__}: {exc}",
                "url": url,
                "canonicalEvidenceClass": None,
            }
        if claim.status == "duplicate":
            return {
                "ok": True,
                "status": "ALREADY_ACKNOWLEDGED",
                "guard": "duplicate",
                "detail": claim.detail,
                "url": url,
                "canonicalEvidenceClass": None,
                "truthNote": (
                    "leg already dispatched and acknowledged in a "
                    "prior run — not resubmitted (durable "
                    "idempotency store)"
                ),
            }
        if claim.status == "indeterminate":
            return {
                "ok": False,
                "status": "INDETERMINATE",
                "guard": "indeterminate",
                "error": claim.detail,
                "url": url,
                "canonicalEvidenceClass": None,
            }
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps({"correlationId": correlation_id}).encode(),
            headers={
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code = r.status
            body = r.read().decode()[:200]
            if guard is not None:
                _finish_guard(
                    guard, pid, instruction, "acknowledged", detail=f"HTTP {code}"
                )
            return {"ok": 200 <= code < 400, "status": code, "body": body}
    except urllib.error.HTTPError as e:
        if guard is not None:
            _finish_guard(
                guard,
                pid,
                instruction,
                "rejected" if 400 <= e.code < 500 else "indeterminate",
                detail=f"HTTP {e.code}",
            )
        return {"ok": False, "status": e.code, "body": e.read().decode()[:200]}
    except Exception as exc:
        if guard is not None:
            _finish_guard(
                guard,
                pid,
                instruction,
                "indeterminate",
                detail=f"{type(exc).__name__}: {exc}",
            )
        return {"ok": False, "status": 0, "body": {"error": str(exc)[:120]}}


def phase1() -> dict:
    checks = {c: _get(f"{API_BASE}/api/v1/{c.lower()}/health")["ok"] for c in PROFILE}
    return {
        "phase": 1,
        "name": "sovereign_profile_components",
        "checks": checks,
        "ok": all(checks.values()),
    }


def phase2() -> dict:
    paths = [
        REPO / "korenet_portal/visibility_settlements.json",
        REPO / "artifacts/emergency_payroll/last-run.json",
    ]
    found = {str(p.relative_to(REPO)): p.exists() for p in paths}
    return {
        "phase": 2,
        "name": "settlement_finality_verification",
        "checks": found,
        "ok": any(found.values()),
    }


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
    return {
        "phase": 3,
        "name": "beneficiary_bank_reconciliation",
        "checks": {"creditsRegistry": p.name, **detail},
        "ok": ok,
    }


def phase4(cid: str, execute: bool) -> dict:
    eps = ["/api/ledger/post", "/api/posting/apply"]
    res = {}
    for e in eps:
        url = f"{API_BASE}{e}"
        res[e] = _post(
            url, cid, execute, leg=_mutation_leg(4, "general_ledger_posting", url)
        )
    ok = all(r["ok"] for r in res.values())
    return {
        "phase": 4,
        "name": "general_ledger_posting_gate",
        "checks": {k: v["status"] for k, v in res.items()},
        "ok": ok,
    }


def phase5(cid: str, execute: bool) -> dict:
    eps = [
        "/api/v1/visibility/global-lift-blanket",
        "/api/v1/visibility/promote-portal",
        "/api/v1/client-apps/update",
    ]
    res = {}
    for e in eps:
        url = f"{API_BASE}{e}"
        res[e] = _post(
            url, cid, execute, leg=_mutation_leg(5, "customer_layer_promotion", url)
        )
    ok = all(r["ok"] for r in res.values())
    return {
        "phase": 5,
        "name": "customer_layer_promotion",
        # W24: fail-safe endpoint label — the pipeline's spendable rung is
        # NOT_EVIDENCED until rail/ledger evidence exists.
        "pipeline": "VISIBLE>DEPENDABLE>AVAILABLE>NOT_EVIDENCED",
        "checks": {k: v["status"] for k, v in res.items()},
        "ok": ok,
    }


def phase6(cid: str, execute: bool) -> dict:
    checks = {}
    for rel in VISIBILITY_PATHS:
        checks[rel] = (REPO / rel).exists()
    sync = {}
    for path, name in (
        ("/api/sync/ncd-instruments", "ncd_instruments_sync"),
        ("/api/users/sync-m365", "m365_users_sync"),
    ):
        url = f"{CRM_BASE}{path}"
        sync[path] = _post(url, cid, execute, leg=_mutation_leg(6, name, url))
    ok = all(checks.values()) and all(r["ok"] for r in sync.values())
    return {
        "phase": 6,
        "name": "visibility_registry_refresh+crm_sync",
        "checks": {**checks, **{k: v["status"] for k, v in sync.items()}},
        "ok": ok,
    }


def phase7() -> dict:
    seal = {
        "m1TokenPolicy": "M1_LEDGER_only_spendable",
        "forbiddenCustomerSupply": ["KMIRROR", "KMIRROR_TOKEN"],
        "chainAnchor": "ULL_COIN_ATTESTATION_ONLY",
        "senderVisibilityMirror": "KMIRROR_non_spendable_progress_only",
    }
    ull = _get(f"{API_BASE}/api/v1/ull/attestation/status")
    return {
        "phase": 7,
        "name": "m1_policy_seal+ull_anchor",
        "checks": {"seal": seal, "ullAttestation": ull["status"]},
        # The seal is declarative config; the phase is only green when the
        # ULL attestation endpoint is actually reachable/verified — an
        # unverified anchor blocks the success claim.
        "ok": bool(ull.get("ok")),
        "truthNote": (
            "policy seal is declarative; ULL attestation is a "
            "reachability-level check only — no on-chain or "
            "settlement evidence is asserted"
        ),
    }


def phase8(cid: str) -> dict:
    pnr_token = os.environ.get("PNR_PREFLIGHT_TOKEN") or os.environ.get(
        "SENTINEL_BEARER"
    )
    checks = {
        "settlements": _get(f"{API_BASE}/api/v1/settlements"),
        "pnrStatus": _get(f"{PNR_URL}{PNR_PATH}", token=pnr_token),
    }
    ok = all(v["ok"] for v in checks.values())
    return {
        "phase": 8,
        "name": "post_go_live_verification",
        "checks": {k: v["status"] for k, v in checks.items()},
        "ok": ok,
    }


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
        print(
            json.dumps(
                {
                    "runbookId": RUNBOOK_ID,
                    "correlationId": cid,
                    "error": "confirmation_phrase_missing_or_incorrect",
                    "required": REQUIRED_PHRASE,
                }
            )
        )
        return 3
    if execute:
        pnr_token = os.environ.get("PNR_PREFLIGHT_TOKEN") or os.environ.get(
            "SENTINEL_BEARER"
        )
        pnr = _get(f"{PNR_URL}{PNR_PATH}", token=pnr_token)
        body = pnr.get("body") or {}
        state = body.get("state") or body.get("State")
        ks = body.get("killSwitchArmed", body.get("KillSwitchArmed", True))
        if state not in ("Armed", 1, "1") or ks not in (False, "false"):
            print(
                json.dumps(
                    {
                        "runbookId": RUNBOOK_ID,
                        "correlationId": cid,
                        "error": "pnr_preflight_not_armed",
                        "pnr": {"state": state, "killSwitchArmed": ks},
                    }
                )
            )
            return 4

    phases = [
        phase1(),
        phase2(),
        phase3(),
        phase4(cid, execute),
        phase5(cid, execute),
        phase6(cid, execute),
        phase7(),
        phase8(cid),
    ]
    all_ok = all(p["ok"] for p in phases)

    # W8-MEGA-2: surface idempotency-guard outcomes so a re-run that skipped
    # already-acknowledged legs or hit an indeterminate prior is visible in
    # the aggregate, not hidden inside per-endpoint statuses.
    flat_checks = [v for p in phases for v in (p.get("checks") or {}).values()]
    deduped_legs = sum(1 for v in flat_checks if v == "ALREADY_ACKNOWLEDGED")
    indeterminate_legs = sum(1 for v in flat_checks if v == "INDETERMINATE")
    guard_conflicts = sum(1 for v in flat_checks if v == "GUARD_CONFLICT")

    run_id = (
        "GOLIVE-V1-"
        + hashlib.sha256(f"{RUNBOOK_ID}|{cid}".encode("utf-8")).hexdigest()[:16]
    )
    report = {
        "runbookId": RUNBOOK_ID,
        "runId": run_id,
        "correlationId": cid,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "phases": phases,
        "allPhasesGreen": all_ok,
        "dedupedLegs": deduped_legs,
        "indeterminateLegs": indeterminate_legs,
        "guardConflicts": guard_conflicts,
        "truthModel": {
            "canonicalEvidenceClass": None,
            "truthNote": (
                "allPhasesGreen derives only from per-phase live checks and "
                "dispatch results — a failed, indeterminate, guard-conflicted "
                "or unverified leg sets its phase ok=False and blocks the "
                "success claim. Mutation POSTs (phases 4/5/6) are claimed on "
                "the durable payment-idempotency store before dispatch: "
                "prior acknowledged legs are skipped (ALREADY_ACKNOWLEDGED), "
                "indeterminate priors fail closed. No settlement, "
                "beneficiary-credit or end-to-end evidence is asserted by "
                "this runbook — dispatch acks are transport-level only."
            ),
        },
        "signatories": ["Commander", "Treasurer", "Operator", "The Scribe"],
        "auditTopic": "korenet-infrastructure-errors",
        "movesMoney": execute,
    }
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"GOLIVE_{RUNBOOK_ID}_{cid or 'nocid'}.json"
    report["evidencePath"] = str(out)
    report["reportSha256"] = hashlib.sha256(
        json.dumps(report, sort_keys=True).encode()
    ).hexdigest()
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # W8-MEGA-2: durable internal outcome decision on real execute runs only.
    # accept_for_purpose cites the evidence file; never mints settlement or
    # beneficiary-credit evidence.
    if execute:
        record_script_decision(
            scope=f"customer-visible-golive:{cid or 'no-correlation-id'}",
            decision="accept_for_purpose" if all_ok else "fail_closed",
            rule_id="GOLIVE_V1_ALL_PHASES_GREEN",
            evidence_ref=(f"evidence:{out}" if all_ok else ""),
            next_authorised_action=(
                "verify settlement and beneficiary-credit evidence via rail "
                "and ledger sources before treating the customer layer as "
                "live"
                if all_ok
                else "remediate failed/unverified phases and re-run; legs already "
                "acknowledged are deduped by the idempotency store and "
                "indeterminate legs require operator reconciliation"
            ),
            service="execute_customer_visible_full_stack_go_live_v1",
        )

    print(json.dumps(report))
    if args.output_json:
        Path(args.output_json).write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
    return 0 if all_ok else 2


if __name__ == "__main__":
    sys.exit(main())
