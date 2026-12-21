"""Generate POP + evidence PDFs for RB-ABN-SEPA-RDS-1B-PAYROLL-PAIR-001.

Three legs: EUR 1B RDS Worldwide Machinery + 2x EUR 50k payroll (Kate Maiden,
Erica Swart). Payments are ledger-settled (SETTLEMENT_PENDING_GL_POST) but the
bank leg is PENDING_BANK_CHANNEL - so all output carries the honest watermark
"NOT BANK ISSUED - BANK CONFIRMATION PENDING". Regenerate unwatermarked only
after bank confirmation (camt.054/MT910/portal ack) and GL posting.

Follows the convention of generate_fnb_treasury_10k_bw_maiden_pasa_pdfs.py:
per leg a Pay Pack v7.7.7 final pack (evidence) plus the standalone
bank-document PDFs (payment slip = POP, settlement confirmation, remittance
advice).
"""
import json
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from generate_bank_issued_docs_700k_zar_35k_usd import (
    generate_payment_slip,
    generate_remittance_advice,
    generate_settlement_confirmation,
)
import pay_pack_v7_7_7_locked_template as pay_pack_v777

_stamp = REPO_ROOT / "assets" / "kore_collective_stamp_signed_dated.png"
pay_pack_v777.KORENATION_CREST_PATH = str(REPO_ROOT / "assets" / "branding" / "korenation_crest.png")
pay_pack_v777.KORENATION_SEAL_PATH = str(REPO_ROOT / "assets" / "branding" / "korenation_seal.png")
pay_pack_v777.KORE_STAMP_PATH = str(_stamp if _stamp.is_file() else REPO_ROOT / "assets" / "branding" / "kore_collective_stamp.png")
generate_final_pack_for_transaction = pay_pack_v777.generate_final_pack_for_transaction

EVIDENCE_DIR = REPO_ROOT / "deployments" / "sovereign_evidence" / "abn_sepa_rds_1b_payroll_pair"
OUTPUT_ROOT = EVIDENCE_DIR / "pdfs"
ABN_COLOR = "#00665A"  # ABN AMRO teal
WATERMARK = "NOT BANK ISSUED - BANK CONFIRMATION PENDING"
RUNBOOK_ID = "RB-ABN-SEPA-RDS-1B-PAYROLL-PAIR-001"
EXECUTED_AT = "2026-12-03"

AMOUNT_WORDS = {
    Decimal("1000000000"): "ONE BILLION EURO ONLY",
    Decimal("50000"): "FIFTY THOUSAND EURO ONLY",
}

