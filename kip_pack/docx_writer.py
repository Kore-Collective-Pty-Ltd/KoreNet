from typing import Dict, Any
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from .letterhead import LetterheadConfig


def write_docx(
    path: str,
    letterhead: LetterheadConfig,
    manifest: Dict[str, Any],
    slip: bool = False,
) -> None:
    d = Document()
    title = d.add_heading(letterhead.company_name, 0)
    if title.runs:
        title.runs[0].font.size = Pt(letterhead.heading_font_size or 14)
        if letterhead.font_family:
            title.runs[0].font.name = letterhead.font_family
    p = d.add_paragraph(f"Registration No: {letterhead.registration_number}")
    if p.runs and letterhead.font_family:
        p.runs[0].font.name = letterhead.font_family
        p.runs[0].font.size = Pt(letterhead.body_font_size or 9)
    d.add_heading(letterhead.header_title, 1)

    def add_kv(title_text: str, data: Dict[str, Any]):
        d.add_heading(title_text, 2)
        for k, v in data.items():
            par = d.add_paragraph(f"{k}: {v}")
            if par.runs and letterhead.font_family:
                par.runs[0].font.name = letterhead.font_family
                par.runs[0].font.size = Pt(letterhead.body_font_size or 9)

    meta = manifest["metadata"]
    d.add_paragraph(f"Report ID: {meta['report_id']}")
    d.add_paragraph(f"Timestamp: {meta['timestamp']}")
    d.add_paragraph(f"Compliance: {meta['compliance_status']}")

    if slip:
        d.add_heading("Payment Slip", 1)
        core = manifest["transaction_core"]
        slip_block = {
            "PID": core.get("pid", ""),
            "UETR": core.get("uetr", "")
            or manifest["transaction_core"].get("uetr", ""),
            "TRN": manifest["transaction_core"].get("trn", ""),
            "Amount": core.get("amount", ""),
            "Beneficiary": core.get("beneficiary", ""),
            "Beneficiary Account": core.get("beneficiary_account", ""),
            "Risk Classification": core.get("risk_classification", ""),
            "Value Date": meta["timestamp"][:10],
        }
        add_kv("Slip Summary", slip_block)
        add_kv(
            "Messaging Evidence (Summary)",
            {
                "MT103": (manifest["messaging"].get("mt103") or "")[:300],
                "PACS.008": (manifest["messaging"].get("pacs008") or "")[:300],
            },
        )
        add_kv("Signatories", {"Signers": ", ".join(manifest.get("signatures", []))})
        d.add_page_break()

    add_kv("Transaction Core", manifest["transaction_core"])
    add_kv(
        "Messaging Evidence",
        {
            "MT103": manifest["messaging"]["mt103"],
            "PACS.008": manifest["messaging"]["pacs008"],
        },
    )
    add_kv("Vault Evidence", manifest["vault_evidence"])
    add_kv("Compliance & Approvals", manifest["compliance"])
    add_kv("Ledger & Notifications", manifest["ledgers"])
    add_kv("Traces", {"Summary": str(manifest["traces"].get("sections", []))})
    add_kv("Confirmations", manifest["confirmations"])
    add_kv("Assurance & Anchors", manifest["assurance"])
    d.add_paragraph(letterhead.footer_text)
    d.save(path)
