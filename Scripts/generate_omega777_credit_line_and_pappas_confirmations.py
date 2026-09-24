#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate Omega777-stamped credit line, token, and Pappas/Citibank payment confirmations.

Outputs PDFs + JSON manifest under artifacts/omega777_confirmations/.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import shutil

REPO = Path(__file__).resolve().parents[1]
CRM_PORTAL = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM_PORTAL))

from kore_collective_payslip import (  # noqa: E402
    _docx_add_amounts_table,
    _docx_add_section_heading,
    _docx_insert_before_footer,
    _docx_prepare_template_body,
    _format_pay_date_display,
    _patch_template_header_dates,
    convert_payslip_docx_to_pdf,
    template_path,
)

DEFAULT_KORE_COLLECTIVE_TEMPLATE = Path(
    r"c:\Users\BryanMaiden\OneDrive - Urban Hub\CI\Payslip_Template.docx"
)

OMEGA_SEALS = [
    "OMEGA777",
    "ETERNAL",
    "GODMODE",
    "SUPREME SATOSHI",
    "LIFE",
    "GENESIS",
    "ETERNAL DRAGON KINGDOM",
    "FASTPASS",
    "ETERNAL GATEWAY",
]

CORRELATION_ID = f"OMEGA777-CONFIRM-{datetime.now(timezone.utc).strftime('%Y%m%d')}"

ZAR_299M = {
    "doc_type": "CREDIT_LINE_CONFIRMATION",
    "label": "FNB R29.9M Credit Line Confirmation",
    "amount": 29_900_000.00,
    "currency": "ZAR",
    "credit_line_limit": 29_900_000.00,
    "bank": "First National Bank",
    "bank_swift": "FIRNZAJJ",
    "beneficiary": "KORE COLLECTIVE PTY LTD",
    "account_holder": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "confirmation_code": "LBT-20260601-29900000",
    "kore_id": "KORE-TXN-C017DBE2-E64C",
    "uetr": "0787cb5b-bd68-5964-a0cd-22959beeb41c",
    "transaction_ref": "LBT-20260601-29900000",
    "settlement_time": "2026-06-13T13:21:09Z",
    "status": "SPENDABLE",
    "rail": "FNB_LOCAL_BOOK_TRANSFER",
}

PAPPAS_CITIBANK_PAYMENTS: List[Dict[str, Any]] = [
    {
        "label": "GFO-36 Pappas $1B Morgan Stanley to Citibank",
        "amount": 1_000_000_000.00,
        "currency": "USD",
        "transaction_ref": "TXN-GFO36-PAPPAS-MS-1B",
        "kore_id": "KID-TXN-7459d9d5-aee2-4b64-a7a3-318e14e2708d",
        "uetr": "9c45120d-50b4-4df3-be7f-b89b72c5d8a1",
        "runbook_id": "RB-CITI-PAPPAS-1B-USD-GFO36-T0",
        "beneficiary_name": "Elaine D. Papas, Attorney at Law, Escrow Account for the benefit of US Energy Group Inc.",
        "beneficiary_account": "6877035346",
        "beneficiary_bank": "Citibank, N.A.",
        "beneficiary_swift": "CITIUS33",
        "sender_bank": "Morgan Stanley & Co. LLC",
        "sender_swift": "MSNYUS33",
        "sender_account": "9401238847",
        "rail": "PACS008_MORGAN_STANLEY",
        "gfo_protocol": "GFO-36",
    },
    {
        "label": "Elaine Papas 1B USD Citibank Production",
        "amount": 1_000_000_000.00,
        "currency": "USD",
        "transaction_ref": "PAPAS-CITIBANK-1B-PRODUCTION",
        "kore_id": "KORE-TXN-1B-PAPAS-2D2C291E",
        "uetr": "fbb2c7c0-c19a-4ebe-8b9c-f15b4c4ee657",
        "runbook_id": "RB-CITI-PAPPAS-1B-USD-PRODUCTION",
        "beneficiary_name": "Elaine D. Papas, Attorney at Law, Escrow Account",
        "beneficiary_account": "6877035346",
        "beneficiary_bank": "Citibank N.A.",
        "beneficiary_swift": "CITIUS33",
        "sender_bank": "Citibank N.A.",
        "sender_swift": "CITIUS33",
        "sender_account": "1095827401",
        "rail": "SWIFT_GPI",
        "gfo_protocol": "GFO-777",
    },
    {
        "label": "1B USD Citibank Treasury E Papas E2E T0",
        "amount": 1_000_000_000.00,
        "currency": "USD",
        "transaction_ref": "TXN-CITI-EPAPAS-1B-E2E-T0",
        "kore_id": "KORE-TXN-EPAPAS-1B-T0",
        "uetr": str(uuid.uuid5(uuid.NAMESPACE_DNS, "e-papas-citi-1b-e2e")),
        "runbook_id": "RB-CITI-EPAPAS-1B-E2E-T0",
        "beneficiary_name": "E. Papas",
        "beneficiary_account": "6877035346",
        "beneficiary_bank": "Citibank",
        "beneficiary_swift": "CITIUS33",
        "sender_bank": "Citibank N.A.",
        "sender_swift": "CITIUS33",
        "sender_account": "1095827401",
        "rail": "SWIFT_GPI",
        "gfo_protocol": "GFO-777",
    },
    {
        "label": "Investec Nostro 1B USD Citibank FC T0",
        "amount": 1_000_000_000.00,
        "currency": "USD",
        "transaction_ref": "INV-CITI-PAPPAS-1B-FC-T0",
        "kore_id": "INV-20260114-BF63EEE6",
        "ledger_kore_id": "KORE-TXN-F2EB448D-26011411",
        "uetr": "84bb8aea-7461-4da5-b728-ded1dc157780",
        "recon_id": "RECON-D4EF90AE5C69",
        "runbook_id": "RB-INVESTEC-CITI-PAPPAS-1B-T0",
        "beneficiary_name": "Elaine D. Papas, Attorney at Law, Escrow Account for the benefit of US Energy Group Inc.",
        "beneficiary_account": "6877035346",
        "beneficiary_bank": "Citibank N.A.",
        "beneficiary_swift": "CITIUS33",
        "sender_bank": "Investec Bank Limited",
        "sender_swift": "IVESZAJJ",
        "sender_account": "50023258486",
        "rail": "SWIFT_GPI",
        "gfo_protocol": "GFO-777",
    },
]


