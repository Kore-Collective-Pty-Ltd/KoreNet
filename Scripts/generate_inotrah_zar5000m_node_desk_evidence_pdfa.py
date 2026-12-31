#!/usr/bin/env python3
"""Generate PDF/A evidence bank docs and pay pack for the ZAR 5B Inotrah node-desk crossing."""

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from fpdf import FPDF

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

STAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUT = REPO / "docs" / f"evidence_inotrah_zar5000m_node_desk_{STAMP}"
SRC = OUT / "_source_pdf"
SRC.mkdir(parents=True, exist_ok=True)

CROSSING = {
    "crossing_id": "XNG-MX7L5A0B-6AE9EF96",
    "reference": "NCD-SBZ-BOOK-INOTRAH-ZAR5000M-20261203-001",
    "uetr": "bbdd760c-afbc-46bf-bfce-dc692d3abd06",
    "from_bank": "standardbank",
    "to_bank": "standardbank",
    "sender_vault": "SBZAZAJJ-TENANT / STANDARDBANK-SETTLEMENT",
    "amount": "ZAR 5,000,000,000.00",
    "currency": "ZAR",
    "amount_numeric": 5000000000.00,
    "rail": "internal (local book)",
    "settlement_mode": "unified",
    "beneficiary": "INOTRAH (PTY) LTD / INNOVATORS AND TRAILBLAZERS HOLDINGS",
    "beneficiary_bank": "Standard Bank of South Africa",
    "beneficiary_bic": "SBZAZAJJXXX",
    "beneficiary_account": "020739273",
    "beneficiary_branch": "011842",
    "remittance": "Local book transfer ZA Treasury Standard Bank to Inotrah 020739273 SBZAZAJJXXX",
    "status": "SETTLED",
    "created_at": "2026-12-03T13:23:28.619Z",
    "matched_at": "2026-12-03T13:25:49.811Z",
    "settled_at": "2026-12-03T13:26:00.788Z",
    "match_reference": "BOOK-LEG-INOTRAH-020739273-ZAR5000M",
    "settlement_ref": "SETTLE-SBZ-INOTRAH-ZAR5000M-001",
    "value_date": "2026-12-03",
}

LEDGER_ENTRIES = [
    {
        "side": "DEBIT",
        "at": "2026-12-03T13:26:00.801Z",
        "bankNodeId": "standardbank",
        "amount": "ZAR 5,000,000,000.00",
        "rail": "internal",
        "settlementMode": "unified",
        "settlementRef": CROSSING["settlement_ref"],
    },
    {
        "side": "CREDIT",
        "at": "2026-12-03T13:26:00.805Z",
        "bankNodeId": "standardbank",
        "amount": "ZAR 5,000,000,000.00",
        "rail": "internal",
        "settlementMode": "unified",
        "settlementRef": CROSSING["settlement_ref"],
    },
]

DISCLAIMER = (
    "KoreNet-issued settlement evidence. Generated from USETTL node-desk unified-ledger "
    "crossing records (provenance: LOCAL_IMPLEMENTATION). Not a bank-issued document. "
    "This pack evidences finality on the USETTL member ledger only; it is not a Standard Bank "
    "core-banking statement, bank-generated advice, or independent confirmation of funds."
)


class Doc(FPDF):
    def header(self):
        self.set_font("helvetica", "B", 12)
        self.cell(0, 8, "KORENET / USETTL NODE DESK - SETTLEMENT EVIDENCE", ln=True, align="C")
        self.set_draw_color(180, 140, 40)
        self.set_line_width(0.6)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def footer(self):
        self.set_y(-22)
        self.set_font("helvetica", "I", 7)
        self.multi_cell(0, 4, DISCLAIMER, align="C")


def new_doc(title):
    doc = Doc()
    doc.add_page()
    doc.set_font("helvetica", "B", 15)
    doc.multi_cell(0, 8, title, align="C")
    doc.ln(4)
    return doc


