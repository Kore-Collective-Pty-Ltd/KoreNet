#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Retrieve bilateral bank documents via BankBridge sovereign-stack/full-retrieve.

Per side (stamped + sealed .txt + .json under evidence pack):
  Sender (FNB):   MT900, MT950, POP (proof of payment / receipt), outbound settlement, statement
  Receiver (Lloyds): MT910, MT950, inbound settlement, pacs.002, statement

Usage:
  set KORENET_API_URL=https://api.korenet.cloud
  set FOURONE7_REQUIRE_SOVEREIGN_STACK=1
  python Scripts/retrieve_sovereign_stack_bank_documents.py
  python Scripts/retrieve_sovereign_stack_bank_documents.py --kore-id KORE-TXN-... --uetr <uuid>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types  # noqa: E402

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.fourone7_bank_bridge import (  # noqa: E402
    SovereignStackError,
    build_bank_bridge_payload,
    retrieve_and_persist_bilateral,
)
from korenet_infrastructure.sovereign.fourone7_vault_orchestrator import (  # noqa: E402
    FNB_ORDERING_BIC,
    LLOYDS_BENEFICIARY_BIC,
    TXN_AMOUNT_EUR,
    TXN_CURRENCY,
    TXN_KORE_ID,
)

TARGET_DOCS = {
    "sender": [
        ("mt900Confirmation", "MT900"),
        ("mt950Statement", "MT950"),
        ("proofOfPayment", "POP / payment receipt"),
        ("outboundPaymentConfirmation", "Outbound settlement receipt"),
        ("statementExtract", "Statement extract"),
    ],
    "receiver": [
        ("mt910Confirmation", "MT910"),
        ("mt950Statement", "MT950"),
        ("inboundSettlementConfirmation", "Inbound settlement receipt"),
        ("statementExtract", "Statement extract"),
        ("pacs002Status", "pacs.002 settlement status"),
    ],
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _doc_present(side_data: Dict[str, Any], key: str) -> bool:
    doc = (side_data.get("documents") or {}).get(key)
    return isinstance(doc, dict) and doc.get("success", True)


def _summarize_side(side_key: str, unified: Dict[str, Any]) -> List[Dict[str, str]]:
    side_data = unified.get(side_key) or {}
    rows: List[Dict[str, str]] = []
    folder = "sender" if side_key == "senderBank" else "receiver"
    for doc_key, label in TARGET_DOCS[folder]:
        ok = _doc_present(side_data, doc_key)
        doc = (side_data.get("documents") or {}).get(doc_key) or {}
        seal = (doc.get("sovereignSeal") or {}).get("sealId", "")
        rows.append(
            {
                "side": folder,
                "document": label,
                "key": doc_key,
                "status": "OK" if ok else "MISSING",
                "documentId": str(doc.get("documentId", "")),
                "sovereignSeal": seal,
                "bankStamp": str(doc.get("bankStamp", "")),
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Sovereign stack bank document retrieval")
    parser.add_argument("--kore-id", default=TXN_KORE_ID)
    parser.add_argument("--uetr", default="", help="UETR (dashed or hex); generated if omitted")
    parser.add_argument("--amount", type=float, default=TXN_AMOUNT_EUR)
    parser.add_argument("--currency", default=TXN_CURRENCY)
    parser.add_argument("--sender-bic", default=FNB_ORDERING_BIC)
    parser.add_argument("--receiver-bic", default=LLOYDS_BENEFICIARY_BIC)
    parser.add_argument(
        "--evidence-dir",
        default="",
        help="Output pack directory (default: sovereign_evidence/bank_retrieve/<timestamp>)",
    )
    args = parser.parse_args()

    os.environ.setdefault("KORENET_API_URL", "https://api.korenet.cloud")
    os.environ.setdefault("FOURONE7_REQUIRE_SOVEREIGN_STACK", "1")
    os.environ.setdefault("FOURONE7_REQUIRE_FULL_BILATERAL", "1")
    os.environ.setdefault("KORENET_API_TIMEOUT", "90")
    # Faster off-Azure auth (avoid long IMDS waits before Azure CLI)
    os.environ.setdefault("AZURE_IDENTITY_DISABLE_CP", "1")
    os.environ.setdefault(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(REPO / "deployments" / "sovereign_evidence"),
    )

    uetr = args.uetr.strip() or uuid.uuid4().hex.upper()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    if args.evidence_dir:
        pack_dir = Path(args.evidence_dir)
    else:
        pack_dir = (
            Path(os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"])
            / "bank_retrieve"
            / f"STACK-{run_id}"
        )
    pack_dir.mkdir(parents=True, exist_ok=True)

    payload = build_bank_bridge_payload(
        kore_id=args.kore_id,
        uetr=uetr,
        amount_eur=args.amount,
        currency=args.currency,
        sender_bic=args.sender_bic,
        receiver_bic=args.receiver_bic,
    )
    correlation_id = f"bank-retrieve-{run_id}"

    try:
        unified, index = retrieve_and_persist_bilateral(
            pack_dir, payload, dict(os.environ), correlation_id
        )
    except SovereignStackError as exc:
        print(json.dumps({"success": False, "error": str(exc)}, indent=2))
        return 2

    checklist = _summarize_side("senderBank", unified) + _summarize_side("receiverBank", unified)
    missing = [r for r in checklist if r["status"] != "OK"]

    out = {
        "success": True,
        "retrievalMode": unified.get("retrievalMode"),
        "unifiedPackId": unified.get("unifiedPackId"),
        "koreId": unified.get("koreId"),
        "uetr": unified.get("uetr"),
        "sovereignStackStatus": (unified.get("sovereignStack") or {}).get("status"),
        "evidence_pack_dir": str(pack_dir),
        "bank_documents_dir": str(pack_dir / "bank_documents"),
        "bilateral_index": index.get("unifiedJson"),
        "checklist": checklist,
        "missing_count": len(missing),
        "retrieved_at_utc": _utc_now(),
    }
    (pack_dir / "retrieval_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0 if not missing else 3


if __name__ == "__main__":
    raise SystemExit(main())