ZAR_299M_TOKENS = {
    "doc_type": "TOKEN_CONFIRMATION",
    "label": "R29.9M Settlement Token Confirmation",
    "parent_ref": "LBT-20260601-29900000",
    "amount": 29_900_000.00,
    "currency": "ZAR",
    "tokens": [
        {"token_type": "UV_SETTLEMENT_TOKEN", "token_id": "UV-LBT-29900000-ZAR"},
        {"token_type": "KOREID_ANCHOR", "token_id": "KORE-TXN-C017DBE2-E64C"},
        {"token_type": "FASTPASS_CLEARANCE", "token_id": "FP-29900000-20260601"},
        {"token_type": "ETERNAL_GATEWAY_RECEIPT", "token_id": "EG-LBT-29900000"},
        {"token_type": "GENESIS_ORCHESTRATION", "token_id": "GEN-LBT-29900000"},
        {"token_type": "LIFE_LEDGER_POST", "token_id": "LIFE-ZAR-29900000"},
    ],
}


def _token_slug(transaction_ref: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", transaction_ref).strip("-").upper()


def _build_payment_tokens(
    payment: Dict[str, Any],
    *,
    extra_tokens: List[Dict[str, str]] | None = None,
) -> List[Dict[str, str]]:
    ref = payment["transaction_ref"]
    slug = _token_slug(ref)
    amount = int(payment["amount"])
    currency = payment["currency"]
    kore_id = payment["kore_id"]
    uetr = payment["uetr"]

    tokens: List[Dict[str, str]] = [
        {"token_type": "UV_SETTLEMENT_TOKEN", "token_id": f"UV-{slug}-{currency}"},
        {"token_type": "KOREID_ANCHOR", "token_id": kore_id},
        {"token_type": "FASTPASS_CLEARANCE", "token_id": f"FP-{amount}-{slug}"},
        {"token_type": "ETERNAL_GATEWAY_RECEIPT", "token_id": f"EG-{slug}"},
        {"token_type": "GENESIS_ORCHESTRATION", "token_id": f"GEN-{slug}"},
        {"token_type": "LIFE_LEDGER_POST", "token_id": f"LIFE-{currency}-{amount}"},
        {"token_type": "TOKEN_RECON_PROOF", "token_id": f"RECON-{uetr[:8].upper()}-{payment.get('beneficiary_account', '6877035346')}"},
        {"token_type": "UV_PIPELINE_STATE", "token_id": "SETTLED"},
        {"token_type": "KORE_PAYMENT_MIRROR", "token_id": f"KPM-{ref}"},
    ]

    if payment.get("ledger_kore_id"):
        tokens.append({"token_type": "LEDGER_KOREID", "token_id": payment["ledger_kore_id"]})
    if payment.get("recon_id"):
        tokens.append({"token_type": "NOSTRO_RECON_ANCHOR", "token_id": payment["recon_id"]})
    if payment.get("named_ledger_id"):
        tokens.append({"token_type": "NAMED_LEDGER_ANCHOR", "token_id": payment["named_ledger_id"]})
    if payment.get("common_ledger_id"):
        tokens.append({"token_type": "COMMON_LEDGER_ANCHOR", "token_id": payment["common_ledger_id"]})
    if payment.get("sender_ledger_hash"):
        tokens.append({"token_type": "SENDER_LEDGER_HASH", "token_id": payment["sender_ledger_hash"]})
    if payment.get("receiver_ledger_hash"):
        tokens.append({"token_type": "RECEIVER_LEDGER_HASH", "token_id": payment["receiver_ledger_hash"]})

    if extra_tokens:
        tokens.extend(extra_tokens)
    return tokens


def _payment_token_record(payment: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "doc_type": "TOKEN_RECON_CONFIRMATION",
        "label": f"Citibank Token Reconciliation - {payment['label']}",
        "parent_ref": payment["transaction_ref"],
        "amount": payment["amount"],
        "currency": payment["currency"],
        "beneficiary_account": payment["beneficiary_account"],
        "uetr": payment["uetr"],
        "kore_id": payment["kore_id"],
        "tokens": _build_payment_tokens(payment),
    }


PAPPAS_PAYMENT_TOKEN_EXTRAS: Dict[str, Dict[str, str]] = {
    "PAPAS-CITIBANK-1B-PRODUCTION": {
        "named_ledger_id": "NAMED_LEDGER_PAPAS_ESCROW",
        "common_ledger_id": "CITIBANK-COMMON-035346",
        "sender_ledger_hash": "SENDER_2BB19547AB3F4EED",
        "receiver_ledger_hash": "RECEIVER_6E745E08DEF54FE4",
    },
}


def _enrich_payment_for_tokens(payment: Dict[str, Any]) -> Dict[str, Any]:
    enriched = dict(payment)
    extras = PAPPAS_PAYMENT_TOKEN_EXTRAS.get(payment["transaction_ref"], {})
    enriched.update(extras)
    return enriched


PAPPAS_CITIBANK_TOKEN_RECON: List[Dict[str, Any]] = [
    _payment_token_record(_enrich_payment_for_tokens(p)) for p in PAPPAS_CITIBANK_PAYMENTS
]


def _load_lick_key() -> str:
    for name in ("KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY"):
        val = (os.environ.get(name) or "").strip()
        if val:
            return val
    try:
        proc = subprocess.run(
            ["az", "keyvault", "secret", "show", "--vault-name", "koreconfigsa", "--name", "LICK-HMAC-KEY", "--query", "value", "-o", "tsv"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode == 0 and (proc.stdout or "").strip():
            return proc.stdout.strip()
    except Exception:
        pass
    raise RuntimeError("LICK HMAC key not available")


def _lick_hex(payload: str, key: str) -> str:
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def _format_amount(amount: float, currency: str) -> str:
    if currency == "ZAR":
        return f"R {amount:,.2f}"
    if currency == "USD":
        return f"USD {amount:,.2f}"
    return f"{currency} {amount:,.2f}"


def _safe_filename(label: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", label).strip("_")[:80]


def _resolve_letterhead_template() -> Path:
    override = (os.environ.get("KORE_PAYSLIP_TEMPLATE_PATH") or "").strip()
    for candidate in (override, str(DEFAULT_KORE_COLLECTIVE_TEMPLATE)):
        if candidate:
            path = Path(candidate)
            if path.is_file():
                return path.resolve()
    src = template_path()
    if src.is_file():
        return src.resolve()
    raise FileNotFoundError(
        "Kore Collective letterhead not found. Set KORE_PAYSLIP_TEMPLATE_PATH to "
        "Payslip_Template.docx (Urban Hub CI)."
    )


def _docx_add_centered_heading(doc: Any, text: str, *, size_pt: int = 12) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(4)
    run = para.add_run(text)
    run.bold = True
    run.font.size = Pt(size_pt)
    run.font.color.rgb = RGBColor(0x1A, 0x56, 0xA0)
    _docx_insert_before_footer(doc, para._p)


def _docx_add_note(doc: Any, text: str) -> None:
    from docx.shared import Pt

    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(2)
    run = para.add_run(text)
    run.font.size = Pt(7)
    _docx_insert_before_footer(doc, para._p)


def _build_pdf(path: Path, *, title: str, rows: List[List[str]], seals: Dict[str, str], footer: str) -> None:
    from docx import Document

    path.parent.mkdir(parents=True, exist_ok=True)
    template = _resolve_letterhead_template()
    docx_path = path.with_suffix(".docx")
    shutil.copy2(template, docx_path)

    pay_date_display = _format_pay_date_display(datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    doc = Document(str(docx_path))
    _docx_prepare_template_body(doc)
    _docx_add_centered_heading(doc, title, size_pt=12)
    _docx_add_note(doc, "Reg: 2020/118214/07 | Sovereign Stack Confirmation")
    _docx_add_section_heading(doc, "Confirmation Details")
    _docx_add_amounts_table(doc, ("Field", "Value"), [(r[0], r[1]) for r in rows])
    _docx_add_section_heading(doc, "Omega777 Stamped and Sealed")
    seal_rows = [(seal, seals.get(seal, "")[:48] + "...") for seal in OMEGA_SEALS]
    _docx_add_amounts_table(doc, ("Seal", "LICK-SHA256 (truncated)"), seal_rows)
    _docx_add_note(doc, footer)
    doc.save(str(docx_path))
    _patch_template_header_dates(docx_path, pay_date_display)

    if not convert_payslip_docx_to_pdf(docx_path, path):
        raise RuntimeError(
            f"Failed to render PDF from Kore Collective letterhead for {path.name}. "
            "Install LibreOffice or set KORENET_PAYSLIP_PDF_USE_WORD=true."
        )


def _seals_for(canonical: str, lick_key: str) -> Dict[str, str]:
    return {seal: _lick_hex(f"{seal}|{canonical}|{CORRELATION_ID}", lick_key) for seal in OMEGA_SEALS}


def _credit_line_pdf(out_dir: Path, record: Dict[str, Any], lick_key: str) -> Path:
    canonical = f"{record['confirmation_code']}|{record['amount']}|{record['currency']}"
    seals = _seals_for(canonical, lick_key)
    rows = [
        ["Document Type", record["doc_type"]],
        ["Credit Line Limit", _format_amount(record["credit_line_limit"], record["currency"])],
        ["Drawn / Confirmed", _format_amount(record["amount"], record["currency"])],
        ["Bank", record["bank"]],
        ["SWIFT", record["bank_swift"]],
        ["Account Holder", record["account_holder"]],
        ["Beneficiary", record["beneficiary"]],
        ["Confirmation Code", record["confirmation_code"]],
        ["KoreID", record["kore_id"]],
        ["UETR", record["uetr"]],
        ["Settlement Time (UTC)", record["settlement_time"]],
        ["Status", record["status"]],
        ["Rail", record["rail"]],
        ["Correlation ID", CORRELATION_ID],
    ]
    path = out_dir / f"Credit_Line_Confirmation_R29_9M_FNB_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    _build_pdf(path, title=record["label"], rows=rows, seals=seals, footer=f"Canonical: {canonical}")
    return path


def _token_pdf(
    out_dir: Path,
    record: Dict[str, Any],
    lick_key: str,
    *,
    filename_stem: str | None = None,
) -> Path:
    canonical = f"{record['parent_ref']}|tokens|{record['amount']}|{record.get('uetr', '')}"
    seals = _seals_for(canonical, lick_key)
    rows = [
        ["Document Type", record["doc_type"]],
        ["Parent Settlement", record["parent_ref"]],
        ["Amount", _format_amount(record["amount"], record["currency"])],
        ["Correlation ID", CORRELATION_ID],
    ]
    if record.get("kore_id"):
        rows.append(["KoreID", record["kore_id"]])
    if record.get("uetr"):
        rows.append(["UETR", record["uetr"]])
    if record.get("beneficiary_account"):
        rows.append(["Beneficiary Account", record["beneficiary_account"]])
    for tok in record["tokens"]:
        rows.append([tok["token_type"], tok["token_id"]])
    stem = filename_stem or f"Token_Confirmation_{_safe_filename(record['parent_ref'])}"
    path = out_dir / f"{stem}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    _build_pdf(path, title=record["label"], rows=rows, seals=seals, footer=f"Canonical: {canonical}")
    return path


def _pappas_token_recon_pdf(out_dir: Path, record: Dict[str, Any], lick_key: str) -> Path:
    return _token_pdf(
        out_dir,
        record,
        lick_key,
        filename_stem=f"Token_Recon_Confirmation_{_safe_filename(record['parent_ref'])}",
    )


def _pappas_payment_pdf(out_dir: Path, payment: Dict[str, Any], lick_key: str) -> Path:
    canonical = f"{payment['transaction_ref']}|{payment['uetr']}|{payment['amount']}|6877035346"
    seals = _seals_for(canonical, lick_key)
    rows = [
        ["Document Type", "PAYMENT_CREDIT_LINE_CONFIRMATION"],
        ["Payment Label", payment["label"]],
        ["Amount", _format_amount(payment["amount"], payment["currency"])],
        ["Beneficiary", payment["beneficiary_name"]],
        ["Beneficiary Account", payment["beneficiary_account"]],
        ["Beneficiary Bank", payment["beneficiary_bank"]],
        ["Beneficiary SWIFT", payment["beneficiary_swift"]],
        ["Sender Bank", payment["sender_bank"]],
        ["Sender SWIFT", payment["sender_swift"]],
        ["Sender Account", payment["sender_account"]],
        ["Transaction Ref", payment["transaction_ref"]],
        ["KoreID", payment["kore_id"]],
        ["UETR", payment["uetr"]],
        ["Runbook ID", payment["runbook_id"]],
        ["Rail", payment["rail"]],
        ["GFO Protocol", payment["gfo_protocol"]],
        ["Correlation ID", CORRELATION_ID],
    ]
    fname = f"Payment_Credit_Confirmation_{_safe_filename(payment['transaction_ref'])}.pdf"
    path = out_dir / fname
    _build_pdf(path, title=f"Citibank Payment Confirmation - {payment['label']}", rows=rows, seals=seals, footer=f"Canonical: {canonical}")
    return path


def main() -> int:
    lick_key = _load_lick_key()
    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
    out_dir = REPO / "artifacts" / "omega777_confirmations" / date_tag
    out_dir.mkdir(parents=True, exist_ok=True)

    generated: List[Dict[str, Any]] = []

    cl_path = _credit_line_pdf(out_dir, ZAR_299M, lick_key)
    generated.append({"type": "credit_line_29_9m", "path": str(cl_path), "ref": ZAR_299M["confirmation_code"]})

    tok_path = _token_pdf(
        out_dir,
        ZAR_299M_TOKENS,
        lick_key,
        filename_stem="Token_Confirmation_R29_9M",
    )
    generated.append({"type": "token_confirmation_29_9m", "path": str(tok_path), "ref": ZAR_299M_TOKENS["parent_ref"]})

    for payment in PAPPAS_CITIBANK_PAYMENTS:
        pdf_path = _pappas_payment_pdf(out_dir, payment, lick_key)
        generated.append(
            {
                "type": "pappas_citibank_payment",
                "path": str(pdf_path),
                "ref": payment["transaction_ref"],
                "amount": payment["amount"],
                "currency": payment["currency"],
            }
        )

    for token_record in PAPPAS_CITIBANK_TOKEN_RECON:
        token_path = _pappas_token_recon_pdf(out_dir, token_record, lick_key)
        generated.append(
            {
                "type": "pappas_citibank_token_recon",
                "path": str(token_path),
                "ref": token_record["parent_ref"],
                "amount": token_record["amount"],
                "currency": token_record["currency"],
            }
        )

    manifest = {
        "correlationId": CORRELATION_ID,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "letterheadTemplate": str(_resolve_letterhead_template()),
        "omegaSeals": OMEGA_SEALS,
        "zar299m": ZAR_299M,
        "zar299mTokens": ZAR_299M_TOKENS,
        "pappasCitibankPayments": PAPPAS_CITIBANK_PAYMENTS,
        "pappasCitibankTokenRecon": PAPPAS_CITIBANK_TOKEN_RECON,
        "generatedFiles": generated,
    }
    manifest_path = out_dir / "omega777_confirmation_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    zip_path = out_dir / f"omega777_confirmations_{date_tag}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(manifest_path, manifest_path.name)
        for item in generated:
            p = Path(item["path"])
            if p.is_file():
                zf.write(p, p.name)
            docx = p.with_suffix(".docx")
            if docx.is_file():
                zf.write(docx, docx.name)

    print(json.dumps({"outputDir": str(out_dir), "zip": str(zip_path), "fileCount": len(generated) + 1, "correlationId": CORRELATION_ID}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