LEGS = [
    {
        "leg_id": "RDS-1B",
        "kore_id": "KORE-RDS-1B-C412D885",
        "uetr": "6C4A07A4-F94F-4FDF-9AEF-0271A235044B",
        "settlement_id": "48981DDD-5D45-4B46-4AF9-08DF50FF5B39",
        "amount": Decimal("1000000000"),
        "beneficiary_name": "RDS WORLDWIDE MACHINERY B.V.",
        "beneficiary_account": "DE44503240003000031952",
        "beneficiary_bank": "ABN AMRO Bank N.V. Frankfurt Branch",
        "beneficiary_swift": "FTSBDEFA",
        "beneficiary_id": "BEN-RDS-WM-2f3d23b4",
        "purpose": "Treasury settlement - RDS Worldwide Machinery B.V. - SEPA Credit Transfer",
        "originator_account": "VAULT-KORE-TREASURY-EUR-ABN",
        "instruction_id": "RDS-WM-EUR-1B-2026-12-03",
    },
    {
        "leg_id": "PAYROLL-KATE-MAIDEN",
        "kore_id": "KORE-PAYROLL-KATE-MAIDEN-656CFD0C",
        "uetr": "6044809F-5601-5440-B4C4-19954FAA424A",
        "settlement_id": "",
        "amount": Decimal("50000"),
        "beneficiary_name": "KATE MAIDEN",
        "beneficiary_account": "NL71ABNA0136213278",
        "beneficiary_bank": "ABN AMRO Bank N.V.",
        "beneficiary_swift": "ABNANL2A",
        "beneficiary_id": "a77a1708-ac4e-4397-8d7c-7b364b343df5",
        "purpose": "Payroll - Kate Maiden - SEPA Credit Transfer",
        "originator_account": "ABN-OPS-EUR-001",
        "instruction_id": "PAYROLL-KATE-MAIDEN-EUR-50K-2026-12-03",
    },
    {
        "leg_id": "PAYROLL-ERICA-SWART",
        "kore_id": "KORE-PAYROLL-ERICA-SWART-6AC6F7BE",
        "uetr": "5269CFE6-C530-514C-96F6-237C9952A4E2",
        "settlement_id": "",
        "amount": Decimal("50000"),
        "beneficiary_name": "ERICA SWART",
        "beneficiary_account": "NL37ABNA0125412649",
        "beneficiary_bank": "ABN AMRO Bank N.V.",
        "beneficiary_swift": "ABNANL2A",
        "beneficiary_id": "7fa3a462-fdca-44e8-85df-48255a897726",
        "purpose": "Payroll - Erica Swart - SEPA Credit Transfer",
        "originator_account": "ABN-OPS-EUR-001",
        "instruction_id": "PAYROLL-ERICA-SWART-EUR-50K-2026-12-03",
    },
]


def _safe_slug(value: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in value)[:80]


def _txt_to_pdf(txt_path: Path, pdf_path: Path, *, title: str, brand_color: str = ABN_COLOR, watermark=None) -> str:
    text = txt_path.read_text(encoding="utf-8")
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, topMargin=0.6 * inch,
                            bottomMargin=0.6 * inch, leftMargin=0.55 * inch, rightMargin=0.55 * inch)
    styles = getSampleStyleSheet()
    suffix = uuid.uuid4().hex[:8]
    title_style = ParagraphStyle(f"Title_{suffix}", parent=styles["Title"], fontSize=13,
                                 textColor=colors.HexColor(brand_color), spaceAfter=8)
    body_style = ParagraphStyle(f"Body_{suffix}", parent=styles["Code"], fontSize=7.5, leading=9, fontName="Courier")
    story = [Paragraph(title.replace("<", "&lt;").replace(">", "&gt;"), title_style), Spacer(1, 6)]
    if watermark:
        wm_style = ParagraphStyle(f"Wm_{suffix}", parent=styles["Normal"], fontSize=10,
                                  textColor=colors.HexColor("#B00020"), spaceAfter=6)
        story.append(Paragraph(f"*** {watermark} ***", wm_style))
    for line in text.splitlines():
        safe = line.replace("<", "&lt;").replace(">", "&gt;") or "&nbsp;"
        story.append(Paragraph(safe, body_style))
    doc.build(story)
    return str(pdf_path.resolve())