def kv(doc, key, value):
    doc.set_font("helvetica", "B", 9)
    doc.cell(58, 6, str(key))
    doc.set_font("helvetica", "", 9)
    doc.multi_cell(0, 6, str(value), new_x="LMARGIN", new_y="NEXT")


def save(doc, name):
    path = SRC / name
    doc.output(str(path))
    return path


def generate_node_desk_documents():
    made = []

    doc = new_doc("EVIDENCE INDEX AND PROVENANCE NOTICE")
    kv(doc, "Pack subject", f"{CROSSING['amount']} to {CROSSING['beneficiary']}")
    kv(doc, "Crossing ID", CROSSING["crossing_id"])
    kv(doc, "Reference", CROSSING["reference"])
    kv(doc, "UETR", CROSSING["uetr"])
    kv(doc, "Status", "SETTLED / FINAL - desk does not reopen")
    kv(doc, "Generated UTC", datetime.now(timezone.utc).isoformat())
    kv(doc, "Provenance", "LOCAL_IMPLEMENTATION")
    kv(doc, "Evidence boundary", "USETTL member-ledger settlement evidence only; no Standard Bank core-banking credit confirmation is asserted.")
    kv(doc, "PDF/A target", "PDF/A-2b archival rendition generated through LibreOffice draw_pdf_Export SelectPdfVersion=2")
    kv(doc, "Contents", "Payment order, POP, settlement confirmation, posting instruction, debit advice, cash posting advice, execution summary, deposit slip, final pay pack")
    made.append(save(doc, "00_Evidence_Index_and_Provenance.pdf"))

    doc = new_doc("PAYMENT ORDER (INTERNAL BOOK / NODE DESK)")
    kv(doc, "Instruction ref", CROSSING["reference"])
    kv(doc, "Crossing ID", CROSSING["crossing_id"])
    kv(doc, "UETR", CROSSING["uetr"])
    kv(doc, "Debtor route", "standardbank / SBZAZAJJ-TENANT (ZA Treasury)")
    kv(doc, "Creditor", CROSSING["beneficiary"])
    kv(doc, "Creditor bank", CROSSING["beneficiary_bank"])
    kv(doc, "Creditor account", CROSSING["beneficiary_account"])
    kv(doc, "Branch", CROSSING["beneficiary_branch"])
    kv(doc, "BIC", CROSSING["beneficiary_bic"])
    kv(doc, "Amount", CROSSING["amount"])
    kv(doc, "Rail", CROSSING["rail"])
    kv(doc, "Settlement", "USETTL unified member ledger")
    kv(doc, "Value date", CROSSING["value_date"])
    kv(doc, "Remittance", CROSSING["remittance"])
    made.append(save(doc, "01_Payment_Order.pdf"))

    doc = new_doc("PROOF OF PAYMENT")
    kv(doc, "Beneficiary", CROSSING["beneficiary"])
    kv(doc, "Bank", CROSSING["beneficiary_bank"])
    kv(doc, "Account", CROSSING["beneficiary_account"])
    kv(doc, "BIC", CROSSING["beneficiary_bic"])
    kv(doc, "Total paid", CROSSING["amount"])
    kv(doc, "Status", "SETTLED - unified member-ledger final")
    kv(doc, "Date", CROSSING["value_date"])
    kv(doc, "Crossing", CROSSING["crossing_id"])
    kv(doc, "Reference", CROSSING["reference"])
    kv(doc, "Settled at", CROSSING["settled_at"])
    kv(doc, "Settlement ref", CROSSING["settlement_ref"])
    for leg in LEDGER_ENTRIES:
        doc.ln(2)
        kv(doc, "Ledger leg", f"{leg['side']} {leg['amount']}")
        kv(doc, "  posted at", leg["at"])
        kv(doc, "  member", leg["bankNodeId"])
        kv(doc, "  settlement ref", leg["settlementRef"])
    made.append(save(doc, "02_Proof_of_Payment.pdf"))

    doc = new_doc("SETTLEMENT CONFIRMATION")
    kv(doc, "Beneficiary", CROSSING["beneficiary"])
    kv(doc, "Account", f"{CROSSING['beneficiary_account']} ({CROSSING['beneficiary_bic']})")
    kv(doc, "Total", CROSSING["amount"])
    kv(doc, "Finality", "SETTLED / FINAL - desk does not reopen")
    kv(doc, "Value date", CROSSING["value_date"])
    kv(doc, "Crossing", CROSSING["crossing_id"])
    kv(doc, "Reference", CROSSING["reference"])
    kv(doc, "Match reference", CROSSING["match_reference"])
    kv(doc, "Settlement ref", CROSSING["settlement_ref"])
    kv(doc, "Created at", CROSSING["created_at"])
    kv(doc, "Matched at", CROSSING["matched_at"])
    kv(doc, "Settled at", CROSSING["settled_at"])
    kv(doc, "Status", CROSSING["status"])
    made.append(save(doc, "03_Settlement_Confirmation.pdf"))

    doc = new_doc("CORE-BANKING POSTING INSTRUCTION EVIDENCE")
    kv(doc, "Contract", "core-banking-posting")
    kv(doc, "Posting endpoint", "https://api.korenet.cloud")
    kv(doc, "Debit account", "STANDARDBANK-SETTLEMENT / SBZAZAJJ-TENANT")
    kv(doc, "Credit account", f"{CROSSING['beneficiary_account']} @ {CROSSING['beneficiary_bic']}")
    kv(doc, "Amount", CROSSING["amount"])
    kv(doc, "Crossing", CROSSING["crossing_id"])
    kv(doc, "Ledger posting", "DEBIT standardbank / CREDIT standardbank - posted to unified member ledger")
    kv(doc, "Boundary", "Member-ledger posting evidence only; no bank-core confirmation is claimed.")
    made.append(save(doc, "04_Bank_Posting_Instruction_Evidence.pdf"))

    doc = new_doc("NOSTRO / TREASURY DEBIT ADVICE")
    kv(doc, "Treasury account", CROSSING["sender_vault"])
    kv(doc, "Debit", CROSSING["amount"])
    kv(doc, "Crossing", CROSSING["crossing_id"])
    kv(doc, "Reference", CROSSING["reference"])
    kv(doc, "Value date", CROSSING["value_date"])
    kv(doc, "Narrative", CROSSING["remittance"])
    kv(doc, "Ledger evidence", f"DEBIT leg at {LEDGER_ENTRIES[0]['at']}")
    made.append(save(doc, "05_Nostro_Treasury_Debit_Advice.pdf"))

    doc = new_doc("CASH POSTING ADVICE")
    kv(doc, "Beneficiary", CROSSING["beneficiary"])
    kv(doc, "Account", CROSSING["beneficiary_account"])
    kv(doc, "Bank", f"{CROSSING['beneficiary_bank']} ({CROSSING['beneficiary_bic']})")
    kv(doc, "Cash amount", CROSSING["amount"])
    kv(doc, "Settlement ref", CROSSING["settlement_ref"])
    kv(doc, "Status", "SETTLED on USETTL unified member ledger")
    kv(doc, "Value date", CROSSING["value_date"])
    kv(doc, "Ledger evidence", f"CREDIT leg at {LEDGER_ENTRIES[1]['at']}")
    kv(doc, "Boundary", "KoreNet member-ledger cash posting evidence; not a bank-issued advice.")
    made.append(save(doc, "06_Cash_Posting_Advice.pdf"))

    doc = new_doc("EXECUTION SUMMARY")
    kv(doc, "Payment", f"{CROSSING['beneficiary']} - {CROSSING['amount']}")
    kv(doc, "Destination", f"{CROSSING['beneficiary_account']} @ {CROSSING['beneficiary_bank']}")
    kv(doc, "Crossing", CROSSING["crossing_id"])
    kv(doc, "Outcome", "CROSSING SETTLED / FINAL")
    kv(doc, "Rail", CROSSING["rail"])
    kv(doc, "Settlement mode", CROSSING["settlement_mode"])
    kv(doc, "Created", CROSSING["created_at"])
    kv(doc, "Matched", CROSSING["matched_at"])
    kv(doc, "Settled", CROSSING["settled_at"])
    kv(doc, "UETR", CROSSING["uetr"])
    made.append(save(doc, "07_Execution_Summary.pdf"))

    doc = new_doc("DEPOSIT SLIP / BENEFICIARY ACCOUNT POSTING")
    kv(doc, "Beneficiary", CROSSING["beneficiary"])
    kv(doc, "Bank", CROSSING["beneficiary_bank"])
    kv(doc, "BIC", CROSSING["beneficiary_bic"])
    kv(doc, "Branch", CROSSING["beneficiary_branch"])
    kv(doc, "Account", CROSSING["beneficiary_account"])
    kv(doc, "Amount", CROSSING["amount"])
    kv(doc, "Reference", CROSSING["reference"])
    kv(doc, "Settlement ref", CROSSING["settlement_ref"])
    kv(doc, "Value date", CROSSING["value_date"])
    kv(doc, "Remittance", CROSSING["remittance"])
    kv(doc, "Boundary", "KoreNet-issued deposit evidence for member-ledger posting; not a bank deposit slip issued by Standard Bank.")
    made.append(save(doc, "08_Deposit_Slip.pdf"))

    return made


