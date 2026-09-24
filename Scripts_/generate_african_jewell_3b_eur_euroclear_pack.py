#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dry-run African Jewell EUR 3B sovereign bond pack with Euroclear registration certificates.

Does NOT post to ledger, settle, or execute runbooks - PDF/manifest generation only.
correlationId: SOV-AFRICAN-JEWELL-3B-EUR-EUROCLEAR
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "services" / "ncd-portal"))

os.environ.setdefault("AUTH_SESSION_SECRET", "dev-auth-session-local-pack-gen")
os.environ.setdefault("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")
os.environ.setdefault("KORENET_SIGNING_KEY", "dev-signing-key-0123456789abcdef")

EVIDENCE = REPO / "deployments" / "sovereign_evidence" / "african_jewell_3b_eur"
EVIDENCE.mkdir(parents=True, exist_ok=True)
os.makedirs("C:/data/packs", exist_ok=True)

from app import generate_ncd_pack  # noqa: E402

CORRELATION_ID = os.environ.get("CORRELATION_ID", "SOV-AFRICAN-JEWELL-3B-EUR-EUROCLEAR")
CRM_INSTRUMENT_ID = "140c91dc-22a0-42"

INSTRUMENT = {
    "instrument_type": "SOVEREIGN_SURETY",
    "bank_name": "BNP Paribas SA",
    "swift_code": "BNPAFRPP",
    "bank_address": "16 Boulevard des Italiens, 75009 Paris, France",
    "bank_jurisdiction": "France / Euroclear eligible corridor",
    "currency": "EUR",
    "amount": "3000000000",
    "period_years": 10,
    "coupon_rate": "4.75",
    "callable": True,
    "puttable": True,
    "immediate_put": True,
    "long_form": True,
    "include_pacs": True,
    "include_mt103": True,
    "include_isin": True,
    "include_clearstream": True,
    "include_euroclear": True,
    "include_binance": True,
    "include_bloomberg": True,
    "register_okx": True,
    "tokenise_beneficiary": True,
    "beneficiary_name": "African Jewell (Pty) Ltd",
    "beneficiary_bank": "BNP Paribas SA",
    "beneficiary_account_name": "African Jewell Sovereign Treasury Account",
    "beneficiary_account_number": "SOV-AJ-EUR-3B-001",
    "beneficiary_account_type": "NOSTRO",
    "originating_account": "SOV-KORE-EUR-TREASURY",
    "originating_bank": "BNP Paribas SA",
    "originating_bank_branch": "Paris Operations Centre",
    "cis_ref": f"AFRICAN-JEWELL-3B-EUR-{CORRELATION_ID}",
    "credit_wrap_provider": "Lloyd's Banking Group plc",
    "credit_wrap_bic": "LOYDGB2LXXX",
    "credit_wrap_ratio_pct": "200",
    "notes": (
        "African Jewell Sovereign Bond EUR 3B - redo Euroclear registration and "
        "sovereign certificate issuance (CRM instrument 140c91dc-22a0-42)"
    ),
}


def main() -> int:
    params = {k: v for k, v in INSTRUMENT.items() if k != "notes"}
    out = generate_ncd_pack(params)
    result = {
        "correlationId": CORRELATION_ID,
        "crmInstrumentId": CRM_INSTRUMENT_ID,
        "instrumentName": "African Jewell Sovereign Bond EUR 3B",
        "specNotes": INSTRUMENT.get("notes"),
        "success": out.get("success"),
        "error": out.get("error"),
        "ncd_id": (out.get("manifest") or {}).get("ncd_id"),
        "isin": (out.get("manifest") or {}).get("isin"),
        "cusip": (out.get("manifest") or {}).get("cusip"),
        "pack_dir": out.get("pack_dir"),
        "zip_file": out.get("zip_file"),
        "euroclearIncluded": True,
        "files": out.get("files"),
        "documentOnly": True,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
    manifest_path = EVIDENCE / f"african_jewell_3b_eur_manifest_{uuid.uuid4().hex[:8]}.json"
    manifest_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    result["manifestPath"] = str(manifest_path)
    print(json.dumps(result, indent=2))
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
