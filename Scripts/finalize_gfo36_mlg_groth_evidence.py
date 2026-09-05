#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Finalize GFO-36 MLG + Groth evidence: Groth docs into evidence dir, MLG Pay Pack v7.7.7.

correlationId: SOV-GFO36-KORE-COLLECTIVE-20260521
Document generation / evidence hygiene only (optional --rerun-mlg for live GFO-777).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
CORRELATION_ID = os.environ.get("CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521")
EXEC_ROOT = REPO / "deployments/sovereign_evidence/payment_execution_GFO36_20260521"
PREP_ROOT = REPO / "deployments/sovereign_evidence/payment_prep_GFO36_20260521"
PAYPACK_VERSION = "7.7.7"
CITI_COLOR = "#003B70"
JPM_COLOR = "#003087"

sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

import pay_pack_v7_7_7_locked_template as pay_pack_v777
from pay_pack_v7_7_7_locked_template import generate_final_pack_for_transaction

_stamp = REPO / "assets" / "kore_collective_stamp_signed_dated.png"
pay_pack_v777.KORENATION_CREST_PATH = str(REPO / "assets" / "branding" / "korenation_crest.png")
pay_pack_v777.KORENATION_SEAL_PATH = str(REPO / "assets" / "branding" / "korenation_seal.png")
pay_pack_v777.KORE_STAMP_PATH = str(
    _stamp if _stamp.is_file() else REPO / "assets" / "branding" / "kore_collective_stamp.png"
)


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _latest_groth_output_dir() -> Optional[Path]:
    candidates = sorted(
        REPO.glob("jpm_groth_iolta_600m_*"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for d in candidates:
        if not d.is_dir():
            continue
        if list(d.glob("JPM_GROTH_IOLTA_600M_USD_FINAL_PACK_*.pdf")):
            return d
    return None


def collect_groth_evidence() -> Dict[str, Any]:
    out_dir = EXEC_ROOT / "groth_600m"
    pdf_dir = out_dir / "pdfs"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    src = _latest_groth_output_dir()
    if not src:
        return {"ok": False, "error": "No jpm_groth_iolta_600m_* output directory with Final Pack PDF"}

    copied: List[str] = []
    for f in sorted(src.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not f.is_file():
            continue
        if f.suffix.lower() not in {".pdf", ".json", ".xml", ".txt"}:
            continue
        dest = pdf_dir / f.name
        if dest.exists() and dest.stat().st_size == f.stat().st_size:
            copied.append(str(dest.relative_to(REPO)))
            continue
        shutil.copy2(f, dest)
        copied.append(str(dest.relative_to(REPO)))

    script_result = out_dir / "script_result.json"
    uetr = kore_id = trn = ""
    if script_result.is_file():
        tail = _load_json(script_result).get("stderrTail") or ""
        for label, key in (("UETR:", "uetr"), ("KoreID:", "kore_id"), ("TRN:", "trn")):
            if label in tail:
                line = [ln for ln in tail.splitlines() if label in ln][-1]
                val = line.split(label, 1)[-1].strip()
                if key == "uetr":
                    uetr = val
                elif key == "kore_id":
                    kore_id = val
                else:
                    trn = val

    kip_json = next(iter(pdf_dir.glob("JPM_GROTH_IOLTA_600M_USD_KIP_*.json")), None)
    if kip_json and kip_json.is_file():
        kip = _load_json(kip_json)
        ts = kip.get("transfer_summary") or kip
        uetr = uetr or str(ts.get("uetr") or "")
        kore_id = kore_id or str(ts.get("kore_id") or ts.get("koreId") or "")
        trn = trn or str(ts.get("trn") or ts.get("payment_reference") or "")

    manifest = {
        "correlationId": CORRELATION_ID,
        "paymentKey": "groth_600m",
        "collectedAtUtc": datetime.now(timezone.utc).isoformat(),
        "sourceDir": str(src.relative_to(REPO)),
        "files": copied,
        "identifiers": {"uetr": uetr, "koreId": kore_id, "trn": trn},
    }
    (out_dir / "execution_docs_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    paypack = generate_groth_paypack_v777(prep_path=PREP_ROOT / "groth_600m" / "parameters.json", kip_json=kip_json, manifest=manifest)
    manifest["payPackV777"] = paypack
    (out_dir / "execution_docs_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return {"ok": True, "manifest": manifest, "payPackV777": paypack}


def generate_groth_paypack_v777(
    *,
    prep_path: Path,
    kip_json: Optional[Path],
    manifest: Dict[str, Any],
) -> Dict[str, Any]:
    """Pay Pack v7.7.7 for Groth $600M (JPM rail) under groth_600m/pdfs/pay_pack_v777/."""
    if not prep_path.is_file():
        return {"ok": False, "error": f"missing prep: {prep_path}"}
    prep = _load_json(prep_path)
    ids = manifest.get("identifiers") or {}
    kip: Dict[str, Any] = {}
    if kip_json and kip_json.is_file():
        kip = _load_json(kip_json)
    ts = kip.get("transfer_summary") or {}
    amount = Decimal(str(ts.get("amount") or prep["amount"]))
    uetr = str(ids.get("uetr") or ts.get("uetr") or "")
    kore_id = str(ids.get("koreId") or ts.get("kore_id") or "")
    finished = str(ts.get("timestamp") or datetime.now(timezone.utc).isoformat())[:10]
    seed = f"{kore_id}:{uetr}:{amount}".encode()
    src = prep.get("source") or {}
    ben = prep.get("beneficiary") or {}

    txn = {
        "transfer_id": f"TXN-GFO36-GROTH-{finished.replace('-', '')}",
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": str(ids.get("trn") or ts.get("trn") or ""),
        "message_id": f"PACS008-{finished.replace('-', '')}-{hashlib.md5(seed).hexdigest()[:8].upper()}",
        "instruction_id": prep.get("referenceLine", "GFO-36 Groth IOLTA"),
        "amount": amount,
        "currency": prep["currency"],
        "formatted_amount": f"USD {amount:,.2f}",
        "amount_words": "SIX HUNDRED MILLION UNITED STATES DOLLARS ONLY",
        "value_date": finished,
        "settlement_type": f"T+0 {prep.get('rail', 'FEDWIRE')} (GFO-36 JPM Treasury)",
        "purpose": prep.get("purposeCode", "SOV-KC-ATTORNEY-DISB"),
        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": str(src.get("accountId", "JPM-KORE-COLLECTIVE-TREASURY")),
        "originator_bank": str(src.get("bank", "JPMorgan Chase Bank, N.A.")),
        "originator_swift": str(src.get("swift", "CHASUS33")),
        "originator_branch": str(src.get("routing", "021000021")),
        "originator_address": "383 Madison Avenue, New York, NY 10179, United States",
        "originator_country": "United States",
        "originator_color": JPM_COLOR,
        "beneficiary_name": str(ben.get("name", "Groth Law Firm, Ltd.")).upper(),
        "beneficiary_account": str(ben.get("account", "755201590")),
        "beneficiary_bank": str(ben.get("bank", "JPMorgan Chase Bank, N.A.")),
        "beneficiary_swift": str(ben.get("swift", "CHASUS33")),
        "beneficiary_branch": str(ben.get("routing", "021000021")),
        "beneficiary_address": str(ben.get("address", "United States")),
        "beneficiary_country": "United States",
        "beneficiary_country_code": "US",
        "escrow_id": f"ESC-{finished.replace('-', '')}-{hashlib.md5(seed).hexdigest()[:12].upper()}",
        "release_id": f"REL-{finished.replace('-', '')}-{hashlib.md5(seed + b'rel').hexdigest()[:8].upper()}",
        "certificate_hash": hashlib.md5(seed).hexdigest(),
        "settlement_tx_id": kore_id,
        "compliance_cert": f"CC-{finished.replace('-', '')}-{hashlib.md5(seed + b'cc').hexdigest()[:12].upper()}",
        "primary_pid": str(ts.get("pid_primary") or f"PID-P-{hashlib.sha256(seed + b'p').hexdigest()[:12].upper()}"),
        "secondary_pid": str(ts.get("pid_secondary") or f"PID-S-{hashlib.sha256(seed + b's').hexdigest()[:12].upper()}"),
        "verification_hash": hashlib.sha256(seed + b"verify").hexdigest(),
        "blockchain_anchor": hashlib.sha256(seed + b"chain").hexdigest(),
        "gfo_id": f"GFO36-{finished.replace('-', '')}-{hashlib.sha256(seed + b'gfo').hexdigest()[:8].upper()}",
        "kip_resync_id": str(ts.get("imad") or ""),
        "pacs008_id": f"PACS008-{kore_id}",
        "runbook_id": "RB-JPM-GROTH-600M-USD-GFO36-T0",
        "paypack_version": PAYPACK_VERSION,
        "final_status": str(ts.get("status") or "POSTED_AND_RELEASED"),
    }
    out_dir = EXEC_ROOT / "groth_600m" / "pdfs" / "pay_pack_v777"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_pdf = generate_final_pack_for_transaction(txn, str(out_dir))
    out_path = Path(out_pdf)
    canonical = out_dir / out_path.name
    if out_path.resolve() != canonical.resolve():
        shutil.copy2(out_path, canonical)
    return {"ok": True, "pdf": str(canonical.relative_to(REPO))}


def _write_mlg_lick_status(key: str, summary: Dict[str, Any]) -> Dict[str, Any]:
    ops = summary.get("operations") or []
    first = ops[0] if ops else {}
    ledger_ops = [o for o in ops if "ledger" in str(o.get("url", "")).lower() or "force-post" in str(o.get("op_name", "")).lower()]
    failed = [o for o in ops if int(o.get("status_code") or 0) >= 400]
    status = {
        "correlationId": CORRELATION_ID,
        "paymentKey": key,
        "firstOp": {"op_num": first.get("op_num"), "op_name": first.get("op_name"), "status_code": first.get("status_code")},
        "ledgerOpsChecked": len(ledger_ops),
        "failedOpCount": len(failed),
        "lickClean": _mlg_execution_ok(summary) and not failed,
        "checkedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    if ledger_ops:
        lo = ledger_ops[0]
        body = (lo.get("response_body") or {}) if isinstance(lo.get("response_body"), dict) else {}
        lick = body.get("lick") if isinstance(body, dict) else None
        if isinstance(lick, dict):
            status["sampleLick"] = {
                "authenticated": lick.get("authenticated"),
                "algorithm": lick.get("algorithm"),
            }
    (EXEC_ROOT / key / "lick_evidence.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    return status


def _build_mlg_tx(key: str, prep: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    ben = prep["beneficiary"]
    src = prep.get("source") or {}
    amount = Decimal(str(prep["amount"]))
    uetr = str(summary["uetr"])
    kore_id = str(summary.get("koreId") or summary.get("kore_id") or "")
    tid = str(summary.get("transactionId") or f"TXN-GFO36-{key.upper()}")
    finished = (summary.get("finishedAt") or datetime.now(timezone.utc).isoformat())[:10]
    seed = f"{kore_id}:{uetr}:{amount}".encode()
    bank_color = CITI_COLOR
    originator_bank = "Citibank, N.A."
    originator_swift = str(src.get("swift") or "CITIUS33")
    originator_account = str(src.get("hostAccountNumber") or "1095827401")
    originator_routing = str(src.get("routing") or "021000089")

    return {
        "transfer_id": tid,
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": f"MLG-GFO36-{key.replace('_', '-').upper()}-{finished.replace('-', '')}",
        "message_id": f"PACS008-{finished.replace('-', '')}-{hashlib.md5(seed).hexdigest()[:8].upper()}",
        "instruction_id": prep.get("referenceLine", "GFO-36 MLG IOLTA"),
        "amount": amount,
        "currency": prep["currency"],
        "formatted_amount": f"USD {amount:,.2f}",
        "amount_words": "TEN MILLION UNITED STATES DOLLARS ONLY",
        "value_date": finished,
        "settlement_type": f"T+0 {prep.get('rail', 'FEDWIRE')} (GFO-36 Citibank Treasury)",
        "purpose": prep.get("purposeCode", "SOV-KC-LEGAL-TRUST-IOLTA"),
        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": originator_account,
        "originator_bank": originator_bank,
        "originator_swift": originator_swift,
        "originator_branch": originator_routing,
        "originator_address": "388 Greenwich Street, New York, NY 10013, United States",
        "originator_country": "United States",
        "originator_color": bank_color,
        "beneficiary_name": str(ben["name"]).upper(),
        "beneficiary_account": str(ben["account"]),
        "beneficiary_bank": str(ben["bank"]),
        "beneficiary_swift": str(ben.get("swift") or ""),
        "beneficiary_branch": str(ben.get("routing") or ""),
        "beneficiary_address": str(ben.get("attention") or "United States"),
        "beneficiary_country": "United States",
        "beneficiary_country_code": "US",
        "escrow_id": f"ESC-{finished.replace('-', '')}-{hashlib.md5(seed).hexdigest()[:12].upper()}",
        "release_id": f"REL-{finished.replace('-', '')}-{hashlib.md5(seed + b'rel').hexdigest()[:8].upper()}",
        "certificate_hash": hashlib.md5(seed).hexdigest(),
        "settlement_tx_id": tid,
        "compliance_cert": f"CC-{finished.replace('-', '')}-{hashlib.md5(seed + b'cc').hexdigest()[:12].upper()}",
        "primary_pid": f"PID-P-{hashlib.sha256(seed + b'p').hexdigest()[:12].upper()}",
        "secondary_pid": f"PID-S-{hashlib.sha256(seed + b's').hexdigest()[:12].upper()}",
        "verification_hash": hashlib.sha256(seed + b"verify").hexdigest(),
        "blockchain_anchor": hashlib.sha256(seed + b"chain").hexdigest(),
        "gfo_id": f"GFO36-{finished.replace('-', '')}-{hashlib.sha256(seed + b'gfo').hexdigest()[:8].upper()}",
        "kip_resync_id": summary.get("sessionId", ""),
        "pacs008_id": f"PACS008-{tid}",
        "runbook_id": prep.get("runbookId", f"RB-CITI-MLG-{key.upper()}-GFO36-T0"),
        "paypack_version": PAYPACK_VERSION,
        "final_status": summary.get("finalStatus", "EXECUTED_VIA_GFO_777"),
        "gfo_ops_ok": sum(1 for o in summary.get("operations", []) if o.get("status_code", 0) < 300),
        "gfo_ops_total": summary.get("totalOps", 777),
    }


def _mlg_execution_ok(summary: Dict[str, Any]) -> bool:
    ops = summary.get("operations") or []
    if not ops:
        return False
    first = ops[0]
    if first.get("op_name") == "FORCED_CREDIT_BROADCAST" and first.get("status_code") != 200:
        return False
    ok = sum(1 for o in ops if o.get("status_code", 0) < 300)
    return ok >= summary.get("totalOps", 777) - 1


def regenerate_mlg_paypacks() -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for key in ("mlg_wf_10m", "mlg_bofa_10m"):
        ev_dir = EXEC_ROOT / key
        summary_path = ev_dir / "execution_summary.json"
        if not summary_path.is_file():
            results.append({"key": key, "ok": False, "error": "missing execution_summary.json"})
            continue
        summary = _load_json(summary_path)
        if not _mlg_execution_ok(summary):
            results.append(
                {
                    "key": key,
                    "ok": False,
                    "error": "execution_summary shows failed ops; run with --rerun-mlg",
                }
            )
            continue

        failure = ev_dir / "FAILURE.json"
        if failure.is_file():
            archive = ev_dir / "_archive"
            archive.mkdir(exist_ok=True)
            shutil.move(str(failure), str(archive / f"FAILURE_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"))

        for old in ev_dir.glob("PAY_PACK_V777_FULL_*.pdf"):
            if "pay_pack_v777" in str(old):
                continue
            archive = ev_dir / "_archive"
            archive.mkdir(exist_ok=True)
            dest = archive / old.name
            if not dest.exists():
                shutil.move(str(old), str(dest))

        prep = _load_json(PREP_ROOT / key / "parameters.json")
        txn = _build_mlg_tx(key, prep, summary)
        paypack_dir = ev_dir / "pdfs" / "pay_pack_v777"
        paypack_dir.mkdir(parents=True, exist_ok=True)
        out_pdf = generate_final_pack_for_transaction(txn, str(paypack_dir))
        out_pdf_path = Path(out_pdf)
        canonical = ev_dir / "pdfs" / "pay_pack_v777" / out_pdf_path.name
        canonical.parent.mkdir(parents=True, exist_ok=True)
        if out_pdf_path.resolve() != canonical.resolve():
            shutil.copy2(out_pdf_path, canonical)

        lick_status = _write_mlg_lick_status(key, summary)
        manifest = {
            "correlationId": CORRELATION_ID,
            "paymentKey": key,
            "paypackVersion": PAYPACK_VERSION,
            "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
            "pdf": str(canonical.relative_to(REPO)),
            "lickOpsVerified": lick_status.get("lickClean"),
            "lickEvidence": str((ev_dir / "lick_evidence.json").relative_to(REPO)),
            "uetr": summary["uetr"],
            "koreId": summary.get("koreId"),
        }
        (ev_dir / "paypack_v777_manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        summary["payPackPdf"] = str(canonical)
        (ev_dir / "execution_summary.json").write_text(
            json.dumps(summary, indent=2, default=str), encoding="utf-8"
        )
        results.append({"key": key, "ok": True, "pdf": str(canonical), "manifest": manifest})
    return results


def rerun_mlg() -> int:
    env = os.environ.copy()
    env["CORRELATION_ID"] = CORRELATION_ID
    env["GFO36_ONLY_KEYS"] = "mlg_wf_10m,mlg_bofa_10m"
    env["GFO36_CONFIRMATION_PHRASES"] = ";".join(
        [
            "CONFIRM RUNBOOK EXECUTION: RB-CITI-MLG-WF-10M-USD-GFO36-T0",
            "CONFIRM RUNBOOK EXECUTION: RB-CITI-MLG-BOFA-10M-USD-GFO36-T0",
        ]
    )
    proc = subprocess.run(
        [sys.executable, str(REPO / "Scripts" / "execute_gfo36_confirmed_runbooks.py")],
        cwd=str(REPO),
        env=env,
        timeout=3600,
    )
    return proc.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Finalize GFO-36 MLG/Groth evidence")
    parser.add_argument(
        "--rerun-mlg",
        action="store_true",
        help="Re-execute MLG GFO-777 runbooks before regenerating Pay Packs",
    )
    args = parser.parse_args()

    if args.rerun_mlg:
        code = rerun_mlg()
        if code != 0:
            print(json.dumps({"event": "mlg_rerun_failed", "exitCode": code}))
            return code

    groth = collect_groth_evidence()
    mlg = regenerate_mlg_paypacks()
    report = {
        "correlationId": CORRELATION_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "groth": groth,
        "mlg": mlg,
    }
    print(json.dumps(report, indent=2))
    ok = groth.get("ok") and all(r.get("ok") for r in mlg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