def generate_locked_paypack():
    paypack_path = SRC / "09_Final_Pay_Pack_V777_ZAR5B_Inotrah_NodeDesk.pdf"
    paypack_error = ""
    try:
        from korenet_infrastructure.services.bank_documentation_generator import BankDocumentContext
        from korenet_infrastructure.services.pay_pack_bridge import generate_pay_pack_pdf

        ctx = BankDocumentContext(
            transaction_id=CROSSING["crossing_id"],
            amount=CROSSING["amount_numeric"],
            currency="ZAR",
            bank_brand="SBZAZAJJ",
            uetr=CROSSING["uetr"],
            kore_id=CROSSING["crossing_id"],
            transaction_reference=CROSSING["reference"],
            beneficiary_name=CROSSING["beneficiary"],
            beneficiary_account=CROSSING["beneficiary_account"],
            beneficiary_swift=CROSSING["beneficiary_bic"],
            beneficiary_country="ZA",
            source_name="KORE COLLECTIVE PTY LTD - ZA TREASURY",
            source_account="STANDARDBANK-SETTLEMENT",
            source_swift="SBZAZAJJXXX",
            purpose="USETTL node-desk internal book transfer",
            settlement_type="T+0 CASH INTERNAL BOOK TRANSFER - FULLY COMPENSATED",
            value_date=CROSSING["value_date"],
            execution_date=CROSSING["value_date"],
            settlement_confirmed=True,
            settlement_reference=CROSSING["settlement_ref"],
            blockchain_anchor="",
            bank_ack="",
            uetr_search_ok=False,
            transfer_track_ok=False,
        )
        result = generate_pay_pack_pdf(ctx, paypack_path)
        if result and paypack_path.exists() and paypack_path.stat().st_size > 1000:
            return paypack_path, True, ""
        paypack_error = "pay pack bridge returned no PDF bytes"
    except Exception as exc:  # artifact generation must not fabricate success
        paypack_error = f"{type(exc).__name__}: {exc}"

    doc = new_doc("FINAL PAY PACK - NODE DESK INTERNAL BOOK SETTLEMENT")
    kv(doc, "Template status", f"Locked v7.7.7 template unavailable: {paypack_error}")
    for key in ("crossing_id", "reference", "uetr", "amount", "beneficiary", "beneficiary_bank", "beneficiary_account", "status", "settled_at", "settlement_ref"):
        kv(doc, key.replace("_", " ").title(), CROSSING[key])
    kv(doc, "Boundary", "Compact fallback pay pack; evidences USETTL member-ledger settlement only.")
    fallback = SRC / "09_Final_Pay_Pack_Compact_ZAR5B_Inotrah_NodeDesk.pdf"
    doc.output(str(fallback))
    return fallback, False, paypack_error


def convert_to_pdfa():
    soffice = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")
    if not soffice.exists():
        raise RuntimeError("LibreOffice soffice.exe not found; cannot produce PDF/A renditions")

    conversion_errors = []
    for src_pdf in sorted(SRC.glob("*.pdf")):
        target = OUT / src_pdf.name
        if target.exists():
            target.unlink()
        cmd = [
            str(soffice),
            "--headless",
            "--convert-to",
            'pdf:draw_pdf_Export:{"SelectPdfVersion":{"type":"long","value":"2"}}',
            "--outdir",
            str(OUT),
            str(src_pdf),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if proc.returncode != 0 or not target.exists():
                conversion_errors.append(
                    {
                        "file": src_pdf.name,
                        "returncode": proc.returncode,
                        "stdout": proc.stdout[-1000:],
                        "stderr": proc.stderr[-1000:],
                    }
                )
        except Exception as exc:
            conversion_errors.append({"file": src_pdf.name, "error": f"{type(exc).__name__}: {exc}"})
    return conversion_errors


def validate_outputs(conversion_errors, paypack_ok, paypack_error):
    try:
        from PyPDF2 import PdfReader
    except Exception:
        PdfReader = None

    artifacts = []
    for pdf in sorted(OUT.glob("*.pdf")):
        data = pdf.read_bytes()
        pages = None
        if PdfReader:
            try:
                pages = len(PdfReader(str(pdf)).pages)
            except Exception:
                pages = None
        artifacts.append(
            {
                "file": pdf.name,
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "pages": pages,
                "pdfa_metadata_present": b"pdfaid:part" in data,
            }
        )

    manifest = {
        "pack": "INOTRAH_ZAR5000M_NODE_DESK_EVIDENCE_PDFA",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "outputDir": str(OUT),
        "crossing": CROSSING,
        "ledgerEntries": LEDGER_ENTRIES,
        "provenance": {
            "source": "LOCAL_IMPLEMENTATION",
            "fabricated": False,
            "boundary": "USETTL member-ledger settlement evidence only; no Standard Bank core-banking confirmation asserted",
        },
        "pdfa": {
            "target": "PDF/A-2b",
            "converter": "LibreOffice draw_pdf_Export SelectPdfVersion=2",
            "conversionErrors": conversion_errors,
            "artifacts": artifacts,
        },
        "paypack": {
            "lockedTemplateGenerated": paypack_ok,
            "error": paypack_error or None,
        },
    }
    (OUT / "evidence_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return artifacts, manifest


def main():
    generate_node_desk_documents()
    paypack_path, paypack_ok, paypack_error = generate_locked_paypack()
    conversion_errors = convert_to_pdfa()
    artifacts, _manifest = validate_outputs(conversion_errors, paypack_ok, paypack_error)
    print(
        json.dumps(
            {
                "out": str(OUT),
                "source_count": len(list(SRC.glob("*.pdf"))),
                "pdf_count": len(artifacts),
                "pdfa_marked": sum(1 for artifact in artifacts if artifact["pdfa_metadata_present"]),
                "conversion_errors": conversion_errors,
                "paypack_ok": paypack_ok,
                "paypack_error": paypack_error or None,
                "paypack_file": paypack_path.name,
                "files": [artifact["file"] for artifact in artifacts],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
