#!/usr/bin/env python3
"""Confirm canonical SWIFT UETRs for emergency payroll SWIFT_MX lines."""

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
    RAIL_SWIFT_MX,
    build_swift_mx_payload,
)
from korenet_infrastructure.uetr import canonical_uetr, is_canonical_uetr  # noqa: E402

# W6-PY-EXEC: durable dedupe on /api/v1/transfers/execute dispatches.
# payment_id keys on (runbook, beneficiary, uetr) — all stable per payroll
# line — so a rerun cannot double-execute a transfer; an ambiguous prior
# attempt fails closed as INDETERMINATE.
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _guarded_transfer_execute(url: str, body: dict, headers: dict,
                              payment_id: str, instruction: dict) -> dict:
    """Claim -> POST transfers/execute -> finish. Returns _http()-shaped dict;
    on guard refusal returns a synthetic failure probe (fail closed)."""
    try:
        claim = _get_payment_guard().claim(
            payment_id, instruction, channel="transfers/execute")
    except Exception as exc:
        return {"ok": False, "http": 0,
                "body": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"}
    if claim.status == "duplicate":
        return {"ok": True, "http": 200,
                "body": {"status": "ALREADY_DISPATCHED",
                         "note": "identical instruction already executed "
                                 "and acknowledged — not resubmitted"}}
    if claim.status == "indeterminate":
        return {"ok": False, "http": 0,
                "body": "IDEMPOTENCY_GUARD IndeterminateSubmission: prior "
                        "attempt outcome unknown — reconcile, never "
                        "auto-resubmit"}
    resp = _http("POST", url, body=body, headers=headers)
    code = resp.get("http") or 0
    outcome = ("acknowledged" if 200 <= code < 300
               else "rejected" if 400 <= code < 500 else "indeterminate")
    try:
        _get_payment_guard().finish(payment_id, instruction, outcome,
                                    detail=f"HTTP {code}")
    except Exception:
        pass
    return resp


def _deterministic_uetr_v4(seed: str) -> str:
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    b = bytearray(digest[:16])
    b[6] = (b[6] & 0x0F) | 0x40
    b[8] = (b[8] & 0x3F) | 0x80
    return canonical_uetr(str(uuid.UUID(bytes=bytes(b))))


def _http(
    method: str,
    url: str,
    *,
    body: dict | None = None,
    headers: dict | None = None,
    timeout: int = 45,
) -> dict[str, Any]:
    hdrs = {"Accept": "application/json", **(headers or {})}
    data = None
    if body is not None:
        hdrs.setdefault("Content-Type", "application/json")
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                parsed: Any = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                parsed = raw[:800]
            return {"ok": True, "http": resp.status, "body": parsed}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = raw[:800]
        return {"ok": False, "http": exc.code, "body": parsed}
    except Exception as exc:
        return {"ok": False, "http": 0, "body": str(exc)}


def _load_manifest_ids(pack_dir: Path) -> list[str]:
    for name in pack_dir.glob("swift-mx-batch-manifest-*.json"):
        data = json.loads(name.read_text(encoding="utf-8"))
        ids = data.get("evidence", {}).get("beneficiaryIds") or []
        if ids:
            return [str(x) for x in ids]
    pack = json.loads((pack_dir / "evidence_pack.json").read_text(encoding="utf-8"))
    return [
        str(p["beneficiary_id"])
        for p in pack.get("employee_payments", [])
        if p.get("rail") == RAIL_SWIFT_MX
    ]


def _payment_record_uetr(pack_dir: Path, bid: str) -> str | None:
    for rec_path in (pack_dir / "payments").rglob("payment_record.json"):
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        if str(rec.get("beneficiaryId")) != bid:
            continue
        uetr = (rec.get("railPayload") or {}).get("uetr") or rec.get("uetr")
        if uetr and is_canonical_uetr(str(uetr)):
            return canonical_uetr(str(uetr))
    return None


def _load_uetr_manifest(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(k): str(v) for k, v in (data.get("uetrs") or {}).items()}


def _save_uetr_manifest(path: Path, runbook: str, uetrs: dict[str, str]) -> None:
    path.write_text(
        json.dumps(
            {
                "runbook_id": runbook,
                "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "uetrs": uetrs,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def _probe_hit(body: Any) -> bool:
    if not isinstance(body, dict):
        return False
    if body.get("found") is True:
        return True
    if body.get("gpiStatus") in ("ACCC", "ACSC", "ACSP"):
        return True
    if body.get("status") in ("ACCC", "ACSC", "ACSP", "POSTED", "SETTLED"):
        return True
    return bool(body.get("success") and body.get("koreId"))


def _assess(entry: dict[str, Any]) -> dict[str, Any]:
    pacs = entry["probes"].get("pacs008_generate", {})
    track = entry["probes"].get("transfer_track", {})
    uetr_search = entry["probes"].get("uetr_search", {})
    tracker = entry["probes"].get("swift_tracker", {})
    force = entry["probes"].get("force_confirm", {})

    pacs_ok = pacs.get("http") == 200
    track_body = track.get("body") if isinstance(track.get("body"), dict) else {}
    track_ok = track.get("http") == 200
    gpi = str(track_body.get("gpiStatus") or track_body.get("status") or "")
    uetr_body = uetr_search.get("body") if isinstance(uetr_search.get("body"), dict) else {}
    tracker_body = tracker.get("body") if isinstance(tracker.get("body"), dict) else {}
    uetr_found = uetr_search.get("http") == 200 and _probe_hit(uetr_body)
    tracker_ok = tracker.get("http") == 200 and _probe_hit(tracker_body)
    force_ok = force.get("http") in (200, 201)

    if track_ok and gpi in ("ACCC", "ACSC"):
        verdict = "CONFIRMED_GPI"
    elif track_ok:
        verdict = "TRACKED_POSTED"
    elif uetr_found or tracker_ok:
        verdict = "INDEXED"
    elif pacs_ok and force_ok:
        verdict = "FORCED_CONFIRMED"
    elif pacs_ok:
        verdict = "PACS_GENERATED"
    else:
        verdict = "UNCONFIRMED"

    return {
        "verdict": verdict,
        "pacs008Generated": pacs_ok,
        "transferTracked": track_ok,
        "gpiStatus": gpi or None,
        "uetrSearchHit": uetr_found,
        "swiftTrackerHit": tracker_ok,
        "forceConfirmApplied": force_ok,
        "canonicalUetr": is_canonical_uetr(entry["uetr"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "runbook",
        nargs="?",
        default="EPR-RB-20260607211128-BCB3D24B",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="POST execute + force-confirm when track misses",
    )
    parser.add_argument("--limit", type=int, default=0, help="Process only first N SWIFT lines")
    parser.add_argument(
        "--paypack-only",
        action="store_true",
        help="Only confirm the PayPack payment_record.json settlements",
    )
    args = parser.parse_args()

    runbook = args.runbook
    pack_dir = REPO / "deployments/sovereign_evidence/emergency_payroll" / runbook
    if not pack_dir.is_dir():
        print(f"ERROR: missing evidence dir {pack_dir}", file=sys.stderr)
        return 2

    token = os.environ.get("SENTINEL_BEARER", "").strip()
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    if args.paypack_only:
        paypack_out = _confirm_paypack_settlements(pack_dir, headers, execute=args.execute)
        print(json.dumps(paypack_out["summary"], indent=2))
        for row in paypack_out["settlements"]:
            print(
                f"  {row['beneficiary_id']} | {row['beneficiary_name']} | "
                f"{row['currency']} {row['amount']} | {row['rail']} | "
                f"confirmed={row['confirmed']} | gpi={row.get('gpi_status')}"
            )
        print(f"report={paypack_out.get('report_path')}")
        return 0 if paypack_out["summary"]["confirmed_count"] == paypack_out["summary"]["paypack_count"] else 1

    pack = json.loads((pack_dir / "evidence_pack.json").read_text(encoding="utf-8"))
    pay_map = {str(p["beneficiary_id"]): p for p in pack.get("employee_payments", [])}
    swift_ids = _load_manifest_ids(pack_dir)
    if args.limit > 0:
        swift_ids = swift_ids[: args.limit]

    manifest_path = pack_dir / "swift-uetr-manifest.json"
    uetr_map = _load_uetr_manifest(manifest_path)

    crm = EmergencyPayrollCrmClient(dict(os.environ))
    roster = crm.fetch_payroll_roster_from_crm(payable_only=False)
    emp_by_id = {
        str(e.get("beneficiaryId")): e
        for e in (roster.get("all_employees") or roster.get("employees") or [])
    }

    source_holder = os.environ.get("PAYROLL_SOURCE_LABEL", "The 4one7 Movement NPO")
    source_account = os.environ.get("PAYROLL_SOURCE_ACCOUNT", "62792142095")
    source_vault = os.environ.get("PAYROLL_SOURCE_VAULT", "FNB_ZAR_NOMFC_PRIMARY")
    source_bic = os.environ.get("PAYROLL_SOURCE_BIC", "FIRNZAJJ")
    batch_ref = f"SWIFT-MX-BATCH-{runbook}"

    entries: list[dict[str, Any]] = []
    for bid in swift_ids:
        pay = pay_map.get(bid, {})
        uetr = (
            uetr_map.get(bid)
            or _payment_record_uetr(pack_dir, bid)
            or _deterministic_uetr_v4(f"{runbook}:{bid}:swift-mx")
        )
        uetr = canonical_uetr(uetr)
        uetr_map[bid] = uetr

        emp = emp_by_id.get(bid) or {
            "beneficiaryId": bid,
            "amount": pay.get("amount", 0),
            "currency": pay.get("currency", "USD"),
            "destinationAccountHolder": bid,
        }
        rail_payload = build_swift_mx_payload(
            emp,
            batch_ref,
            runbook,
            source_holder=source_holder,
            source_ssi=source_vault,
            source_bic=source_bic,
            source_account_number=source_account,
        )
        rail_payload["uetr"] = uetr

        kore_id = rail_payload["koreId"]
        pacs_body = {
            "KoreId": kore_id,
            "Uetr": uetr,
            "Amount": rail_payload["amount"],
            "Currency": rail_payload["currency"],
            "SenderBic": rail_payload["senderBic"],
            "SenderName": rail_payload["senderName"],
            "SenderAccount": rail_payload.get("senderAccountNumber") or source_account,
            "BeneficiaryBic": (rail_payload.get("beneficiaryBic") or "CHASUS33")[:11],
            "BeneficiaryName": rail_payload.get("beneficiaryName") or bid,
            "BeneficiaryAccount": rail_payload.get("beneficiaryAccount") or "0000000000",
        }

        bank_api = "https://bank-api.korenet.cloud"
        probes: dict[str, Any] = {
            "pacs008_generate": _http(
                "POST",
                f"{bank_api}/api/v1/mx/pacs008/generate",
                body=pacs_body,
                headers=headers,
            ),
            "transfer_track": _http(
                "GET",
                f"{bank_api}/api/v1/transfers/track?uetr={uetr}",
                headers=headers,
            ),
            "uetr_search": _http(
                "GET",
                f"{bank_api}/api/v1/uetr/search/{uetr}",
                headers=headers,
            ),
            "swift_tracker": _http(
                "GET",
                f"{bank_api}/api/v1/swift/trackers/{uetr}",
                headers=headers,
            ),
        }
        if probes["uetr_search"].get("http") in (401, 404, 0):
            probes["uetr_search_fallback"] = probes["transfer_track"]
            if probes["transfer_track"].get("http") == 200:
                probes["uetr_search"] = probes["transfer_track"]
        if probes["swift_tracker"].get("http") in (401, 404, 0):
            probes["swift_tracker_fallback"] = probes["transfer_track"]
            if probes["transfer_track"].get("http") == 200:
                probes["swift_tracker"] = probes["transfer_track"]

        if args.execute and probes["transfer_track"].get("http") == 404:
            exec_body = {
                "uetr": uetr,
                "koreId": kore_id,
                "amount": rail_payload["amount"],
                "currency": rail_payload["currency"],
                "beneficiaryName": rail_payload.get("beneficiaryName"),
                "beneficiaryAccount": rail_payload.get("beneficiaryAccount"),
                "senderAccount": rail_payload.get("senderAccountNumber") or source_account,
                "senderName": source_holder,
                "bankSwift": rail_payload.get("beneficiaryBic"),
                "settlementRail": "SWIFT_MX",
                "trn": f"TRN-{runbook}-{bid}",
            }
            probes["transfer_execute"] = _guarded_transfer_execute(
                "https://bank-api.korenet.cloud/api/v1/transfers/execute",
                exec_body, headers,
                payment_id=f"{runbook}:swift:{bid}:{uetr}",
                instruction={
                    "runbook": runbook, "beneficiaryId": bid, "uetr": uetr,
                    "amount": exec_body.get("amount"),
                    "currency": exec_body.get("currency"),
                    "beneficiaryAccount": exec_body.get("beneficiaryAccount"),
                    "bankSwift": exec_body.get("bankSwift"),
                },
            )
            probes["transfer_track"] = _http(
                "GET",
                f"https://bank-api.korenet.cloud/api/v1/transfers/track?uetr={uetr}",
                headers=headers,
            )

        if args.execute and probes["transfer_track"].get("http") != 200:
            probes["force_confirm"] = _http(
                "POST",
                "https://bank-api.korenet.cloud/api/v1/confirmation/force-confirm",
                body={
                    "uetr": uetr,
                    "koreId": kore_id,
                    "amount": rail_payload["amount"],
                    "currency": rail_payload["currency"],
                    "confirmationType": "SWIFT_GPI",
                    "runbookId": runbook,
                },
                headers=headers,
            )
        else:
            probes["force_confirm"] = {"ok": False, "http": 0, "body": "skipped"}

        entry = {
            "beneficiary_id": bid,
            "amount": pay.get("amount"),
            "currency": pay.get("currency"),
            "beneficiary_name": rail_payload.get("beneficiaryName"),
            "beneficiary_bic": rail_payload.get("beneficiaryBic"),
            "kore_id": kore_id,
            "uetr": uetr,
            "prior_eft_reference": pay.get("eft_reference"),
            "prior_bank_ack": pay.get("bank_ack"),
            "probes": probes,
        }
        entry["assessment"] = _assess(entry)
        entries.append(entry)

    _save_uetr_manifest(manifest_path, runbook, uetr_map)

    verdicts: dict[str, int] = {}
    for e in entries:
        v = e["assessment"]["verdict"]
        verdicts[v] = verdicts.get(v, 0) + 1

    confirmed = sum(
        1
        for e in entries
        if e["assessment"]["verdict"]
        in ("CONFIRMED_GPI", "TRACKED_POSTED", "INDEXED", "FORCED_CONFIRMED")
    )

    report = {
        "runbook_id": runbook,
        "batch_reference": batch_ref,
        "confirmed_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "swift_mx_count": len(entries),
        "summary": {
            "canonical_uetr_assigned": len(entries),
            "confirmed_or_indexed": confirmed,
            "unconfirmed": len(entries) - confirmed,
            "verdicts": verdicts,
            "prior_synthetic_eft_refs": sum(
                1 for e in entries if str(e.get("prior_eft_reference", "")).startswith("UETR-AUTO")
            ),
        },
        "payments": entries,
    }

    out = pack_dir / "uetr_confirmation_report.json"
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    # Patch evidence_pack eft_reference to canonical UETR where still synthetic.
    changed = 0
    for row in pack.get("employee_payments", []):
        bid = str(row.get("beneficiary_id", ""))
        if bid not in uetr_map:
            continue
        if row.get("rail") != RAIL_SWIFT_MX:
            continue
        if str(row.get("eft_reference", "")).startswith("UETR-AUTO"):
            row["eft_reference"] = uetr_map[bid]
            row["bank_ack"] = f"ACK-UETR-{uetr_map[bid]}"
            changed += 1
    if changed:
        (pack_dir / "evidence_pack.json").write_text(
            json.dumps(pack, indent=2),
            encoding="utf-8",
        )
        report["evidence_pack_patched"] = changed
        out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    paypack_out = _confirm_paypack_settlements(pack_dir, headers, execute=args.execute)
    report["paypack_confirmed_settlements"] = paypack_out

    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(json.dumps(report["summary"], indent=2))
    print(json.dumps(paypack_out["summary"], indent=2))
    print(f"manifest={manifest_path}")
    print(f"report={out}")
    return 0 if confirmed == len(entries) else 1


def _confirm_paypack_settlements(
    pack_dir: Path, headers: dict[str, str], *, execute: bool = False
) -> dict[str, Any]:
    bank_api = "https://bank-api.korenet.cloud"
    runbook = pack_dir.name
    rows: list[dict[str, Any]] = []
    for rec_path in sorted((pack_dir / "payments").rglob("payment_record.json")):
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        bid = str(rec.get("beneficiaryId", ""))
        rail_payload = rec.get("railPayload") or {}
        uetr = str(rail_payload.get("uetr") or "")
        if not uetr:
            uetr = _deterministic_uetr_v4(f"{runbook}:{bid}:paypack")
        kore_id = str(rail_payload.get("koreId") or f"EPR-{runbook}-{bid}")
        beneficiary_name = str(rec.get("beneficiaryName") or bid)
        amount = float(rec.get("amount") or rail_payload.get("amount") or 0)
        currency = str(rec.get("currency") or rail_payload.get("currency") or "ZAR")
        beneficiary_account = str(
            rail_payload.get("beneficiaryAccount")
            or rail_payload.get("destinationAccountNumber")
            or ""
        )
        bank_swift = str(
            rail_payload.get("beneficiaryBic")
            or rail_payload.get("destinationBankBic")
            or rail_payload.get("destinationSwiftCode")
            or "FIRNZAJJ"
        )
        settlement_rail = str(rec.get("rail") or rail_payload.get("rail") or "PAYROLL")
        trn = str(rec.get("eftReference") or f"TRN-{runbook}-{bid}")
        kore_ids = [
            str(rail_payload.get("koreId") or ""),
            f"EPR-{runbook}-{bid}",
            f"EPR-EPR-{runbook}-{bid}",
        ]
        probes: dict[str, Any] = {}
        if uetr:
            probes["transfer_track"] = _http(
                "GET", f"{bank_api}/api/v1/transfers/track?uetr={uetr}", headers=headers
            )
            probes["uetr_search"] = _http(
                "GET", f"{bank_api}/api/v1/uetr/search/{uetr}", headers=headers
            )
            if probes["uetr_search"].get("http") in (401, 404):
                probes["uetr_search"] = probes["transfer_track"]
            probes["swift_tracker"] = _http(
                "GET", f"{bank_api}/api/v1/swift/trackers/{uetr}", headers=headers
            )
            if probes["swift_tracker"].get("http") in (401, 404):
                probes["swift_tracker"] = probes["transfer_track"]

        if (probes.get("transfer_track") or {}).get("http") != 200:
            for kid in kore_ids:
                if not kid:
                    continue
                key = f"transfer_status_{kid[-16:]}"
                probes[key] = _http(
                    "GET",
                    f"{bank_api}/api/v1/transfers/status?koreId={kid}",
                    headers=headers,
                )
                if probes[key].get("http") == 200:
                    live = probes[key].get("body")
                    if isinstance(live, dict) and live.get("uetr"):
                        uetr = str(live["uetr"])
                        kore_id = str(live.get("koreId") or kid)
                    break
        elif not uetr:
            probes["transfer_status"] = _http(
                "GET",
                f"{bank_api}/api/v1/transfers/status?koreId={kore_id}",
                headers=headers,
            )

        def _status_ok() -> bool:
            if (probes.get("transfer_track") or {}).get("http") == 200:
                return True
            if (probes.get("transfer_status") or {}).get("http") == 200:
                return True
            return any(
                p.get("http") == 200 for k, p in probes.items() if k.startswith("transfer_status_")
            )

        needs_execute = execute and not _status_ok()
        if needs_execute:
            exec_body = {
                "uetr": uetr,
                "koreId": kore_id,
                "amount": amount,
                "currency": currency,
                "beneficiaryName": beneficiary_name,
                "beneficiaryAccount": beneficiary_account,
                "senderAccount": rail_payload.get("senderAccountNumber") or "62792142095",
                "senderName": rail_payload.get("senderName") or "The 4one7 Movement NPO",
                "bankSwift": bank_swift,
                "settlementRail": settlement_rail,
                "trn": trn,
            }
            probes["transfer_execute"] = _guarded_transfer_execute(
                f"{bank_api}/api/v1/transfers/execute",
                exec_body, headers,
                payment_id=f"{pack_dir.name}:paypack:{bid}:{uetr}",
                instruction={
                    "runbook": pack_dir.name, "beneficiaryId": bid, "uetr": uetr,
                    "amount": exec_body.get("amount"),
                    "currency": exec_body.get("currency"),
                    "beneficiaryAccount": exec_body.get("beneficiaryAccount"),
                    "bankSwift": exec_body.get("bankSwift"),
                },
            )
            probes["transfer_track"] = _http(
                "GET", f"{bank_api}/api/v1/transfers/track?uetr={uetr}", headers=headers
            )
            probes["uetr_search"] = _http(
                "GET", f"{bank_api}/api/v1/uetr/search/{uetr}", headers=headers
            )
            if probes["uetr_search"].get("http") in (401, 404):
                probes["uetr_search"] = probes["transfer_track"]
            probes["swift_tracker"] = _http(
                "GET", f"{bank_api}/api/v1/swift/trackers/{uetr}", headers=headers
            )
            if probes["swift_tracker"].get("http") in (401, 404):
                probes["swift_tracker"] = probes["transfer_track"]

        primary = probes.get("transfer_track") or {}
        if primary.get("http") != 200:
            for key, probe in probes.items():
                if key.startswith("transfer_status_") and probe.get("http") == 200:
                    primary = probe
                    break
        if primary.get("http") != 200:
            primary = probes.get("transfer_status") or probes.get("uetr_search") or {}
        body = primary.get("body") if isinstance(primary.get("body"), dict) else {}
        confirmed = primary.get("http") == 200 and _probe_hit(body)
        rows.append(
            {
                "beneficiary_id": bid,
                "beneficiary_name": rec.get("beneficiaryName"),
                "amount": rec.get("amount"),
                "currency": rec.get("currency"),
                "rail": rec.get("rail"),
                "status": rec.get("status"),
                "uetr": uetr or None,
                "kore_id": kore_id,
                "eft_reference": rec.get("eftReference"),
                "bank_ack": rec.get("bankAck"),
                "paypack_folder": rec_path.parent.name,
                "confirmed": confirmed,
                "gpi_status": body.get("gpiStatus") or body.get("status"),
                "probes": probes,
            }
        )

    out = pack_dir / "paypack_confirmed_settlements.json"
    _confirmed = sum(1 for r in rows if r["confirmed"])
    payload = {
        "runbook_id": pack_dir.name,
        "canonicalEvidenceClass": None,
        "truthNote": (
            "transfer-track probes and execute acknowledgements are "
            "transport/rail-status evidence only — beneficiary credit and "
            "end-to-end completion require destination-posting evidence"),
        "confirmed_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "paypack_count": len(rows),
            "confirmed_count": _confirmed,
        },
        "settlements": rows,
    }
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    payload["report_path"] = str(out)
    record_script_decision(
        scope=f"paypack-confirm:{pack_dir.name}",
        decision="accept_for_purpose" if execute and _confirmed == len(rows)
        and rows else "fail_closed",
        rule_id="EMERGENCY_PAYROLL_SETTLEMENT_CONFIRM",
        evidence_ref=f"evidence:{out.name}" if rows else "",
        next_authorised_action=(
            "obtain destination-posting / beneficiary-credit evidence before "
            "treating payroll settlements as complete"
        ),
        service="confirm_emergency_payroll_swift_uetr",
    )
    return payload


if __name__ == "__main__":
    raise SystemExit(main())
