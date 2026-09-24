# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""
FNB ZAR 300k - retrieve POP + statement extract via BankBridge API,
apply full sovereign stack stamp/seal, persist to Sekudu ledger pack evidence/.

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
from typing import Any, Dict, List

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

DEFAULT_PACK = (
    REPO
    / "docs"
    / "ledger_deposits"
    / "fnb_sekudu_300k_zar_20260519_131939"
)
AMOUNT = "300000.00"
AMOUNT_WORDS = "THREE HUNDRED THOUSAND SOUTH AFRICAN RAND ONLY"
SENDER_NAME = "KORE COLLECTIVE (PTY) LTD"
SENDER_BIC = "FIRNZAJJ"
SENDER_ACCOUNT = "KORENET-SYS-LEDGER-ZAR-POOL"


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
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    return {"pack_root": pack_root, "master": master, "verifiable": verifiable, "manifest_path": manifest_path, "manifest": manifest}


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
    }


def sovereign_authority_seal(account_masked: str, kore_id: str) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    seal_id = f"SOV-AUTH-{uuid.uuid4().hex[:12].upper()}"
    seal_hash = hashlib.sha512(
        f"SOVEREIGN-AUTHORITY:{account_masked}:{kore_id}:{seal_id}:{ts}".encode()
    ).hexdigest()
    return {
        "seal_id": seal_id,
        "authority": "KoreNet Sovereign Authority",
        "entity": "Kore Collective Pty Ltd",
        "registration": "2020/118214/07",
        "authorized_by": "BW Maiden / General Benjii",
        "multi_signature": True,
        "threshold": "2-of-2",
        "seal_hash": seal_hash,
        "timestamp": ts,
        "status": "STAMPED_AND_SEALED",
        "lickVersion": "V6",
        "quantumHandshake": "QU.E.S.T-v1.0.0",
    }


def format_pop_txt(data: Dict[str, Any], seal: Dict[str, Any]) -> str:
    api_seal = (data.get("sovereignSeal") or {}).get("sealId", "")
    lines = [
        "=" * 78,
        "PROOF OF PAYMENT - BANK BRIDGE RETRIEVAL",
        "=" * 78,
        f"Document ID   : {data.get('documentId', '')}",
        f"KoreID        : {data.get('koreId', '')}",
        f"UETR          : {data.get('uetr', '')}",
        f"Issued By     : {data.get('issuedBy', '')}",
        f"Branch        : {data.get('branch', '')}",
        f"Beneficiary   : {data.get('beneficiaryName', '')}",
        f"Account       : ****{str(data.get('beneficiaryAccount', ''))[-4:]}",
        f"Amount        : {data.get('currency', 'ZAR')} {data.get('amount', '')}",
        f"Reference     : {data.get('reference', data.get('transactionRef', ''))}",
        f"Status        : {data.get('status', '')}",
        f"Bank Stamp    : {data.get('bankStamp', '')}",
        f"Issued At     : {data.get('issuedAt', '')}",
        "-" * 78,
        "SOVEREIGN STACK - STAMPED AND SEALED",
        f"Seal ID       : {seal.get('seal_id', '')}",
        f"Seal Hash     : {seal.get('seal_hash', '')[:64]}...",
        f"API Seal      : {api_seal}",
        "=" * 78,
        "Source: BankBridge POST /api/v1/BankBridge/pop/retrieve",
        "Evidence class: BANK_BRIDGE_API_RESPONSE (verify against live FNB core when required).",
    ]
    return "\n".join(lines) + "\n"


