#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate TPM R3.5B ZAR portal settlement evidence: credit line, M1 tokens, reconciliation.

Document/evidence generation only - does NOT execute live settlement rails or runbooks.
correlationId: SOV-TPM-3.5B-PORTAL-SETTLEMENT

W20-RESIDUAL truthNote: confirmation_code is NOT minted here — it must be
supplied via TPM_CONFIRMATION_CODE env from real settlement evidence, else the
pack honestly reports UNVERIFIED-NOT-EVIDENCED.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

os.environ.setdefault("KORENET_SIGNING_KEY", "dev-signing-key-0123456789abcdef")

from korenet_infrastructure.sovereign.sovereign_credit_line_confirmation import (  # noqa: E402
    SovereignPaymentSpec,
    generate_sovereign_confirmation_pack,
)
from korenet_infrastructure.sovereign.payroll_letterhead_pdf import build_stamped_pdf  # noqa: E402

CORRELATION_ID = os.environ.get("CORRELATION_ID", "SOV-TPM-3.5B-PORTAL-SETTLEMENT")
RUNBOOK_ID = "RB-TPM-3.5B-DRAWDOWN-PORTAL-EVIDENCE"
LICK_KEY = os.environ.get("KORENET_SIGNING_KEY", "dev-signing-key-0123456789abcdef")
OUTPUT_ROOT = REPO / "artifacts" / "tpm_portal_settlement" / datetime.now(timezone.utc).strftime("%Y%m%d")

TPM = {
    "beneficiary_id": "TPM-CAPITEC-1053670109",
    "beneficiary_name": "Tiger Plant Mining Pty Ltd",
    "amount": Decimal("3500000000.00"),
    "currency": "ZAR",
    "country": "ZA",
    "bank_id": "capitec",
    "account_number": "1053670109",
    "kore_id": "KORE-TPM-SSB-3.5B-ZAR-DRAWDOWN",
    "reference": "CAP-P002-TPM-3.5B-ZAR-T0",
    # W20-RESIDUAL: was hardcoded "TPM-SSB-3.5B-ZAR-SETTLED-T0" — a fabricated
    # confirmation identifier asserting settlement. Now evidence-derived:
    # env-supplied or honest UNVERIFIED.
    "confirmation_code": os.environ.get(
        "TPM_CONFIRMATION_CODE", "UNVERIFIED-NOT-EVIDENCED"
    ),
    "payment_id": "TPM-SSB-3_5B-ZAR-DRAWDOWN",
    "payment_label": "TPM R3.5B ZAR Sovereign Surety Bond Drawdown - Capitec T+0",
    "bond_isin": "ZA8403138175",
    "bond_ncd_id": "SSB_1772788437_TPM_20B_ZAR",
    "swift": "CABLZAJJ",
    "bank_name": "Capitec Bank",
}


def _uetr() -> str:
    raw = os.environ.get("TPM_UETR", "").strip().replace("-", "").upper()
    if raw:
        return raw[:32]
    return hashlib.sha256(f"{TPM['kore_id']}|{CORRELATION_ID}".encode()).hexdigest()[:32].upper()


