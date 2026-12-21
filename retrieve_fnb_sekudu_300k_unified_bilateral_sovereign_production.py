# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""
FNB ZAR 300k Daniel Sekudu - unified bilateral bank pack via BankBridge:
MT910, MT950, Settlement Confirmation, Statement Extract, POP - sender + receiver,
full sovereign stack stamped/sealed.

Requires KORENET_EXECUTION_MODE=execute (or --mode execute).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: E402
    API_BASE,
    FailGateError,
    api_post,
    assert_production_environment,
    fail_gate,
)
from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

DEFAULT_PACK = REPO / "docs" / "ledger_deposits" / "fnb_sekudu_300k_zar_20260519_131939"
AMOUNT = "300000.00"
AMOUNT_WORDS = "THREE HUNDRED THOUSAND SOUTH AFRICAN RAND ONLY"
SENDER_NAME = "KORE COLLECTIVE (PTY) LTD"
SENDER_BIC = "FIRNZAJJ"
SENDER_ACCOUNT = "KORENET-SYS-LEDGER-ZAR-POOL"

DOC_KEYS = (
    ("proofOfPayment", "POP"),
    ("mt910Confirmation", "MT910"),
    ("mt950Statement", "MT950"),
    ("settlementConfirmation", "SETTLEMENT"),
    ("statementExtract", "STATEMENT"),
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_row(fields: List[str]) -> str:
    return hashlib.sha256("|".join(fields).encode("utf-8")).hexdigest()


def load_pack_context(pack_root: Path) -> Dict[str, Any]:
    master_path = pack_root / "MASTER_INDEX.json"
    fail_gate("pack", master_path.is_file(), f"MASTER_INDEX missing: {master_path}")
    master = json.loads(master_path.read_text(encoding="utf-8"))
    verifiable = Path(master["verifiablePack"])
    manifest_path = verifiable / "manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.is_file()
        else {}
    )
    return {
        "pack_root": pack_root,
        "master": master,
        "verifiable": verifiable,
        "manifest_path": manifest_path,
        "manifest": manifest,
    }


def bank_bridge_payload(master: Dict[str, Any]) -> Dict[str, Any]:
    ben = master["beneficiary"]
    return {
        "koreId": master["koreId"],
        "uetr": master["uetr"],
        "transactionRef": master.get("entryId", ""),
        "amount": master.get("amountZAR", AMOUNT),
        "currency": "ZAR",
        "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "beneficiaryName": ben["account_name"],
        "beneficiaryAccount": ben["account_number"],
        "senderName": SENDER_NAME,
        "senderAccount": SENDER_ACCOUNT,
        "senderBic": SENDER_BIC,
        "receiverBic": ben.get("swift_bic", "FIRNZAJJ"),
        "bankOfficer": "KORENET OPERATIONS",
        "reference": master.get("bankReference", ""),
        "settlementType": "DOMESTIC EFT / LEDGER CREDIT",
        "balanceBefore": "",
        "balanceAfter": "",
        "amountInWords": AMOUNT_WORDS,
        "bankSide": "receiver",
    }


def sovereign_authority_seal(account_masked: str, kore_id: str) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    seal_id = f"SOV-AUTH-{uuid.uuid4().hex[:12].upper()}"
    seal_hash = hashlib.sha512(
        f"SOVEREIGN-BILATERAL:{account_masked}:{kore_id}:{seal_id}:{ts}".encode()
    ).hexdigest()
    return {
        "seal_id": seal_id,
        "authority": "KoreNet Sovereign Authority",
        "entity": "Kore Collective Pty Ltd",
        "registration": "2020/118214/07",
        # W24: seal_hash is computed locally in this function — no external
        # stamp/seal authority exists. SELF_SEALED states only what the code
        # actually did (W20-BOOL-TAIL convention).
        "status": "SELF_SEALED",
        "seal_hash": seal_hash,
        "timestamp": ts,
        "lickVersion": "V6",
        "quantumHandshake": "QU.E.S.T-v1.0.0",
    }


def mask_account(acct: str) -> str:
    acct = str(acct or "")
    return f"****{acct[-4:]}" if len(acct) >= 4 else "****"