def format_statement_txt(data: Dict[str, Any], seal: Dict[str, Any]) -> str:
    acct = str(data.get("accountNumber", ""))
    masked = f"****{acct[-4:]}" if len(acct) >= 4 else "****"
    api_seal = (data.get("sovereignSeal") or {}).get("sealId", "")
    lines = [
        "=" * 78,
        "STATEMENT EXTRACT - BANK BRIDGE RETRIEVAL",
        "=" * 78,
        f"Statement No  : {data.get('statementNumber', '')}",
        f"Account       : {masked}",
        f"Account Name  : {data.get('accountName', '')}",
        f"Statement Date: {data.get('statementDate', '')}",
        f"Line          : {data.get('statementLineDescription', '')}",
        f"Credit Total  : {data.get('currency', 'ZAR')} {data.get('creditTotal', '')}",
        f"Bank          : {data.get('bankName', data.get('issuedBy', ''))}",
        f"Bank Stamp    : {data.get('bankStamp', '')}",
        f"Status        : {data.get('status', '')}",
        f"KoreID        : {data.get('koreId', '')}",
        f"UETR          : {data.get('uetr', '')}",
        "-" * 78,
        "SOVEREIGN STACK - STAMPED AND SEALED",
        f"Seal ID       : {seal.get('seal_id', '')}",
        f"Seal Hash     : {seal.get('seal_hash', '')[:64]}...",
        f"API Seal      : {api_seal}",
        "=" * 78,
        "Source: BankBridge POST /api/v1/BankBridge/statement-extract/retrieve",
    ]
    return "\n".join(lines) + "\n"


def retrieve_documents(
    payload: Dict[str, Any], lick_key: bytes, correlation_id: str
) -> Dict[str, Any]:
    extra = {
        "X-Correlation-Id": correlation_id,
        "X-Bank-Connector": "FNB-SA-ZA",
        "X-Bank-SWIFT": "FIRNZAJJ",
        "X-Sovereign-Mode": "true",
        "X-Quantum-Handshake-Complete": "true",
        "x-krpt-route": "fnb-sekudu-300k-pop-statement-sovereign",
    }
    _, pop = api_post(
        "/BankBridge/pop/retrieve",
        payload,
        "bank_pop",
        lick_key=lick_key,
        use_lick=True,
        extra_headers=extra,
    )
    _, stx = api_post(
        "/BankBridge/statement-extract/retrieve",
        payload,
        "bank_statement",
        lick_key=lick_key,
        use_lick=True,
        extra_headers=extra,
    )
    fail_gate("bank_pop", bool(pop.get("success")), f"POP retrieval failed: {pop}")
    fail_gate("bank_statement", bool(stx.get("success")), f"Statement retrieval failed: {stx}")
    return {"pop": pop, "statement": stx}


def persist_evidence(
    ctx: Dict[str, Any],
    docs: Dict[str, Any],
    correlation_id: str,
) -> Dict[str, Any]:
    master = ctx["master"]
    verifiable: Path = ctx["verifiable"]
    evidence = verifiable / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)

    masked = master["beneficiary"].get("account_masked", "****5498")
    seal = sovereign_authority_seal(masked, master["koreId"])
    ts_slug = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    pop_json_name = f"FNB_POP_BANKBRIDGE_{ts_slug}.json"
    stx_json_name = f"FNB_STATEMENT_BANKBRIDGE_{ts_slug}.json"
    pop_txt_name = f"FNB_POP_STAMPED_SEALED_{ts_slug}.txt"
    stx_txt_name = f"FNB_STATEMENT_STAMPED_SEALED_{ts_slug}.txt"
    seal_name = f"SOVEREIGN_AUTHORITY_SEAL_{ts_slug}.json"
    summary_name = f"BANK_RETRIEVAL_SUMMARY_{ts_slug}.json"

    (evidence / pop_json_name).write_text(json.dumps(docs["pop"], indent=2), encoding="utf-8")
    (evidence / stx_json_name).write_text(json.dumps(docs["statement"], indent=2), encoding="utf-8")
    (evidence / pop_txt_name).write_text(format_pop_txt(docs["pop"], seal), encoding="utf-8")
    (evidence / stx_txt_name).write_text(format_statement_txt(docs["statement"], seal), encoding="utf-8")
    (evidence / seal_name).write_text(json.dumps(seal, indent=2), encoding="utf-8")

    summary = {
        "correlationId": correlation_id,
        "retrievedAtUtc": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "koreId": master["koreId"],
        "uetr": master["uetr"],
        "bankConnector": docs["pop"].get("bankConnector", "FNB-SA-ZA"),
        "popDocumentId": docs["pop"].get("documentId"),
        "statementDocumentId": docs["statement"].get("documentId"),
        "popApiSeal": docs["pop"].get("sovereignSeal"),
        "statementApiSeal": docs["statement"].get("sovereignSeal"),
        "localSovereignSeal": seal,
        "files": {
            "popJson": pop_json_name,
            "statementJson": stx_json_name,
            "popTxt": pop_txt_name,
            "statementTxt": stx_txt_name,
            "sovereignSeal": seal_name,
        },
        "disclaimer": (
            "Documents retrieved via KoreNet BankBridge API. "
            "Confirm against FNB core banking / open banking where regulatory proof is required."
        ),
    }
    (evidence / summary_name).write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return {
        "summary": summary,
        "filenames": [pop_json_name, stx_json_name, pop_txt_name, stx_txt_name, seal_name, summary_name],
        "pop_ref": docs["pop"].get("documentId", ""),
        "stx_ref": docs["statement"].get("statementNumber", ""),
    }


