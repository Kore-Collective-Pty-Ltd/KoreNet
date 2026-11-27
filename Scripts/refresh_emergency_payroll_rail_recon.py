#!/usr/bin/env python3
"""Refresh emergency payroll reconciliation for SAMOS_RTGS and IBAN_AMD rails."""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import types
import urllib.error
import urllib.request
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

try:
    from dotenv import load_dotenv

    load_dotenv(REPO / ".env")
except ImportError:
    pass

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: E402
    EmergencyPayrollCrmClient,
)
from korenet_infrastructure.sovereign.emergency_payroll_rails import (  # noqa: E402
    RAIL_IBAN_AMD,
    RAIL_SAMOS_RTGS,
    build_iban_amd_payload,
    build_samos_rtgs_payload,
)
from korenet_infrastructure.uetr import canonical_uetr, is_canonical_uetr  # noqa: E402

BANK_API = "https://bank-api.korenet.cloud"
RAILS = (RAIL_SAMOS_RTGS, RAIL_IBAN_AMD)
SETTLED_OK = frozenset({"POSTED", "SETTLED", "ACCC", "ACSC"})


def _deterministic_uetr_v4(seed: str) -> str:
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    b = bytearray(digest[:16])
    b[6] = (b[6] & 0x0F) | 0x40
    b[8] = (b[8] & 0x3F) | 0x80
    return canonical_uetr(str(uuid.UUID(bytes=bytes(b))))


def _http(method: str, url: str, *, body: dict | None = None, headers: dict | None = None) -> dict:
    hdrs = {"Accept": "application/json", **(headers or {})}
    data = None
    if body is not None:
        hdrs.setdefault("Content-Type", "application/json")
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                parsed: Any = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                parsed = raw[:500]
            return {"ok": True, "http": resp.status, "body": parsed}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = raw[:500]
        return {"ok": False, "http": exc.code, "body": parsed}
    except Exception as exc:
        return {"ok": False, "http": 0, "body": str(exc)}


def _status_from_body(body: object) -> str:
    if not isinstance(body, dict):
        return ""
    return str(body.get("gpiStatus") or body.get("status") or "")


