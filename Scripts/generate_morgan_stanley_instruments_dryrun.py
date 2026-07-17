# -*- coding: utf-8 -*-
"""Dry-run document pack generation for Morgan Stanley (MSNYUS33) instruments.

Does NOT post to ledger, settle, or execute runbooks - PDF/manifest generation only.
correlationId: SOV-MS-INSTRUMENTS-DRYRUN-20260521
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "services" / "ncd-portal"))

EVIDENCE = REPO / "deployments" / "sovereign_evidence" / "morgan_stanley_instruments"
EVIDENCE.mkdir(parents=True, exist_ok=True)
os.makedirs("C:/data/packs", exist_ok=True)

from app import generate_ncd_pack  # noqa: E402

CORRELATION_ID = os.environ.get(
    "CORRELATION_ID", "SOV-MS-TB-SURETY-20260521"
)
TREASURY_ACCOUNT = "SOV-MSNYUS33-9401238847"

COMMON = {
    "bank_name": "Morgan Stanley Bank, N.A.",
    "swift_code": "MSNYUS33",
    "bank_address": "1585 Broadway, New York, NY 10036, United States",
    "bank_jurisdiction": "Namibia (NAM sovereign corridor) / Morgan Stanley balance sheet",
    "currency": "USD",
    "period_years": 5,
    "coupon_rate": "5.00",
    "callable": True,
    "puttable": True,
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
    "beneficiary_name": "Kore Collective (Pty) Ltd",
    "beneficiary_bank": "Morgan Stanley Bank, N.A.",
    "beneficiary_account_name": "Morgan Stanley Sovereign Nostro Pool",
    "beneficiary_account_number": TREASURY_ACCOUNT,
    "beneficiary_account_type": "NOSTRO",
    "originating_account": TREASURY_ACCOUNT,
    "originating_bank": "Morgan Stanley Bank, N.A.",
    "originating_bank_branch": "New York",
    "cis_ref": f"MSNYUS33-NAM-{CORRELATION_ID}",
}

INSTRUMENTS = [
    {
        **COMMON,
        "instrument_type": "NCD",
        "amount": "50000000000",
        "immediate_put": False,
        "notes": "50B NCD 5Y 5pct on MS balance sheet NAM corridor",
    },
    {
        **COMMON,
        "instrument_type": "PROMISSORY_BOND",
        "amount": "1000000000",
        "callable": True,
        "puttable": True,
        "immediate_put": True,
        "credit_wrap_provider": "Lloyds Banking Group plc",
        "credit_wrap_bic": "LOYDGB2LXXX",
        "credit_wrap_ratio_pct": "200",
        "notes": "1B promissory bond immediately callable 200pct Lloyds wrap",
    },
    {
        **COMMON,
        "instrument_type": "TREASURY_BILL",
        "amount": "10000000000",
        "period_years": 1,
        "coupon_rate": "4.25",
        "callable": True,
        "puttable": True,
        "immediate_put": False,
        "notes": "10B T-Bill 1Y 4.25pct MS NAM corridor sovereign treasury bill",
    },
    {
        **COMMON,
        "instrument_type": "SOVEREIGN_SURETY",
        "amount": "2000000000",
        "callable": True,
        "puttable": True,
        "immediate_put": True,
        "credit_wrap_provider": "Lloyds Banking Group plc",
        "credit_wrap_bic": "LOYDGB2LXXX",
        "credit_wrap_ratio_pct": "200",
        "notes": "2B sovereign surety immediately callable 200pct Lloyds wrap",
    },
]


def _filtered_instruments() -> list[dict]:
    only = os.environ.get("MS_INSTRUMENT_TYPES", "").strip()
    if not only:
        return INSTRUMENTS
    allowed = {t.strip().upper() for t in only.split(",")}
    return [s for s in INSTRUMENTS if s.get("instrument_type", "").upper() in allowed]


def main() -> int:
    results = []
    for spec in _filtered_instruments():
        params = {k: v for k, v in spec.items() if k != "notes"}
        out = generate_ncd_pack(params)
        results.append(
            {
                "correlationId": CORRELATION_ID,
                "spec_notes": spec.get("notes"),
                "success": out.get("success"),
                "error": out.get("error"),
                "ncd_id": (out.get("manifest") or {}).get("ncd_id"),
                "isin": (out.get("manifest") or {}).get("isin"),
                "cusip": (out.get("manifest") or {}).get("cusip"),
                "pack_dir": out.get("pack_dir"),
                "zip_file": out.get("zip_file"),
                "files": out.get("files"),
            }
        )
    summary_path = EVIDENCE / f"ms_instruments_dryrun_summary_{CORRELATION_ID}.json"
    summary_path.write_text(json.dumps({"instruments": results}, indent=2), encoding="utf-8")
    print(json.dumps({"summary": str(summary_path), "instruments": results}, indent=2))
    return 0 if all(r.get("success") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