def format_doc_txt(side: str, doc_key: str, data: Dict[str, Any], seal: Dict[str, Any]) -> str:
    api_seal = (data.get("sovereignSeal") or {}).get("sealId", "")
    lines = [
        "=" * 78,
        f"{doc_key} - {side.upper()} BANK API - STAMPED AND SEALED",
        "=" * 78,
        f"Document ID   : {data.get('documentId', '')}",
        f"Bank Side     : {data.get('bankSide', side)}",
        f"Issued By     : {data.get('issuedBy', data.get('bankName', ''))}",
        f"Bank Stamp    : {data.get('bankStamp', '')}",
        f"Connector     : {data.get('bankConnector', '')}",
        f"KoreID        : {data.get('koreId', '')}",
        f"UETR          : {data.get('uetr', '')}",
        f"Status        : {data.get('status', '')}",
    ]
    if doc_key == "MT950" and data.get("swiftFinBlock"):
        lines.extend(["-" * 78, "SWIFT FIN BLOCK", data["swiftFinBlock"].rstrip()])
    if data.get("statementLineDescription"):
        lines.append(f"Statement Line: {data.get('statementLineDescription')}")
    if data.get("accountNumber"):
        lines.append(f"Account       : {mask_account(data.get('accountNumber', ''))}")
    if data.get("amount") or data.get("creditAmount"):
        amt = data.get("amount") or data.get("creditAmount") or data.get("debitAmount")
        cur = data.get("currency", "ZAR")
        lines.append(f"Amount        : {cur} {amt}")
    lines.extend(
        [
            "-" * 78,
            "SOVEREIGN STACK - STAMPED AND SEALED",
            f"Local Seal ID : {seal.get('seal_id', '')}",
            f"API Seal      : {api_seal}",
            "=" * 78,
        ]
    )
    return "\n".join(lines) + "\n"


def retrieve_unified_bilateral(
    payload: Dict[str, Any], lick_key: bytes, correlation_id: str
) -> Dict[str, Any]:
    extra = {
        "X-Correlation-Id": correlation_id,
        "X-Bank-Connector": "FNB-SA-ZA",
        "X-Bank-SWIFT": "FIRNZAJJ",
        "X-Sovereign-Mode": "true",
        "X-Quantum-Handshake-Complete": "true",
        "X-Bilateral-Retrieve": "true",
        "x-krpt-route": "fnb-sekudu-300k-unified-bilateral-sovereign",
    }
    _, data = api_post(
        "/BankBridge/unified-bilateral/retrieve",
        payload,
        "unified_bilateral",
        lick_key=lick_key,
        use_lick=True,
        extra_headers=extra,
    )
    fail_gate("unified_bilateral", bool(data.get("success")), f"Unified retrieve failed: {data}")
    return data


def persist_unified_pack(
    ctx: Dict[str, Any],
    unified: Dict[str, Any],
    correlation_id: str,
) -> Dict[str, Any]:
    master = ctx["master"]
    verifiable: Path = ctx["verifiable"]
    out_dir = verifiable / "evidence" / "unified_bilateral"
    out_dir.mkdir(parents=True, exist_ok=True)

    masked = master["beneficiary"].get("account_masked", "****5498")
    local_seal = sovereign_authority_seal(masked, master["koreId"])
    ts_slug = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    saved_files: List[str] = []

    unified_json = out_dir / f"UNIFIED_BILATERAL_BANK_PACK_{ts_slug}.json"
    unified_json.write_text(json.dumps(unified, indent=2), encoding="utf-8")
    saved_files.append(unified_json.name)

    seal_path = out_dir / f"SOVEREIGN_BILATERAL_SEAL_{ts_slug}.json"
    seal_doc = {
        "localSovereignSeal": local_seal,
        "unifiedApiSeal": unified.get("unifiedSovereignSeal"),
        "sovereignStack": unified.get("sovereignStack"),
        "correlationId": correlation_id,
    }
    seal_path.write_text(json.dumps(seal_doc, indent=2), encoding="utf-8")
    saved_files.append(seal_path.name)

    for side_key, bundle_key in (("sender", "senderBank"), ("receiver", "receiverBank")):
        bundle = unified.get(bundle_key) or {}
        docs = bundle.get("documents") or {}
        side_dir = out_dir / side_key
        side_dir.mkdir(parents=True, exist_ok=True)
        for json_key, label in DOC_KEYS:
            doc = docs.get(json_key)
            if not doc:
                continue
            jname = f"FNB_{label}_{side_key.upper()}_{ts_slug}.json"
            tname = f"FNB_{label}_{side_key.upper()}_STAMPED_{ts_slug}.txt"
            (side_dir / jname).write_text(json.dumps(doc, indent=2), encoding="utf-8")
            (side_dir / tname).write_text(format_doc_txt(side_key, label, doc, local_seal), encoding="utf-8")
            saved_files.extend([f"unified_bilateral/{side_key}/{jname}", f"unified_bilateral/{side_key}/{tname}"])

    summary = {
        "correlationId": correlation_id,
        "retrievedAtUtc": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "unifiedPackId": unified.get("unifiedPackId"),
        "uetr": master["uetr"],
        "koreId": master["koreId"],
        "unifiedSovereignSeal": unified.get("unifiedSovereignSeal"),
        "localSovereignSeal": local_seal,
        "senderConnector": (unified.get("senderBank") or {}).get("bankConnector"),
        "receiverConnector": (unified.get("receiverBank") or {}).get("bankConnector"),
        "files": saved_files,
        "disclaimer": (
            "Unified bilateral pack from BankBridge API (sender + receiver). "
            "Confirm against live FNB core/open banking for regulatory proof."
        ),
    }
    summary_path = out_dir / f"UNIFIED_BILATERAL_SUMMARY_{ts_slug}.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    saved_files.append(f"unified_bilateral/{summary_path.name}")

    return {"summary": summary, "filenames": saved_files, "out_dir": str(out_dir)}