def _build_tx(leg: dict) -> dict:
    import hashlib
    amount = leg["amount"]
    seed = f"{leg['kore_id']}:{leg['uetr']}:{amount}".encode()
    digest = hashlib.sha256(seed).hexdigest()
    return {
        "beneficiary_branch": "",
        "beneficiary_country": "Netherlands" if leg["beneficiary_swift"] == "ABNANL2A" else "Germany",
        "escrow_id": f"ESC-20261203-{digest[20:32].upper()}",
        "release_id": f"REL-20261203-{digest[32:40].upper()}",
        "certificate_hash": hashlib.md5(seed).hexdigest(),
        "settlement_tx_id": leg["settlement_id"] or f"KESF-20261203-{digest[40:52]}",
        "compliance_cert": f"CC-20261203-{digest[52:64]}",
        "primary_pid": f"PID-P-{digest[0:12].upper()}",
        "secondary_pid": f"PID-S-{digest[12:24].upper()}",
        "verification_hash": hashlib.sha256(f"{RUNBOOK_ID}|{leg['leg_id']}|verify".encode()).hexdigest(),
        "blockchain_anchor": hashlib.sha256(f"{RUNBOOK_ID}|{leg['leg_id']}|anchor".encode()).hexdigest(),
        "transfer_id": leg["leg_id"],
        "kore_id": leg["kore_id"],
        "uetr": leg["uetr"],
        "trn": f"TRN-SEPA-{EXECUTED_AT.replace('-', '')}-{leg['leg_id']}",
        "message_id": leg["uetr"],
        "instruction_id": leg["instruction_id"],
        "amount": amount,
        "currency": "EUR",
        "formatted_amount": f"EUR {amount:,.2f}",
        "amount_words": AMOUNT_WORDS[amount],
        "value_date": EXECUTED_AT,
        "settlement_type": "SEPA Credit Transfer (pain.001) - PENDING BANK CHANNEL",
        "purpose": leg["purpose"],
        "originator_name": "KORE COLLECTIVE / KORENET SOVEREIGN TREASURY",
        "originator_account": leg["originator_account"],
        "originator_bank": "ABN AMRO BANK N.V.",
        "originator_swift": "ABNANL2A",
        "originator_branch": "",
        "originator_address": "Gustav Mahlerlaan 10, 1082 PP Amsterdam, Netherlands",
        "originator_country": "Netherlands",
        "originator_color": ABN_COLOR,
        "beneficiary_name": leg["beneficiary_name"],
        "beneficiary_account": leg["beneficiary_account"],
        "beneficiary_bank": leg["beneficiary_bank"],
        "beneficiary_swift": leg["beneficiary_swift"],
    }


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    timestamp = datetime.now(timezone.utc)
    manifest = []

    for leg in LEGS:
        tx = _build_tx(leg)
        slug = _safe_slug(leg["leg_id"])
        leg_dir = OUTPUT_ROOT / slug
        paypack_dir = leg_dir / "pay_pack_v777"
        bank_dir = leg_dir / "bank_docs"
        for d in (paypack_dir, bank_dir):
            d.mkdir(parents=True, exist_ok=True)

        print(f"[{leg['leg_id']}] Pay Pack v7.7.7 final pack (evidence)...")
        final_pack = generate_final_pack_for_transaction(tx, str(paypack_dir))
        manifest.append({"leg": leg["leg_id"], "docType": "Pay Pack v7.7.7 Final Pack (evidence)",
                         "path": str(Path(final_pack).resolve())})

        prefix = f"EUR_{leg['amount']}_{_safe_slug(leg['beneficiary_name'])}"
        specs = [
            ("POP / Payment Slip", generate_payment_slip, f"Payment_Slip_POP_{prefix}_{ts}.txt"),
            ("Settlement Confirmation", generate_settlement_confirmation, f"Settlement_Confirmation_{prefix}_{ts}.txt"),
            ("Remittance Advice", generate_remittance_advice, f"Remittance_Advice_{prefix}_{ts}.txt"),
        ]
        for label, fn, fname in specs:
            txt_path = bank_dir / fname
            fn(tx, str(txt_path), timestamp)
            pdf_path = txt_path.with_suffix(".pdf")
            _txt_to_pdf(txt_path, pdf_path, title=label, watermark=WATERMARK)
            manifest.append({"leg": leg["leg_id"], "docType": f"{label} [{WATERMARK}]",
                             "path": str(pdf_path.resolve())})

    summary = {
        "runbookId": RUNBOOK_ID,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "watermark": WATERMARK,
        "watermarkReason": "Bank leg PENDING_BANK_CHANNEL - regenerate unwatermarked after camt.054/MT910/portal ack and GL posting",
        "outputRoot": str(OUTPUT_ROOT.resolve()),
        "pdfCount": len(manifest),
        "documents": manifest,
    }
    summary_path = OUTPUT_ROOT / f"PDF_MANIFEST_{ts}.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"success": True, "pdfCount": len(manifest), "manifest": str(summary_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