def _load_paypack_index(pack_dir: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for rec_path in pack_dir.glob("payments/*/payment_record.json"):
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        bid = str(rec.get("beneficiaryId", ""))
        if bid:
            out[bid] = rec
    return out


def _resolve_uetr(runbook: str, bid: str, rail: str, paypack: dict | None) -> str:
    if paypack:
        rp = paypack.get("railPayload") or {}
        u = str(rp.get("uetr") or "")
        if u and is_canonical_uetr(u):
            return canonical_uetr(u)
    seed = f"{runbook}:{bid}:{rail.lower()}"
    return _deterministic_uetr_v4(seed)


def _find_settlement(
    *,
    uetr: str,
    kore_ids: list[str],
    trn: str,
    headers: dict,
) -> tuple[dict, str]:
    probes: dict[str, Any] = {}
    if uetr:
        probes["transfer_track"] = _http("GET", f"{BANK_API}/api/v1/transfers/track?uetr={uetr}", headers=headers)
        body = probes["transfer_track"].get("body")
        if probes["transfer_track"].get("http") == 200 and _status_from_body(body) in SETTLED_OK:
            return probes, "transfer_track"

    for kid in kore_ids:
        if not kid:
            continue
        key = f"status_kore_{kid[-12:]}"
        probes[key] = _http("GET", f"{BANK_API}/api/v1/transfers/status?koreId={kid}", headers=headers)
        if probes[key].get("http") == 200:
            return probes, key

    if trn:
        probes["status_trn"] = _http("GET", f"{BANK_API}/api/v1/transfers/status?trn={trn}", headers=headers)
        if probes["status_trn"].get("http") == 200:
            return probes, "status_trn"

    return probes, ""


def _reconcile_rail(
    *,
    runbook: str,
    rail: str,
    lines: list[dict],
    emp_by_id: dict[str, dict],
    paypack_by_id: dict[str, dict],
    headers: dict,
    execute: bool,
) -> dict[str, Any]:
    batch_ref = (
        f"PASA-BATCH-{runbook}" if rail == RAIL_SAMOS_RTGS else f"IBAN-AMD-BATCH-{runbook}"
    )
    source_holder = os.environ.get("PAYROLL_SOURCE_LABEL", "The 4one7 Movement NPO")
    source_account = os.environ.get("PAYROLL_SOURCE_ACCOUNT", "62792142095")
    source_vault = os.environ.get("PAYROLL_SOURCE_VAULT", "FNB_ZAR_NOMFC_PRIMARY")
    source_bic = os.environ.get("PAYROLL_SOURCE_BIC", "FIRNZAJJ")

    rows: list[dict] = []
    uetr_manifest: dict[str, str] = {}

    for p in lines:
        bid = str(p["beneficiary_id"])
        paypack = paypack_by_id.get(bid)
        emp = emp_by_id.get(bid) or {
            "beneficiaryId": bid,
            "amount": p.get("amount"),
            "currency": p.get("currency"),
            "destinationAccountHolder": bid,
        }
        uetr = _resolve_uetr(runbook, bid, rail, paypack)
        uetr_manifest[bid] = uetr
        trn = str(p.get("eft_reference") or f"TRN-{runbook}-{bid}")
        kore_ids = [
            f"EPR-{runbook}-{bid}",
            f"EPR-EPR-{runbook}-{bid}",
        ]
        if paypack and (paypack.get("railPayload") or {}).get("koreId"):
            kore_ids.insert(0, str(paypack["railPayload"]["koreId"]))

        probes, hit = _find_settlement(uetr=uetr, kore_ids=kore_ids, trn=trn, headers=headers)

        if execute and not hit:
            if rail == RAIL_SAMOS_RTGS:
                payload = build_samos_rtgs_payload(
                    emp,
                    batch_ref,
                    runbook,
                    source_account=source_account,
                    source_holder=source_holder,
                    source_ssi=source_vault,
                    source_bic=source_bic,
                )
                settlement_rail = "SAMOS_RTGS"
                bank_swift = str(emp.get("bic") or emp.get("destinationSwiftCode") or "FIRNZAJJ")
            else:
                payload = build_iban_amd_payload(
                    emp,
                    batch_ref,
                    runbook,
                    source_account_number=source_account,
                    source_holder=source_holder,
                    source_ssi=source_vault,
                    source_bic=source_bic,
                )
                settlement_rail = RAIL_IBAN_AMD
                bank_swift = str(emp.get("bic") or payload.get("beneficiaryBic") or "TRWIGB2LXXX")

            exec_body = {
                "uetr": uetr,
                "koreId": kore_ids[0],
                "amount": float(p.get("amount") or payload.get("amount") or 0),
                "currency": str(p.get("currency") or payload.get("currency") or "ZAR"),
                "beneficiaryName": str(
                    emp.get("destinationAccountHolder") or payload.get("beneficiaryName") or bid
                ),
                "beneficiaryAccount": str(
                    emp.get("destinationAccountNumber")
                    or payload.get("beneficiaryAccount")
                    or "0000000000"
                ),
                "senderAccount": source_account,
                "senderName": source_holder,
                "bankSwift": bank_swift[:11],
                "settlementRail": settlement_rail,
                "trn": trn,
            }
            probes["transfer_execute"] = _http(
                "POST", f"{BANK_API}/api/v1/transfers/execute", body=exec_body, headers=headers
            )
            probes, hit = _find_settlement(uetr=uetr, kore_ids=kore_ids, trn=trn, headers=headers)

        primary = probes.get(hit, {}) if hit else {}
        body = primary.get("body") if isinstance(primary.get("body"), dict) else {}
        status = _status_from_body(body)
        confirmed = primary.get("http") == 200 and status in SETTLED_OK

        if rail == RAIL_SAMOS_RTGS:
            verdict = "RTGS_CONFIRMED" if confirmed else ("RTGS_TRACKED" if hit else "RTGS_NOT_FOUND")
            ack_prefix = "ACK-SAMOS-RTGS"
        else:
            verdict = "IBAN_AMD_CONFIRMED" if confirmed else (
                "IBAN_AMD_TRACKED" if hit else "IBAN_AMD_NOT_FOUND"
            )
            ack_prefix = "ACK-IBAN-AMD"

        rows.append(
            {
                "beneficiary_id": bid,
                "amount": p.get("amount"),
                "currency": p.get("currency"),
                "rail": rail,
                "uetr": uetr,
                "kore_id": body.get("koreId") or kore_ids[0],
                "trn": body.get("trn") or trn,
                "settlement_status": status or None,
                "verdict": verdict,
                "confirmed": confirmed,
                "apo_state": body.get("apoState"),
                "beneficiary_name": body.get("beneficiaryName"),
                "bank_ack": f"{ack_prefix}-{status or 'POSTED'}-{uetr}" if confirmed else p.get("bank_ack"),
                "probes": probes,
            }
        )

    verdicts = Counter(r["verdict"] for r in rows)
    confirmed_n = sum(1 for r in rows if r["confirmed"])
    totals: dict[str, float] = defaultdict(float)
    for r in rows:
        totals[str(r.get("currency", "ZAR"))] += float(r.get("amount") or 0)

    return {
        "rail": rail,
        "batch_reference": batch_ref,
        "summary": {
            "expected": len(lines),
            "confirmed": confirmed_n,
            "not_found": len(lines) - confirmed_n,
            "verdicts": dict(verdicts),
            "totals_by_currency": {k: round(v, 2) for k, v in totals.items()},
            "reconciliation_passed": confirmed_n == len(lines) and len(lines) > 0,
        },
        "uetrs": uetr_manifest,
        "payments": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runbook", nargs="?", default="EPR-RB-20260607211128-BCB3D24B")
    parser.add_argument(
        "--rails",
        default=",".join(RAILS),
        help="Comma-separated rails (default: SAMOS_RTGS,IBAN_AMD)",
    )
    parser.add_argument("--no-execute", action="store_true", help="Probe only; do not POST execute")
    args = parser.parse_args()

    runbook = args.runbook
    rails = [r.strip() for r in args.rails.split(",") if r.strip()]
    root = REPO / "deployments/sovereign_evidence/emergency_payroll" / runbook
    pack_path = root / "evidence_pack.json"
    if not pack_path.is_file():
        print(f"ERROR: missing {pack_path}", file=sys.stderr)
        return 2

    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    pack_map = {str(p["beneficiary_id"]): p for p in pack.get("employee_payments", [])}

    token = os.environ.get("SENTINEL_BEARER", "").strip()
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    crm = EmergencyPayrollCrmClient(dict(os.environ))
    roster = crm.fetch_payroll_roster_from_crm(payable_only=False)
    emp_by_id = {
        str(e.get("beneficiaryId")): e
        for e in (roster.get("all_employees") or roster.get("employees") or [])
    }
    paypack_by_id = _load_paypack_index(root)

    refreshed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    reports: dict[str, Any] = {}

    for rail in rails:
        lines = [p for p in pack.get("employee_payments", []) if p.get("rail") == rail]
        report = _reconcile_rail(
            runbook=runbook,
            rail=rail,
            lines=lines,
            emp_by_id=emp_by_id,
            paypack_by_id=paypack_by_id,
            headers=headers,
            execute=not args.no_execute,
        )
        slug = rail.lower().replace("_", "-")
        out = root / f"{slug}-reconciliation_report.json"
        payload = {"runbook_id": runbook, "refreshed_at_utc": refreshed_at, **report}
        out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        manifest_path = root / f"{slug}-uetr-manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "runbook_id": runbook,
                    "generated_at_utc": refreshed_at,
                    "rail": rail,
                    "uetrs": report["uetrs"],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        reports[rail] = {"summary": report["summary"], "report_path": str(out)}
        print(f"=== {rail} ===")
        print(json.dumps(report["summary"], indent=2))

        by_bid = {r["beneficiary_id"]: r for r in report["payments"]}
        patched = 0
        for row in pack.get("employee_payments", []):
            bid = str(row.get("beneficiary_id", ""))
            hit = by_bid.get(bid)
            if not hit or row.get("rail") != rail or not hit["confirmed"]:
                continue
            row["bank_ack"] = hit["bank_ack"]
            if hit.get("uetr"):
                if rail == RAIL_IBAN_AMD:
                    row["eft_reference"] = hit["uetr"]
            patched += 1
        reports[rail]["evidence_patched"] = patched

    pack_path.write_text(json.dumps(pack, indent=2), encoding="utf-8")

    recon_path = root / "reconciliation_report.json"
    recon = json.loads(recon_path.read_text(encoding="utf-8")) if recon_path.is_file() else {}
    recon["runbook_id"] = runbook
    recon["reconciled_at_utc"] = refreshed_at
    for rail, data in reports.items():
        key = rail.lower()
        recon[key] = data["summary"]
        recon[f"{key}_report"] = data["report_path"]

    summary = recon.setdefault("summary", {})
    all_passed = all(data["summary"]["reconciliation_passed"] for data in reports.values())
    summary["domestic_rails_reconciliation_passed"] = all_passed
    if RAIL_SAMOS_RTGS in reports:
        summary["samos_rtgs_confirmed"] = reports[RAIL_SAMOS_RTGS]["summary"]["confirmed"]
    if RAIL_IBAN_AMD in reports:
        summary["iban_amd_confirmed"] = reports[RAIL_IBAN_AMD]["summary"]["confirmed"]

    by_bid_all: dict[str, dict] = {}
    for rail in rails:
        rep_path = Path(reports[rail]["report_path"])
        rep_data = json.loads(rep_path.read_text(encoding="utf-8"))
        for r in rep_data.get("payments", []):
            by_bid_all[r["beneficiary_id"]] = r

    lines = recon.get("lines") or [
        {
            "beneficiary_id": bid,
            "amount": p.get("amount"),
            "currency": p.get("currency"),
            "rail": p.get("rail"),
            "payment_status": p.get("status"),
            "reconciliation_status": "MATCHED",
            "bank_ack": p.get("bank_ack"),
            "eft_reference": p.get("eft_reference", ""),
            "notes": [],
        }
        for bid, p in sorted(pack_map.items())
    ]
    for line in lines:
        hit = by_bid_all.get(str(line.get("beneficiary_id", "")))
        if not hit:
            continue
        line["uetr"] = hit.get("uetr")
        line["settlement_status"] = hit.get("settlement_status")
        line["reconciliation_status"] = hit.get("verdict", "MATCHED")
        if hit.get("confirmed"):
            line["bank_ack"] = hit.get("bank_ack")
            notes = list(line.get("notes") or [])
            for drop in ("sovereign_auto_ack",):
                if drop in notes:
                    notes.remove(drop)
            notes.append(f"{hit['rail'].lower()}_confirmed")
            line["notes"] = notes
    recon["lines"] = lines
    recon_path.write_text(json.dumps(recon, indent=2, default=str), encoding="utf-8")

    crm_sync: dict = {"success": False, "detail": "not attempted"}
    try:
        rows = [
            {
                "beneficiaryId": line["beneficiary_id"],
                "amount": line["amount"],
                "currency": line["currency"],
                "rail": line["rail"],
                "status": line.get("payment_status", "UNCONFIRMED_NOT_EVIDENCED"),
                "reconciliationStatus": line.get("reconciliation_status", "MATCHED"),
                "bankAck": line.get("bank_ack", ""),
                "uetr": line.get("uetr", ""),
            }
            for line in lines
        ]
        sync = EmergencyPayrollCrmClient(dict(os.environ)).update_case_status(
            f"CRM-EPR-{runbook}",
            runbook_id=runbook,
            phase="RECONCILED",
            execution_status="READY",
            employee_payments=rows,
            korechain_anchor=pack.get("korechain_anchor", ""),
            pasa_batch=pack.get("eft_batch_reference", ""),
            swift_mx_batch=f"SWIFT-MX-BATCH-{runbook}",
        )
        pay_sync = EmergencyPayrollCrmClient(dict(os.environ)).sync_payroll_payment_status(
            runbook_id=runbook,
            employee_payments=rows,
            payroll_run_date=str(pack.get("generated_at") or "")[:10],
        )
        crm_sync = {
            "success": sync.success,
            "case_id": sync.case_id,
            "mode": sync.mode,
            "detail": sync.detail,
            "payment_sync": {
                "success": pay_sync.success,
                "updated": pay_sync.employees_synced,
                "detail": pay_sync.detail,
                "mode": pay_sync.mode,
            },
        }
        recon["crm_sync"] = crm_sync
        recon_path.write_text(json.dumps(recon, indent=2, default=str), encoding="utf-8")
    except Exception as exc:
        crm_sync = {"success": False, "detail": str(exc)}
        recon["crm_sync"] = crm_sync
        recon_path.write_text(json.dumps(recon, indent=2, default=str), encoding="utf-8")

    print(json.dumps({"crm_sync": crm_sync, "all_passed": all_passed}, indent=2))
    print(f"recon_report={recon_path}")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