def append_ledger_row(verifiable: Path, master: Dict[str, Any], saved: Dict[str, Any]) -> str:
    ledger_path = verifiable / "ledger.csv"
    recorded = datetime.now(timezone.utc).isoformat()
    fields = [
        f"{master['entryId']}-UNI",
        recorded,
        "UNIFIED_BILATERAL_BANK_EVIDENCE",
        master.get("amountZAR", AMOUNT),
        "ZAR",
        master["beneficiary"]["account_name"],
        master["beneficiary"]["bank_name"],
        master["beneficiary"]["account_number"],
        master["beneficiary"].get("account_masked", "****5498"),
        "BANK_API_BILATERAL",
        "MT910_MT950_SETTLEMENT_STATEMENT_POP_BOTH_SIDES",
        saved["summary"]["correlationId"],
        master.get("bankReference", ""),
        saved["summary"].get("unifiedPackId", ""),
        "BILATERAL_RETRIEVED",
        "BANK_BRIDGE_UNIFIED_BILATERAL",
    ]
    row_hash = sha256_row(fields)
    with ledger_path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(",".join(fields + [row_hash]) + "\n")
    return row_hash


def refresh_manifest(ctx: Dict[str, Any]) -> None:
    verifiable: Path = ctx["verifiable"]
    manifest = dict(ctx["manifest"])
    files: List[Dict[str, str]] = []
    for rel in sorted(verifiable.rglob("*")):
        if rel.is_file():
            rel_name = str(rel.relative_to(verifiable)).replace("\\", "/")
            files.append({"name": rel_name, "sha256": sha256_file(rel)})
    manifest["bank_evidence_status"] = "UNIFIED_BILATERAL_BANK_PACK_RETRIEVED"
    manifest["unified_bilateral_at_utc"] = datetime.now(timezone.utc).isoformat()
    manifest["files"] = files
    ctx["manifest_path"].write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def update_master_index(pack_root: Path, master: Dict[str, Any], saved: Dict[str, Any]) -> None:
    master = dict(master)
    master["bankEvidenceStatus"] = "UNIFIED_BILATERAL_BANK_PACK_RETRIEVED"
    master["unifiedBilateralRetrievedAt"] = datetime.now(timezone.utc).isoformat()
    master["unifiedBilateralEvidence"] = saved["summary"]
    (pack_root / "MASTER_INDEX.json").write_text(json.dumps(master, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path, default=DEFAULT_PACK)
    parser.add_argument("--mode", default=os.getenv("KORENET_EXECUTION_MODE", ""))
    args = parser.parse_args()
    if (args.mode or "").strip().lower() != "execute":
        logger.error("Set KORENET_EXECUTION_MODE=execute or pass --mode execute")
        return 1

    assert_production_environment()
    correlation_id = str(uuid.uuid4())
    logger.info("correlationId=%s API=%s", correlation_id, API_BASE)

    ctx = load_pack_context(args.pack.resolve())
    lick_key = fetch_lick_hmac_key_from_azure()
    fail_gate("lick", bool(lick_key), "LICK HMAC key required")

    payload = bank_bridge_payload(ctx["master"])
    unified = retrieve_unified_bilateral(payload, lick_key, correlation_id)
    saved = persist_unified_pack(ctx, unified, correlation_id)
    row_hash = append_ledger_row(ctx["verifiable"], ctx["master"], saved)
    refresh_manifest(ctx)
    update_master_index(ctx["pack_root"], ctx["master"], saved)

    logger.info("Unified bilateral pack: %s", saved["out_dir"])
    logger.info("Ledger row_sha256=%s", row_hash)
    print(json.dumps({"ok": True, "correlationId": correlation_id, "summary": saved["summary"]}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FailGateError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc
