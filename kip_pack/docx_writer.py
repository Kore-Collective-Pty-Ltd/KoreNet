from typing import Dict, Any
from docx import Document
from docx.shared import Pt
from .letterhead import LetterheadConfig

def write_docx(path: str, letterhead: LetterheadConfig, manifest: Dict[str, Any]) -> None:
    d = Document()
    d.add_heading(letterhead.company_name, 0)
    d.add_paragraph(f"Registration No: {letterhead.registration_number}")
    d.add_heading(letterhead.header_title, 1)
    d.add_paragraph(f"Report ID: {manifest['metadata']['report_id']}")
    d.add_paragraph(f"Timestamp: {manifest['metadata']['timestamp']}")
    d.add_paragraph(f"Compliance: {manifest['metadata']['compliance_status']}")
    d.add_heading("Transaction Core", 2)
    for k, v in manifest["transaction_core"].items():
        d.add_paragraph(f"{k}: {v}")
    d.add_heading("Messaging Evidence", 2)
    d.add_paragraph("MT103:")
    d.add_paragraph(manifest["messaging"]["mt103"])
    d.add_paragraph("PACS.008:")
    d.add_paragraph(manifest["messaging"]["pacs008"])
    d.add_heading("Vault Evidence", 2)
    for k, v in manifest["vault_evidence"].items():
        d.add_paragraph(f"{k}: {v}")
    d.add_heading("Compliance & Approvals", 2)
    for k, v in manifest["compliance"].items():
        d.add_paragraph(f"{k}: {v}")
    d.add_heading("Ledger & Notifications", 2)
    for k, v in manifest["ledgers"].items():
        d.add_paragraph(f"{k}: {v}")
    d.add_heading("Traces", 2)
    d.add_paragraph(str(manifest["traces"]))
    d.add_heading("Confirmations", 2)
    for k, v in manifest["confirmations"].items():
        d.add_paragraph(f"{k}: {v}")
    d.add_heading("Assurance & Anchors", 2)
    for k, v in manifest["assurance"].items():
        d.add_paragraph(f"{k}: {v}")
    d.add_paragraph(letterhead.footer_text)
    d.save(path)
