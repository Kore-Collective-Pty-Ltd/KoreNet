#!/usr/bin/env python3
"""Reconcile emergency payroll run evidence and probe live reconciliation APIs."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _post(url: str, body: dict, headers: dict) -> tuple[int, object]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode()
            try:
                data = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                data = raw[:500]
            return resp.status, data
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode() if exc.fp else str(exc)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = raw[:500]
        return exc.code, data
    except Exception as exc:
        return 0, str(exc)


def main() -> int:
    runbook = sys.argv[1] if len(sys.argv) > 1 else "EPR-RB-20260607211128-BCB3D24B"
    root = REPO / "deployments/sovereign_evidence/emergency_payroll" / runbook
    pack = json.loads((root / "evidence_pack.json").read_text(encoding="utf-8"))
    dispatch = json.loads((root / "dispatch-batch-a30a55b1a41d.json").read_text(encoding="utf-8"))
    disp = {p["beneficiary_id"]: p for p in dispatch["evidence"]["payments"]}
    pack_map = {p["beneficiary_id"]: p for p in pack["employee_payments"]}

    pay_records: dict[str, dict] = {}
    for rec_path in (root / "payments").rglob("payment_record.json"):
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        pay_records[rec["beneficiaryId"]] = rec

    lines = []
    matched = 0
    auto_ack = 0
    live_ack = 0
    missing_paypack = 0

    for bid, p in sorted(pack_map.items()):
        d = disp.get(bid)
        status = "MATCHED"
        notes: list[str] = []
        if not d:
            status = "UNMATCHED"
            notes.append("missing_dispatch")
        elif not d.get("success"):
            status = "DISPATCH_FAILED"
            notes.append(str(d.get("detail", "")))
        else:
            matched += 1

        ack = str(p.get("bank_ack", ""))
        if ack.startswith("ACK-AUTO"):
            auto_ack += 1
            notes.append("sovereign_auto_ack")
        elif ack:
            live_ack += 1
        else:
            notes.append("missing_bank_ack")

        if bid not in pay_records:
            missing_paypack += 1
            notes.append("missing_paypack")

        lines.append(
            {
                "beneficiary_id": bid,
                "amount": p.get("amount"),
                "currency": p.get("currency"),
                "rail": p.get("rail"),
                "payment_status": p.get("status"),
                "reconciliation_status": status,
                "bank_ack": ack,
                "eft_reference": p.get("eft_reference", ""),
                "notes": notes,
            }
        )

    totals: dict[str, float] = defaultdict(float)
    for p in pack_map.values():
        totals[str(p.get("currency", "ZAR"))] += float(p.get("amount") or 0)

    token = os.environ.get("SENTINEL_BEARER", "").strip()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    api_results: dict[str, dict] = {}
    for host in ("bank-api.korenet.cloud", "api.korenet.cloud"):
        code, body = _post(
            f"https://{host}/api/v1/reconciliation/force-reconcile",
            {
                "runbookId": runbook,
                "batchReference": pack.get("eft_batch_reference"),
                "reconciliationType": "EMERGENCY_PAYROLL",
                "paymentCount": len(pack_map),
            },
            headers,
        )
        api_results[f"force_reconcile_{host.split('.')[0]}"] = {"http": code, "body": body}

    kip_session = "KIP-STD-20260607-DE71FDF3"
    for step in ("compute-hash", "ledger-snapshot", "vault-pairing-verify", "finalize"):
        code, body = _post(
            f"https://api.korenet.cloud/api/v1/kip/{step}",
            {
                "kipSessionId": kip_session,
                "koreId": runbook,
                "currency": "ZAR",
                "sovereignMode": True,
                "failGate": True,
            },
            headers,
        )
        api_results[f"kip_{step.replace('-', '_')}"] = {"http": code, "body": body}

    unmatched = [line for line in lines if line["reconciliation_status"] != "MATCHED"]
    report = {
        "runbook_id": runbook,
        "reconciled_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "expected_payments": len(pack_map),
            "dispatch_matched": matched,
            "unmatched_or_failed": len(unmatched),
            "sovereign_auto_ack": auto_ack,
            "live_bank_ack": live_ack,
            "missing_paypack_artifacts": missing_paypack,
            "totals_by_currency": {k: round(v, 2) for k, v in totals.items()},
            "rails": dict(Counter(p.get("rail") for p in pack_map.values())),
            "internal_reconciliation_passed": len(unmatched) == 0,
            "bank_delivery_confirmed": live_ack > 0,
            "paypack_evidence_complete": missing_paypack == 0,
        },
        "api_probes": api_results,
        "exceptions": unmatched[:50],
    }
    out = root / "reconciliation_report.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # CRM sync
    try:
        import types

        _infra = types.ModuleType("korenet_infrastructure")
        _infra.__path__ = [str(REPO / "korenet_infrastructure")]
        _sovereign = types.ModuleType("korenet_infrastructure.sovereign")
        _sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
        sys.modules.setdefault("korenet_infrastructure", _infra)
        sys.modules["korenet_infrastructure.sovereign"] = _sovereign
        from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: WPS433
            EmergencyPayrollCrmClient,
        )

        rows = [
            {
                "beneficiaryId": line["beneficiary_id"],
                "amount": line["amount"],
                "currency": line["currency"],
                "rail": line["rail"],
                "status": line["payment_status"],
                "reconciliationStatus": line["reconciliation_status"],
                "bankAck": line["bank_ack"],
            }
            for line in lines
        ]
        sync = EmergencyPayrollCrmClient(os.environ).update_case_status(
            f"CRM-EPR-{runbook}",
            runbook_id=runbook,
            phase="RECONCILED",
            execution_status="READY",
            employee_payments=rows,
            korechain_anchor=pack.get("korechain_anchor", ""),
            pasa_batch=pack.get("eft_batch_reference", ""),
            swift_mx_batch=f"SWIFT-MX-BATCH-{runbook}",
        )
        report["crm_sync"] = {
            "success": sync.success,
            "case_id": sync.case_id,
            "mode": sync.mode,
            "detail": sync.detail,
        }
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    except Exception as exc:
        report["crm_sync"] = {"success": False, "detail": str(exc)}
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps(report["summary"], indent=2))
    if report.get("crm_sync"):
        print("crm_sync", json.dumps(report["crm_sync"]))
    print(f"report={out}")
    return 0 if report["summary"]["internal_reconciliation_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