def append_ledger_row(verifiable: Path, master: Dict[str, Any], saved: Dict[str, Any]) -> str:
    ledger_path = verifiable / "ledger.csv"
    pop_files = ",".join(f for f in saved["filenames"] if "POP" in f)
    stx_line = saved["stx_ref"]
    recorded = datetime.now(timezone.utc).isoformat()
    fields = [
        f"{master['entryId']}-BB",
        recorded,
        "BANK_BRIDGE_EVIDENCE",
        master.get("amountZAR", AMOUNT),
        "ZAR",
        master["beneficiary"]["account_name"],
        master["beneficiary"]["bank_name"],
        master["beneficiary"]["account_number"],
        master["beneficiary"].get("account_masked", "****5498"),
        "BANK_API",
        "POP_AND_STATEMENT_RETRIEVAL",
        saved["summary"]["correlationId"],
        master.get("bankReference", ""),
        pop_files,
        stx_line,
        "BANK_BRIDGE_RETRIEVED",
    ]
    row_hash = sha256_row(fields)
    row = ",".join(fields + [row_hash])
    with ledger_path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(row + "\n")
    return row_hash


def refresh_manifest(ctx: Dict[str, Any]) -> None:
    verifiable: Path = ctx["verifiable"]
    manifest_path: Path = ctx["manifest_path"]
    manifest = dict(ctx["manifest"])
    file_entries: List[Dict[str, str]] = []
    for rel in sorted(verifiable.rglob("*")):
        if rel.is_file():
            rel_name = str(rel.relative_to(verifiable)).replace("\\", "/")
            file_entries.append({"name": rel_name, "sha256": sha256_file(rel)})
    manifest["bank_evidence_status"] = "BANK_BRIDGE_POP_AND_STATEMENT_RETRIEVED"
    manifest["bank_retrieval_at_utc"] = datetime.now(timezone.utc).isoformat()
    manifest["files"] = file_entries
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def update_master_index(pack_root: Path, master: Dict[str, Any], saved: Dict[str, Any]) -> None:
    master = dict(master)
    master["bankEvidenceStatus"] = "BANK_BRIDGE_POP_AND_STATEMENT_RETRIEVED"
    master["bankEvidenceRetrievedAt"] = datetime.now(timezone.utc).isoformat()
    master["bankEvidence"] = saved["summary"]
    (pack_root / "MASTER_INDEX.json").write_text(json.dumps(master, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path, default=DEFAULT_PACK)
    parser.add_argument("--mode", default=os.getenv("KORENET_EXECUTION_MODE", ""))
    args = parser.parse_args()
    mode = (args.mode or "").strip().lower()
    if mode != "execute":
        logger.error("Set KORENET_EXECUTION_MODE=execute or pass --mode execute")
        return 1

    assert_production_environment()
    correlation_id = str(uuid.uuid4())
    logger.info("correlationId=%s API=%s", correlation_id, API_BASE)

    ctx = load_pack_context(args.pack.resolve())
    lick_key = fetch_lick_hmac_key_from_azure()
    fail_gate("lick", bool(lick_key), "LICK HMAC key required from Azure KV / env")

    payload = bank_bridge_payload(ctx["master"])
    docs = retrieve_documents(payload, lick_key, correlation_id)
    saved = persist_evidence(ctx, docs, correlation_id)
    row_hash = append_ledger_row(ctx["verifiable"], ctx["master"], saved)
    refresh_manifest(ctx)
    update_master_index(ctx["pack_root"], ctx["master"], saved)

    logger.info("Evidence saved under %s/evidence/", ctx["verifiable"])
    logger.info("Ledger row appended row_sha256=%s", row_hash)
    print(json.dumps({"ok": True, "correlationId": correlation_id, "saved": saved["summary"]}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FailGateError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc
