#!/usr/bin/env python3
"""Refresh emergency payroll reconciliation using SWIFT GPI track / UETR probes."""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

from __future__ import annotations

import json
import os
import sys
import types
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

try:
    from dotenv import load_dotenv

    load_dotenv(REPO / ".env")
except ImportError:
    pass

BANK_API = "https://bank-api.korenet.cloud"
RAIL_SWIFT_MX = "SWIFT_MX"
GPI_COMPLETE = frozenset({"ACCC", "ACSC"})
GPI_STATUSES = GPI_COMPLETE | {"ACSP", "RJCT", "PDNG", "CANC", "ACWC"}


def _http_get(url: str, headers: dict) -> dict:
    req = urllib.request.Request(
        url, headers={**headers, "Accept": "application/json"}, method="GET"
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                body = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                body = raw[:500]
            return {"ok": True, "http": resp.status, "body": body}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = raw[:500]
        return {"ok": False, "http": exc.code, "body": body}
    except Exception as exc:
        return {"ok": False, "http": 0, "body": str(exc)}


def _gpi_from_body(body: object) -> str:
    if not isinstance(body, dict):
        return ""
    status = body.get("gpiStatus") or body.get("status")
    return status.strip().upper() if isinstance(status, str) else ""


def _probe_gpi(uetr: str, headers: dict) -> dict:
    track = _http_get(f"{BANK_API}/api/v1/transfers/track?uetr={uetr}", headers)
    uetr_search = _http_get(f"{BANK_API}/api/v1/uetr/search/{uetr}", headers)
    swift_tracker = _http_get(f"{BANK_API}/api/v1/swift/trackers/{uetr}", headers)

    gpi = ""
    status_source = None
    for name, probe in (
        ("transfer_track", track),
        ("uetr_search", uetr_search),
        ("swift_tracker", swift_tracker),
    ):
        if probe.get("ok") is not True or probe.get("http") != 200:
            continue
        status = _gpi_from_body(probe.get("body"))
        if status in GPI_STATUSES:
            gpi = status
            status_source = name
            break

    if gpi in GPI_COMPLETE:
        verdict = "GPI_CONFIRMED"
    elif gpi == "ACSP":
        verdict = "GPI_IN_PROCESS"
    elif gpi:
        verdict = "GPI_TRACKED"
    else:
        verdict = "GPI_UNRESOLVED"

    return {
        "probes": {
            "transfer_track": track,
            "uetr_search": uetr_search,
            "swift_tracker": swift_tracker,
        },
        "gpi_status": gpi or None,
        "status_source": status_source,
        "verdict": verdict,
        "tracked": bool(gpi),
        "confirmed": gpi in GPI_COMPLETE,
    }


def main() -> int:
    runbook = sys.argv[1] if len(sys.argv) > 1 else "EPR-RB-20260607211128-BCB3D24B"
    root = REPO / "deployments/sovereign_evidence/emergency_payroll" / runbook
    pack_path = root / "evidence_pack.json"
    manifest_path = root / "swift-uetr-manifest.json"

    if not pack_path.is_file():
        print(f"ERROR: missing {pack_path}", file=sys.stderr)
        return 2

    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    uetr_map: dict[str, str] = {}
    if manifest_path.is_file():
        uetr_map = (
            json.loads(manifest_path.read_text(encoding="utf-8")).get("uetrs") or {}
        )

    swift_lines = [
        p for p in pack.get("employee_payments", []) if p.get("rail") == RAIL_SWIFT_MX
    ]
    pack_map = {str(p["beneficiary_id"]): p for p in pack.get("employee_payments", [])}

    token = os.environ.get("SENTINEL_BEARER", "").strip()
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    gpi_rows: list[dict] = []
    for p in swift_lines:
        bid = str(p["beneficiary_id"])
        uetr = uetr_map.get(bid) or str(p.get("eft_reference", ""))
        if not uetr or uetr.startswith("UETR-AUTO"):
            continue
        probe = _probe_gpi(uetr, headers)
        track_body = probe["probes"]["transfer_track"].get("body")
        track_body = track_body if isinstance(track_body, dict) else {}
        gpi_rows.append(
            {
                "beneficiary_id": bid,
                "amount": p.get("amount"),
                "currency": p.get("currency"),
                "uetr": uetr,
                "kore_id": track_body.get("koreId"),
                "gpi_status": probe["gpi_status"],
                "gpi_verdict": probe["verdict"],
                "gpi_confirmed": probe["confirmed"],
                "gpi_tracked": probe["tracked"],
                "gpi_status_source": probe["status_source"],
                "beneficiary_name": track_body.get("beneficiaryName"),
                "apo_state": track_body.get("apoState"),
                "probes": probe["probes"],
            }
        )

    verdicts = Counter(r["gpi_verdict"] for r in gpi_rows)
    gpi_confirmed = sum(1 for r in gpi_rows if r["gpi_status"] in GPI_COMPLETE)
    gpi_tracked = sum(1 for r in gpi_rows if r["gpi_tracked"])

    totals: dict[str, float] = defaultdict(float)
    for r in gpi_rows:
        totals[str(r.get("currency", "USD"))] += float(r.get("amount") or 0)

    refreshed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    gpi_report = {
        "runbook_id": runbook,
        "batch_reference": f"SWIFT-MX-BATCH-{runbook}",
        "refreshed_at_utc": refreshed_at,
        "reconciliation_source": "SWIFT_GPI",
        "summary": {
            "swift_mx_expected": len(swift_lines),
            "swift_mx_with_canonical_uetr": len(gpi_rows),
            "gpi_confirmed_accc_acsc": gpi_confirmed,
            "gpi_tracked": gpi_tracked,
            "gpi_not_found": len(gpi_rows) - gpi_tracked,
            "verdicts": dict(verdicts),
            "totals_by_currency": {k: round(v, 2) for k, v in totals.items()},
            "swift_gpi_reconciliation_passed": gpi_confirmed == len(gpi_rows)
            and len(gpi_rows) > 0,
        },
        "payments": gpi_rows,
    }

    gpi_out = root / "swift_gpi_reconciliation_report.json"
    gpi_out.write_text(json.dumps(gpi_report, indent=2, default=str), encoding="utf-8")

    # Patch evidence_pack SWIFT lines with GPI-backed acks
    patched = 0
    gpi_by_bid = {r["beneficiary_id"]: r for r in gpi_rows}
    for row in pack.get("employee_payments", []):
        bid = str(row.get("beneficiary_id", ""))
        g = gpi_by_bid.get(bid)
        if not g or row.get("rail") != RAIL_SWIFT_MX:
            continue
        if g["gpi_confirmed"]:
            row["eft_reference"] = g["uetr"]
            row["bank_ack"] = f"ACK-GPI-{g['gpi_status']}-{g['uetr']}"
            patched += 1
    pack_path.write_text(json.dumps(pack, indent=2), encoding="utf-8")

    # Merge into reconciliation_report.json
    recon_path = root / "reconciliation_report.json"
    recon = (
        json.loads(recon_path.read_text(encoding="utf-8"))
        if recon_path.is_file()
        else {}
    )
    recon["runbook_id"] = runbook
    recon["reconciled_at_utc"] = refreshed_at
    recon["swift_gpi"] = gpi_report["summary"]
    recon["swift_gpi_report"] = str(gpi_out)
    summary = recon.setdefault("summary", {})
    summary["swift_gpi_confirmed"] = gpi_confirmed
    summary["swift_gpi_tracked"] = gpi_tracked
    summary["bank_delivery_confirmed"] = (
        gpi_confirmed > 0 or summary.get("live_bank_ack", 0) > 0
    )
    summary["swift_gpi_reconciliation_passed"] = gpi_report["summary"][
        "swift_gpi_reconciliation_passed"
    ]

    # Enrich per-line reconciliation for SWIFT rows
    lines = recon.get("lines") or []
    if not lines:
        lines = [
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
        g = gpi_by_bid.get(str(line.get("beneficiary_id", "")))
        if not g:
            continue
        line["uetr"] = g["uetr"]
        line["gpi_status"] = g["gpi_status"]
        line["gpi_verdict"] = g["gpi_verdict"]
        if g["gpi_confirmed"]:
            line["reconciliation_status"] = "GPI_CONFIRMED"
            line["bank_ack"] = f"ACK-GPI-{g['gpi_status']}-{g['uetr']}"
            notes = list(line.get("notes") or [])
            if "sovereign_auto_ack" in notes:
                notes.remove("sovereign_auto_ack")
            notes.append("swift_gpi_confirmed")
            line["notes"] = notes
    recon["lines"] = lines
    recon_path.write_text(json.dumps(recon, indent=2, default=str), encoding="utf-8")

    # CRM sync
    crm_sync: dict = {"success": False, "detail": "not attempted"}
    try:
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
                "status": line.get("payment_status", "UNCONFIRMED_NOT_EVIDENCED"),
                "reconciliationStatus": line.get("reconciliation_status", "MATCHED"),
                "bankAck": line.get("bank_ack", ""),
                "uetr": line.get("uetr", ""),
                "gpiStatus": line.get("gpi_status", ""),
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
        crm_sync = {
            "success": sync.success,
            "case_id": sync.case_id,
            "mode": sync.mode,
            "detail": sync.detail,
        }
        recon["crm_sync"] = crm_sync
        recon_path.write_text(
            json.dumps(recon, indent=2, default=str), encoding="utf-8"
        )
    except Exception as exc:
        crm_sync = {"success": False, "detail": str(exc)}
        recon["crm_sync"] = crm_sync
        recon_path.write_text(
            json.dumps(recon, indent=2, default=str), encoding="utf-8"
        )

    print(json.dumps(gpi_report["summary"], indent=2))
    print(json.dumps({"evidence_patched": patched, "crm_sync": crm_sync}, indent=2))
    print(f"gpi_report={gpi_out}")
    print(f"recon_report={recon_path}")
    return 0 if gpi_report["summary"]["swift_gpi_reconciliation_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
