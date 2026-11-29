#!/usr/bin/env python3
"""Promote emergency payroll into the customer-account visible layer (omega777 godmode eternal).

Actions:
  1. Enrich visibility registry with customerId, reconciliation, spendable M1
  2. POST global visibility lift + portal promotion (omega777 eternal profile)
  3. POST customer-layer balance updates (/api/v1/client-apps/update) per employee
  4. Refresh portal ConfigMap in-cluster
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RUNBOOK_ID = "EPR-RB-20260607211128-BCB3D24B"

# Canonical settlement-truth controls (BYPASS remediation H4): internal
# KoreNet settlement is NEVER equated to beneficiary bank credit. Every
# customer-layer promotion is routed through a KoreID-chained
# InternalOutcomeDecision; employees without authenticated beneficiary-credit
# evidence are marked NOT_EVIDENCED and their spendable balance is never
# posted (fail closed).
_SHARED = REPO / "services" / "shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))
# Scripts dir for the canonical payment idempotency / durable decision helpers.
_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))
try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover - fail closed at runtime
    _pt = None

# W7-FAB: (a) outcome decisions are DURABLE — record_script_decision appends
# the KoreID-chained InternalOutcomeDecision to the JSONL decision log, not
# just in-process memory; (b) each customer-layer balance post is claimed
# under a durable (payment_id, instruction_hash) idempotency guard keyed on
# the settlement koreId so a rerun cannot double-post.
try:
    from payment_idempotency import (  # noqa: E402
        PaymentGuard,
        record_script_decision,
    )
except ImportError:  # pragma: no cover - fail closed at runtime
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]

_DECIDER = "script:promote_emergency_payroll_customer_layer_omega777"
_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD
SOVEREIGN_PROFILE = "OMEGA ULTRA omega777 godmode eternal life genesis satoshi"
VISIBILITY_REGISTRY_PATHS = [
    REPO / "korenet_portal" / "visibility_settlements.json",
    REPO / "config" / "portal" / "visibility_settlements.json",
]
CREDITS_PATH = REPO / "config" / "portal" / "beneficiary_bank_credits.json"
LAST_RUN_PATH = REPO / "artifacts" / "emergency_payroll" / "last-run.json"
EMPLOYEES_PATH = REPO / "_all_employees_extracted.json"
EVIDENCE_ROOT = REPO / "deployments" / "sovereign_evidence" / "emergency_payroll" / RUNBOOK_ID


def _money(value: Decimal | float | str) -> float:
    return float(
        Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    )


def _http(
    method: str,
    url: str,
    body: dict | None = None,
    headers: dict | None = None,
) -> tuple[int, object]:
    hdrs = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode()
            try:
                return resp.status, json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                return resp.status, raw[:500]
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode() if exc.fp else str(exc)
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, raw[:500]
    except Exception as exc:
        return 0, str(exc)


def _load_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _employee_index() -> dict[str, dict]:
    rows = _load_json(EMPLOYEES_PATH)
    return {str(r["employee_id"]): r for r in rows}


def _epr_prefix(emp_id: str) -> str:
    return f"EPR-{RUNBOOK_ID}-{emp_id}"


def _build_reconciliation(
    *,
    emp_id: str,
    settled: float,
    currency: str,
    employee: dict,
    credits: dict[str, dict],
    uetr: str | None,
) -> dict:
    override = credits.get(emp_id)
    settled_d = Decimal(str(settled)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if override:
        bank_credit = Decimal(str(override.get("bankCreditReported") or 0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        status = "PARTIAL_BANK_CREDIT" if bank_credit < settled_d else "FULL_BANK_CREDIT"
        source = str(override.get("source") or "BENEFICIARY_BANK_LEDGER")
        evidence = str(override.get("evidence") or "operator_reported")
        notes = str(override.get("notes") or "Partial beneficiary bank credit recorded.")
    else:
        # FAIL CLOSED (BYPASS H4): no partial bank credit recorded means NO
        # authenticated beneficiary-credit evidence exists. Internal KoreNet
        # settlement is never equated to beneficiary bank credit — the
        # promotion is blocked and available_m1 is 0.
        bank_credit = Decimal("0.00")
        status = "NOT_EVIDENCED"
        source = "NO_BENEFICIARY_CREDIT_EVIDENCE"
        evidence = "none"
        notes = (
            "No authenticated beneficiary bank credit evidence; customer-layer "
            "spendable promotion blocked (fail-closed)."
        )

    outstanding = (settled_d - bank_credit).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    m1_reduced = bank_credit if status == "PARTIAL_BANK_CREDIT" else Decimal("0.00")
    if status == "NOT_EVIDENCED":
        available_m1 = Decimal("0.00")
    else:
        available_m1 = outstanding if status == "PARTIAL_BANK_CREDIT" else settled_d

    return {
        "status": status,
        "settled_amount": _money(settled_d),
        "beneficiary_bank_credit": _money(bank_credit),
        "outstanding_balance": _money(outstanding),
        "available_m1": _money(available_m1),
        "m1_reduced_by": _money(m1_reduced),
        "currency": currency,
        "beneficiary_account": employee.get("account_number"),
        "beneficiary_bic": employee.get("bic"),
        "bank_name": employee.get("bank_name"),
        "source": source,
        "evidence": evidence,
        "notes": notes,
        "uetr": uetr,
        "employeeId": emp_id,
    }


def _enrich_epr_settlement(
    entry: dict,
    employee: dict,
    credits: dict[str, dict],
    *,
    customer_layer_posted: bool = True,
) -> dict:
    emp_id = str(employee.get("employee_id") or "")
    recon = _build_reconciliation(
        emp_id=emp_id,
        settled=float(entry.get("amount") or employee.get("salary") or 0),
        currency=str(entry.get("currency") or employee.get("currency") or "USD").upper(),
        employee=employee,
        credits=credits,
        uetr=entry.get("uetr"),
    )
    spendable = recon["available_m1"]
    evidenced = recon.get("status") != "NOT_EVIDENCED"
    # Fail closed: unevidenced settlements are visible as PENDING_EVIDENCE,
    # never SPENDABLE, and carry a zero spendable amount.
    visibility_state = "NOT_EVIDENCED" if evidenced else "PENDING_EVIDENCE"
    apo_state = "NOT_EVIDENCED" if evidenced else "PENDING_EVIDENCE"
    customer_layer = (
        ("PROMOTED" if customer_layer_posted else "PENDING")
        if evidenced
        else "BLOCKED"
    )
    enriched = dict(entry)
    enriched.update(
        {
            "customerId": emp_id,
            "customerEmail": employee.get("email"),
            "customerAccount": employee.get("account_number"),
            "visibilityState": visibility_state,
            "portalVisibility": "FULLY_VISIBLE" if evidenced else "LIMITED",
            "status": "NOT_EVIDENCED" if evidenced else "PENDING_EVIDENCE",
            "spendableAmount": spendable if evidenced else 0.0,
            "customerVisible": bool(evidenced),
            "customerLayerPosted": customer_layer_posted and evidenced,
            "visibilityLift": {
                "profile": SOVEREIGN_PROFILE,
                "mode": "OMEGA777_GODMODE_ETERNAL",
                "apoState": apo_state,
                # W24: fail-safe endpoint — no SPENDABLE claim without
                # authenticated beneficiary-credit evidence.
                "pipeline": "VISIBLE->DEPENDABLE->AVAILABLE->NOT_EVIDENCED",
                "liftedAt": datetime.now(timezone.utc).isoformat(),
                "customerLayer": customer_layer,
            },
            "reconciliation": recon,
        }
    )
    if not enriched.get("koreId"):
        enriched["koreId"] = enriched.get("reference") or _epr_prefix(emp_id)
    if not enriched.get("reference"):
        enriched["reference"] = enriched["koreId"]
    return enriched


def _load_credits() -> dict[str, dict]:
    if not CREDITS_PATH.is_file():
        return {}
    data = _load_json(CREDITS_PATH)
    out: dict[str, dict] = {}
    for item in data.get("credits") or []:
        emp = str(item.get("employeeId") or item.get("beneficiaryId") or "").strip()
        if emp:
            out[emp] = item
    return out


def refresh_visibility_registry(*, dry_run: bool) -> dict:
    employees = _employee_index()
    credits = _load_credits()
    last_run = _load_json(LAST_RUN_PATH)
    payroll_rows = last_run.get("4_employee_payment_summary") or []

    existing: dict[str, dict] = {}
    for path in VISIBILITY_REGISTRY_PATHS:
        if path.is_file():
            data = _load_json(path)
            for item in data.get("settlements") or []:
                key = str(item.get("reference") or item.get("koreId") or "")
                if key:
                    existing[key] = item
            break

    epr_keys = set()
    enriched_payroll: list[dict] = []
    for row in payroll_rows:
        emp_id = str(row.get("beneficiary_id") or "")
        employee = employees.get(emp_id, {"employee_id": emp_id})
        ref = _epr_prefix(emp_id)
        epr_keys.add(ref)
        base = existing.get(ref) or {
            "reference": ref,
            "koreId": ref,
            "amount": row.get("amount"),
            "currency": row.get("currency"),
            "beneficiary": employee.get("full_name") or emp_id,
            "bank": row.get("rail", "Treasury"),
            "status": "NOT_EVIDENCED",
            # W24: unevidenced default must not claim FULLY_VISIBLE.
            "portalVisibility": "LIMITED",
            "settlement_time": "2026-06-08T16:15:45Z",
        }
        enriched_payroll.append(_enrich_epr_settlement(base, employee, credits))

    non_payroll = [
        item
        for key, item in existing.items()
        if key not in epr_keys and not str(key).startswith(f"EPR-{RUNBOOK_ID}")
    ]

    registry = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "source": "omega777-godmode-eternal-customer-layer",
        "runbookId": RUNBOOK_ID,
        "sovereignProfile": SOVEREIGN_PROFILE,
        "count": len(enriched_payroll) + len(non_payroll),
        "payrollEmployeeCount": len(enriched_payroll),
        "settlements": enriched_payroll + non_payroll,
    }

    if not dry_run:
        for path in VISIBILITY_REGISTRY_PATHS:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(registry, indent=2), encoding="utf-8")

    partial = sum(
        1
        for s in enriched_payroll
        if (s.get("reconciliation") or {}).get("status") == "PARTIAL_BANK_CREDIT"
    )
    not_evidenced = sum(
        1
        for s in enriched_payroll
        if (s.get("reconciliation") or {}).get("status") == "NOT_EVIDENCED"
    )
    return {
        "registryPath": str(VISIBILITY_REGISTRY_PATHS[0]),
        "totalSettlements": registry["count"],
        "payrollEmployees": len(enriched_payroll),
        "partialBankCreditCount": partial,
        "notEvidencedCount": not_evidenced,
        "withCustomerId": sum(1 for s in enriched_payroll if s.get("customerId")),
    }


def promote_visibility(api_base: str, *, dry_run: bool) -> dict:
    correlation_id = f"OMEGA777-ETERNAL-{uuid.uuid4().hex[:12].upper()}"
    results: dict[str, object] = {"correlationId": correlation_id, "steps": []}

    global_body = {
        "koreId": "",
        "uetr": "",
        "scope": "GLOBAL",
        "sovereignProfile": SOVEREIGN_PROFILE,
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "mode": "OMEGA777_GODMODE_ETERNAL",
    }
    for step, path in (
        ("global_lift_blanket", "/api/v1/visibility/global-lift-blanket"),
        ("promote_portal", "/api/v1/visibility/promote-portal"),
    ):
        url = f"{api_base.rstrip('/')}{path}"
        if dry_run:
            results["steps"].append({"step": step, "url": url, "dryRun": True})
            continue
        code, body = _http("POST", url, global_body)
        results["steps"].append({"step": step, "httpStatus": code, "body": body})

    eternal_url = f"{api_base.rstrip('/')}/api/bank-documentation/omega777/eternal-package"
    if dry_run:
        results["steps"].append({"step": "omega777_eternal_package", "url": eternal_url, "dryRun": True})
    else:
        code, body = _http(
            "POST",
            eternal_url,
            {
                "operation": "customer-layer-visibility-lift",
                "runbookId": RUNBOOK_ID,
                "sovereignProfile": SOVEREIGN_PROFILE,
                "correlationId": correlation_id,
            },
        )
        results["steps"].append(
            {"step": "omega777_eternal_package", "httpStatus": code, "body": body}
        )

    return results


def post_customer_layer(
    api_base: str,
    settlements: list[dict],
    *,
    dry_run: bool,
    limit: int | None,
    internal_api_base: str | None = None,
) -> dict:
    posted = 0
    failed = 0
    blocked = 0
    duplicates = 0
    indeterminate = 0
    guard_refused = 0
    samples: list[dict] = []
    targets = settlements[:limit] if limit else settlements
    api_roots = [api_base.rstrip("/")]
    if internal_api_base:
        api_roots.append(internal_api_base.rstrip("/"))

    if not dry_run and PaymentGuard is None:
        # Fail closed: without the durable idempotency guard a rerun could
        # double-post customer-layer balances — refuse to post at all.
        return {
            "posted": 0,
            "failed": 0,
            "blocked": 0,
            "duplicates": 0,
            "indeterminate": 0,
            "guardRefused": len(targets),
            "attempted": len(targets),
            "samples": [
                {
                    "error": "payment_idempotency unavailable — "
                    "customer-layer posts refused (fail-closed)"
                }
            ],
        }

    for item in targets:
        emp_id = str(item.get("customerId") or "")
        if not emp_id.startswith("EMP-"):
            continue
        recon = item.get("reconciliation") or {}
        # FAIL CLOSED (BYPASS H4): never post a spendable balance for a
        # settlement without authenticated beneficiary-credit evidence.
        if recon.get("status") == "NOT_EVIDENCED":
            blocked += 1
            item["customerLayerPosted"] = False
            if len(samples) < 8:
                samples.append(
                    {
                        "employeeId": emp_id,
                        "blocked": "NOT_EVIDENCED",
                        "reason": "no authenticated beneficiary bank credit evidence",
                    }
                )
            continue
        amount = recon.get("available_m1") or item.get("spendableAmount") or item.get("amount")
        account = item.get("customerAccount") or recon.get("beneficiary_account") or emp_id
        body = {
            "transactionKoreId": item.get("koreId") or item.get("reference"),
            "updateType": "BALANCE_UPDATE",
            "clientApps": ["KoreNetMobile", "KoreNetWeb", "KoreNetAPI"],
            "sovereignProfile": SOVEREIGN_PROFILE,
            "balanceUpdate": {
                "account": str(account),
                "amount": float(amount or 0),
                "currency": str(item.get("currency") or "USD").upper(),
                "status": "NOT_EVIDENCED",
            },
        }
        # W7-FAB: durable idempotency claim BEFORE any balance post.
        # payment_id is stable per (runbook, employee, settlement koreId);
        # the instruction hash covers the full update body, so a replay is a
        # DUPLICATE and a mutated body is a PaymentConflict — both fail closed.
        guard_payment_id = (
            f"{RUNBOOK_ID}:client-layer:{emp_id}:"
            f"{item.get('koreId') or item.get('reference') or 'unkeyed'}"
        )
        guard_claim = None
        if not dry_run:
            try:
                guard_claim = _get_payment_guard().claim(
                    guard_payment_id, body, channel="client-apps/update")
            except Exception as exc:
                guard_claim = {"_claim_error": f"{type(exc).__name__}: {exc}"}
            if isinstance(guard_claim, dict):
                # claim() raised (e.g. PaymentConflict) — fail closed, no post.
                guard_refused += 1
                item["customerLayerPosted"] = False
                if len(samples) < 8:
                    samples.append(
                        {
                            "employeeId": emp_id,
                            "guardRefused": guard_claim["_claim_error"],
                        }
                    )
                continue
            if guard_claim.status == "duplicate":
                duplicates += 1
                item["customerLayerPosted"] = True
                item["customerLayerDuplicate"] = True
                if len(samples) < 8:
                    samples.append(
                        {
                            "employeeId": emp_id,
                            "duplicate": True,
                            "detail": guard_claim.detail,
                        }
                    )
                continue
            if guard_claim.status == "indeterminate":
                # Prior attempt outcome unknown — NEVER auto-resubmit.
                indeterminate += 1
                item["customerLayerPosted"] = False
                item["customerLayerIndeterminate"] = True
                if len(samples) < 8:
                    samples.append(
                        {
                            "employeeId": emp_id,
                            "indeterminate": True,
                            "detail": guard_claim.detail,
                        }
                    )
                continue

        success = False
        last_code = 0
        last_resp: object = None
        for root in api_roots:
            url = f"{root}/api/v1/client-apps/update"
            if dry_run:
                posted += 1
                success = True
                break
            code, resp = _http("POST", url, body)
            last_code, last_resp = code, resp
            if code in (200, 201, 202):
                posted += 1
                item["customerLayerPosted"] = True
                success = True
                if len(samples) < 5:
                    samples.append(
                        {
                            "employeeId": emp_id,
                            "httpStatus": code,
                            "apiRoot": root,
                            "updateId": (resp or {}).get("updateId")
                            if isinstance(resp, dict)
                            else None,
                        }
                    )
                break
        if not success and not dry_run:
            failed += 1
            if len(samples) < 8:
                samples.append(
                    {"employeeId": emp_id, "httpStatus": last_code, "error": last_resp}
                )

        # Close out the idempotency claim with the dispatch outcome.
        if guard_claim is not None:
            if success:
                _outcome = "acknowledged"
            elif 400 <= last_code < 500:
                _outcome = "rejected"  # definitive refusal — safe to retry
            else:
                _outcome = "indeterminate"  # timeout/5xx/conn-error — never resubmit
            try:
                _get_payment_guard().finish(
                    guard_payment_id, body, _outcome, detail=f"HTTP {last_code}"
                )
            except Exception:
                pass

    return {
        "posted": posted,
        "failed": failed,
        "blocked": blocked,
        "duplicates": duplicates,
        "indeterminate": indeterminate,
        "guardRefused": guard_refused,
        "attempted": len(targets),
        "samples": samples,
    }


def apply_configmap(registry_path: Path, *, dry_run: bool) -> dict:
    if dry_run:
        return {"dryRun": True, "configMap": "portal-visibility-settlements"}
    delete = subprocess.run(
        ["kubectl", "delete", "configmap", "portal-visibility-settlements", "-n", "default", "--ignore-not-found"],
        capture_output=True,
        text=True,
        check=False,
    )
    create = subprocess.run(
        [
            "kubectl",
            "create",
            "configmap",
            "portal-visibility-settlements",
            f"--from-file=visibility_settlements.json={registry_path}",
            "-n",
            "default",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    rollout = subprocess.run(
        ["kubectl", "rollout", "restart", "deployment/customer-portal", "-n", "default"],
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "configMapDeleted": delete.returncode == 0,
        "configMapCreated": create.returncode == 0,
        "rolloutTriggered": rollout.returncode == 0,
        "createOutput": (create.stdout or create.stderr).strip()[:500],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default=os.getenv("KORENET_API_URL", "https://api.korenet.cloud"))
    parser.add_argument(
        "--internal-api-base",
        default=os.getenv(
            "KORENET_API_INTERNAL_BASE",
            "http://korenet-korenet-api.default.svc.cluster.local:8080",
        ),
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-api", action="store_true", help="Only refresh registry + ConfigMap")
    parser.add_argument("--skip-configmap", action="store_true")
    parser.add_argument("--customer-layer-limit", type=int, default=0, help="Limit client-apps posts (0=all)")
    args = parser.parse_args()

    if EVIDENCE_ROOT.is_dir():
        sys.path.insert(0, str(REPO))
        try:
            from korenet_infrastructure.sovereign.beneficiary_bank_reconciliation import (
                reconcile_runbook,
            )

            reconcile_runbook(EVIDENCE_ROOT, credits_path=CREDITS_PATH)
        except Exception as exc:
            print(f"beneficiary_bank_reconciliation skipped: {exc}")

    registry_summary = refresh_visibility_registry(dry_run=args.dry_run)
    print(json.dumps({"registry": registry_summary}, indent=2))

    registry_data = _load_json(VISIBILITY_REGISTRY_PATHS[0])
    payroll_settlements = [
        s
        for s in registry_data.get("settlements") or []
        if str(s.get("customerId", "")).startswith("EMP-")
    ]

    # Route every customer-layer promotion through a KoreID-chained,
    # JSONL-durable InternalOutcomeDecision (BYPASS H4 + W7-FAB durability).
    # Unevidenced employees get a fail_closed decision; evidenced ones get
    # accept_for_purpose citing the recorded beneficiary-credit evidence.
    # Without payment_truth the script cannot govern promotions — fail closed.
    outcome_decisions: list[dict] = []
    if _pt is None or record_script_decision is None:
        if not args.dry_run:
            print(
                "BLOCKED: services/shared/payment_truth.py or "
                "Scripts/payment_idempotency.py unavailable — cannot record "
                "durable outcome decisions (fail-closed)"
            )
            return 1
    else:
        for item in payroll_settlements:
            emp_id = str(item.get("customerId") or "")
            recon = item.get("reconciliation") or {}
            scope = f"customer_layer_promotion:{emp_id}"
            if recon.get("status") == "NOT_EVIDENCED":
                rec = record_script_decision(
                    scope=scope,
                    decision="fail_closed",
                    rule_id="KORENET.REQUIRE_BENEFICIARY_CREDIT_EVIDENCE",
                    rule_version="1",
                    decider=_DECIDER,
                    next_authorised_action="attach authenticated "
                    "beneficiary bank credit evidence (MT910/camt.054/ICI) "
                    "then re-run",
                    service="promote_emergency_payroll_customer_layer_omega777",
                )
            else:
                rec = record_script_decision(
                    scope=scope,
                    decision="accept_for_purpose",
                    rule_id="KORENET.BENEFICIARY_CREDIT_EVIDENCED",
                    rule_version="1",
                    decider=_DECIDER,
                    next_authorised_action="none - evidenced promotion",
                    evidence_ref=str(
                        recon.get("evidence")
                        or item.get("uetr")
                        or item.get("reference")
                        or "config/portal/beneficiary_bank_credits.json"
                    ),
                    service="promote_emergency_payroll_customer_layer_omega777",
                )
            outcome_decisions.append(
                rec
                if rec is not None
                else {
                    "scope": scope,
                    "decision": (
                        "fail_closed"
                        if recon.get("status") == "NOT_EVIDENCED"
                        else "accept_for_purpose"
                    ),
                    "durable": False,
                    "note": "payment_truth unavailable — decision NOT recorded",
                }
            )

    report: dict[str, object] = {
        "runbookId": RUNBOOK_ID,
        "sovereignProfile": SOVEREIGN_PROFILE,
        "registry": registry_summary,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "outcomeDecisions": outcome_decisions,
        "beneficiaryCreditPromotion": (
            "BLOCKED_NO_AUTHENTICATED_EVIDENCE"
            if any(d.get("decision") == "fail_closed" for d in outcome_decisions)
            else ("EVIDENCED" if outcome_decisions else "NOT_ATTEMPTED")
        ),
    }

    if not args.skip_api:
        report["visibilityPromotion"] = promote_visibility(args.api_base, dry_run=args.dry_run)
        vis_ok = any(
            step.get("httpStatus") == 200
            for step in (report["visibilityPromotion"].get("steps") or [])
            if step.get("step") in ("global_lift_blanket", "promote_portal")
        )
        limit = args.customer_layer_limit or None
        layer = post_customer_layer(
            args.api_base,
            payroll_settlements,
            dry_run=args.dry_run,
            limit=limit,
            internal_api_base=args.internal_api_base,
        )
        report["customerLayerPosting"] = layer
        if vis_ok and not args.dry_run:
            for item in payroll_settlements:
                item["customerLayerPosted"] = True
                item.setdefault("visibilityLift", {})["customerLayer"] = "PROMOTED"
            refresh_visibility_registry(dry_run=False)
        elif not args.dry_run and layer.get("posted"):
            refresh_visibility_registry(dry_run=False)

    if not args.skip_configmap:
        report["configMap"] = apply_configmap(
            VISIBILITY_REGISTRY_PATHS[0],
            dry_run=args.dry_run,
        )

    out_dir = REPO / "artifacts" / "emergency_payroll"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "customer_layer_omega777_eternal_report.json"
    if not args.dry_run:
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