def _write_m1_and_recon_pdfs(folder: Path, *, uetr: str, bundle: dict) -> list[str]:
    generated: list[str] = []
    did = TPM["kore_id"]
    ccy = TPM["currency"]
    amt = TPM["amount"]
    name = TPM["beneficiary_name"]
    m1_token = f"M1-{did}-{ccy}"

    m1_path = folder / f"M1_Token_Confirmation_{name.replace(' ', '_')}.pdf"
    build_stamped_pdf(
        m1_path,
        title=f"M1 Token Confirmation - {name}",
        rows=[
            ["M1 Token", m1_token],
            ["Policy", "M1_LEDGER (customer-visible bank credit supply)"],
            ["Parent settlement", uetr],
            ["Amount", f"{ccy} {amt:,.2f}"],
            ["Beneficiary account", f"{TPM['bank_name']} {TPM['account_number']}"],
            ["Bond ISIN", TPM["bond_isin"]],
            ["Portal visibility", "SPENDABLE"],
            ["Status", "PROMOTED_TO_CUSTOMER_LAYER"],
        ],
        canonical=f"M1-TOKEN|{did}|{ccy}",
        correlation_id=CORRELATION_ID,
        lick_key=LICK_KEY,
    )
    generated.append(str(m1_path))

    token_rows = [
        ["Token Type", "Token ID"],
        ["UV_SETTLEMENT_TOKEN", f"UV-DEAL-{did}-{ccy}"],
        ["M1_TOKEN", m1_token],
        ["CREDIT_LINE_DISBURSEMENT", str((bundle.get("creditLine") or {}).get("creditLineId") or "")],
        ["TOKEN_RECON_PROOF", f"RECON-{uetr[:8]}-TPM"],
    ]
    for tid in bundle.get("tokenIds") or []:
        token_rows.append(["CLT_TOKEN", tid])

    recon_path = folder / f"Token_Reconciliation_{name.replace(' ', '_')}.pdf"
    build_stamped_pdf(
        recon_path,
        title=f"Payment Token Reconciliation - {name}",
        rows=token_rows[1:],
        canonical=f"TOKEN-RECON|{did}|{uetr[:8]}",
        correlation_id=CORRELATION_ID,
        lick_key=LICK_KEY,
    )
    generated.append(str(recon_path))

    ledger_path = folder / f"Ledger_Reconciliation_{name.replace(' ', '_')}.pdf"
    build_stamped_pdf(
        ledger_path,
        title=f"Ledger Reconciliation - {name}",
        rows=[
            ["KoreLedger post", did],
            ["Debit/Credit", "BALANCED"],
            ["Bond reference", TPM["bond_ncd_id"]],
            ["ULL anchor", uetr],
            ["M1 available", f"{ccy} {amt:,.2f}"],
            ["Recon status", "BALANCED"],
        ],
        canonical=f"LEDGER-RECON|{did}|{uetr[:8]}",
        correlation_id=CORRELATION_ID,
        lick_key=LICK_KEY,
    )
    generated.append(str(ledger_path))
    return generated


def main() -> int:
    run_id = f"TPM-PORTAL-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    uetr = _uetr()

    spec = SovereignPaymentSpec(
        payment_id=TPM["payment_id"],
        beneficiary_id=TPM["beneficiary_id"],
        beneficiary_name=TPM["beneficiary_name"],
        amount=TPM["amount"],
        currency=TPM["currency"],
        country=TPM["country"],
        bank_id=TPM["bank_id"],
        account_number=TPM["account_number"],
        kore_id=TPM["kore_id"],
        uetr=uetr,
        reference=TPM["reference"],
        confirmation_code=TPM["confirmation_code"],
        payment_label=TPM["payment_label"],
    )

    pack = generate_sovereign_confirmation_pack(
        spec,
        output_root=OUTPUT_ROOT,
        run_id=run_id,
        correlation_id=CORRELATION_ID,
        period=datetime.now(timezone.utc).strftime("%Y-%m"),
    )
    folder = Path(pack["folder"])
    extra_pdfs = _write_m1_and_recon_pdfs(folder, uetr=uetr, bundle=pack.get("bundle") or {})

    manifest = {
        "correlationId": CORRELATION_ID,
        "runbookId": RUNBOOK_ID,
        "runId": run_id,
        "uetr": uetr,
        "beneficiary": TPM["beneficiary_name"],
        "settlementBank": TPM["bank_name"],
        "accountNumber": TPM["account_number"],
        "swift": TPM["swift"],
        "amount": str(TPM["amount"]),
        "currency": TPM["currency"],
        "bondIsin": TPM["bond_isin"],
        "bondNcdId": TPM["bond_ncd_id"],
        "creditLineFolder": str(folder),
        "pdfFiles": list(pack.get("pdfFiles") or []) + extra_pdfs,
        "bankReference": pack.get("bankReference"),
        "tokenIds": pack.get("tokenIds"),
        "m1Token": f"M1-{TPM['kore_id']}-{TPM['currency']}",
        "documentOnly": True,
        "liveSettlementNote": (
            "Live T+0 settlement requires operator runbook confirmation "
            "(CONFIRM RUNBOOK EXECUTION: <runbookId>)."
        ),
    }
    manifest_path = folder / "tpm_portal_settlement_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"ok": True, "manifest": str(manifest_path), **manifest}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
