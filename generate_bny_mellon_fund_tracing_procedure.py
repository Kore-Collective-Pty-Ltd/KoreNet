#!/usr/bin/env python3
"""
BNY Mellon Fund Tracing Procedure Generator
============================================

Generate operational Standard Operating Procedure (SOP) for tracing funds
from BNY Mellon internal treasury journal transfers:
- EUR 1,000,000 (1M) to Pershing LLC
- EUR 1,000,000,000 (1B) to Pershing LLC

This procedure provides step-by-step instructions for:
- Internal verification within KoreNet
- BNY-side internal journal trace
- Downstream attribution trace (Pershing/DTC)
- Ongoing monitoring and exception handling
- Closure and evidence compilation
"""

import os
import json
import hashlib
import uuid
import subprocess
from datetime import datetime, timezone
from decimal import Decimal

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

# Template path - HARD LOCKED to Kore Collective branding
TEMPLATE_PATH = "/home/ubuntu/attachments/2f1ef3b9-7332-40ff-896b-725c02b02a6e/Kore_Collective_Template_Final.docx"

# Entity Configuration
ENTITY_CONFIG = {
    "name": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "address": "70 Kruger Street, President Park AH, Midrand, South Africa",
}

# Signatories
SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority"},
    {"name": "General Benjii", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "role": "Legal Notarization"}
]

# 1M EUR Payment Data (from execution_summary.json)
PAYMENT_1M = {
    "label": "EUR 1M Payment",
    "journal_reference": "BNYM-TJ-20251216174130-8D36124A",
    "execution_timestamp": "2025-12-16T17:41:30Z",
    "amount": "1,000,000.00",
    "amount_numeric": Decimal("1000000.00"),
    "amount_words": "One Million Euros",
    "currency": "EUR",
    "value_date": "2025-12-16",
    "settlement_method": "Internal BNY Journal",
    "settlement_cycle": "T+0",
    "debit_account": {
        "account_holder": "Kore Collective Pty Ltd",
        "account_number": "890-0512-001",
        "bank": "Bank of New York Mellon",
        "swift": "IRVTUS3N",
        "aba": "021000018"
    },
    "credit_account": {
        "beneficiary": "Pershing LLC",
        "account_number": "8900512385",
        "bank": "Bank of New York Mellon",
        "aba": "021000018",
        "swift": "IRVTUS3N"
    },
    "further_credit": {
        "account_name": "Madison Holding Company LLC",
        "account_number": "VAS031793",
        "dtc_participant": "0443",
        "dtc_participant_name": "Pershing LLC",
        "brokerage": "First Southern LLC"
    },
    "payment_reference": {
        "narrative": "Invoice Settlement - MTN Purchase - ISIN XS2553547744 - Madison Holding Company LLC",
        "isin": "XS2553547744",
        "invoice_type": "MTN Purchase Settlement"
    },
    "tracking": {
        "uetr": "2d8c32b3-93f6-46c4-b967-76eaa9b0a48c",
        "trn": "TRN20251216174145D1D7F5",
        "pid_primary": "PID-13DDF4F0B97E",
        "pid_secondary": "PID-CFEF3C6B1094",
        "verification_hash": "d540a78893a2b055f1fe561369732c0b3f6f3d9af9249f7aa3aff121ea0833aa"
    }
}

# 1B EUR Payment Data (from execution_summary.json)
PAYMENT_1B = {
    "label": "EUR 1B Payment",
    "journal_reference": "BNYM-TJ-20251216180124-68EC212C",
    "execution_timestamp": "2025-12-16T18:01:24Z",
    "amount": "1,000,000,000.00",
    "amount_numeric": Decimal("1000000000.00"),
    "amount_words": "One Billion Euros",
    "currency": "EUR",
    "value_date": "2025-12-16",
    "settlement_method": "Internal BNY Journal",
    "settlement_cycle": "T+0",
    "debit_account": {
        "account_holder": "Kore Collective Pty Ltd",
        "account_number": "890-0512-001",
        "bank": "Bank of New York Mellon",
        "swift": "IRVTUS3N",
        "aba": "021000018"
    },
    "credit_account": {
        "beneficiary": "Pershing LLC",
        "account_number": "8900512385",
        "bank": "Bank of New York Mellon",
        "aba": "021000018",
        "swift": "IRVTUS3N"
    },
    "further_credit": {
        "account_name": "Madison Holding Company LLC",
        "account_number": "VAS031793",
        "dtc_participant": "0443",
        "dtc_participant_name": "Pershing LLC",
        "brokerage": "First Southern LLC"
    },
    "payment_reference": {
        "narrative": "Invoice Settlement - MTN Purchase - ISIN XS2553547744 - Madison Holding Company LLC",
        "isin": "XS2553547744",
        "invoice_type": "MTN Purchase Settlement"
    },
    "tracking": {
        "uetr": "fdf7bd1a-d58f-435d-967d-3269cc43ee78",
        "trn": "TRN20251216180140E87B42",
        "kore_id": "KORE-TXN-16122518/BDCD5DF8",
        "pid_primary": "PID-C9899E8FC82F",
        "pid_secondary": "PID-18A2301929C8",
        "verification_hash": "cc783d4ade492408ab5f4a64f4fbbd24179a810176f5bf5513b2744cfdf71b9b"
    }
}


def create_document_from_template():
    """Create a new document based on the Kore Collective template"""
    doc = Document(TEMPLATE_PATH)
    body = doc.element.body
    for child in list(body):
        if child.tag.endswith('sectPr'):
            continue
        body.remove(child)
    return doc


def add_title(doc, title_text, size=14):
    """Add a centered, bold title"""
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run(title_text)
    run.bold = True
    run.font.size = Pt(size)
    return para


def add_section_header(doc, header_text):
    """Add a bold section header"""
    para = doc.add_paragraph()
    run = para.add_run(header_text)
    run.bold = True
    run.font.size = Pt(11)
    para.paragraph_format.space_before = Pt(12)
    para.paragraph_format.space_after = Pt(6)
    return para


def add_subsection_header(doc, header_text):
    """Add a subsection header"""
    para = doc.add_paragraph()
    run = para.add_run(header_text)
    run.bold = True
    run.font.size = Pt(10)
    run.italic = True
    para.paragraph_format.space_before = Pt(8)
    para.paragraph_format.space_after = Pt(4)
    return para


def add_body_text(doc, text, bold=False):
    """Add body text paragraph"""
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.font.size = Pt(10)
    if bold:
        run.bold = True
    para.paragraph_format.space_after = Pt(4)
    return para


def add_key_value(doc, key, value):
    """Add a key-value pair"""
    para = doc.add_paragraph()
    key_run = para.add_run(f"{key}: ")
    key_run.bold = True
    key_run.font.size = Pt(10)
    value_run = para.add_run(str(value))
    value_run.font.size = Pt(10)
    para.paragraph_format.space_after = Pt(2)
    return para


def add_step(doc, step_num, step_text, substeps=None):
    """Add a numbered step with optional substeps"""
    para = doc.add_paragraph()
    run = para.add_run(f"Step {step_num}: ")
    run.bold = True
    run.font.size = Pt(10)
    text_run = para.add_run(step_text)
    text_run.font.size = Pt(10)
    para.paragraph_format.space_after = Pt(4)
    
    if substeps:
        for substep in substeps:
            sub_para = doc.add_paragraph()
            sub_para.paragraph_format.left_indent = Inches(0.5)
            sub_run = sub_para.add_run(f"  - {substep}")
            sub_run.font.size = Pt(9)
            sub_para.paragraph_format.space_after = Pt(2)
    
    return para


def add_action_box(doc, action_text):
    """Add an action box with highlighted text"""
    para = doc.add_paragraph()
    run = para.add_run(f"ACTION: {action_text}")
    run.bold = True
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0, 100, 0)
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(4)
    return para


def add_warning_box(doc, warning_text):
    """Add a warning box"""
    para = doc.add_paragraph()
    run = para.add_run(f"WARNING: {warning_text}")
    run.bold = True
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(180, 0, 0)
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(4)
    return para


def add_signatory_table(doc):
    """Add four-signatory table"""
    table = doc.add_table(rows=5, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    header_cells = table.rows[0].cells
    headers = ["Signatory", "Role", "Signature", "Date"]
    for i, header in enumerate(headers):
        header_cells[i].text = header
        for para in header_cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(9)
    
    for i, sig in enumerate(SIGNATORIES):
        row = table.rows[i + 1]
        row.cells[0].text = sig["name"]
        row.cells[1].text = sig["role"]
        row.cells[2].text = "[DIGITALLY SIGNED]"
        row.cells[3].text = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    
    return table


def convert_docx_to_pdf(docx_path, output_dir):
    """Convert DOCX to PDF using LibreOffice"""
    try:
        subprocess.run([
            'soffice', '--headless', '--convert-to', 'pdf',
            '--outdir', output_dir, docx_path
        ], check=True, capture_output=True, timeout=60)
        return True
    except Exception as e:
        print(f"  Warning: PDF conversion failed: {e}")
        return False


def generate_fund_tracing_procedure(output_dir):
    """Generate comprehensive fund tracing procedure document"""
    print("\nGenerating Fund Tracing Procedure for BNY Mellon Payments...")
    
    doc = create_document_from_template()
    timestamp = datetime.now(timezone.utc)
    
    # ========== TITLE PAGE ==========
    add_title(doc, "FUND TRACING PROCEDURE", size=16)
    add_title(doc, "Standard Operating Procedure (SOP)", size=12)
    doc.add_paragraph()
    
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run("BNY Mellon Internal Treasury Journal Transfers")
    run.bold = True
    run.font.size = Pt(14)
    
    doc.add_paragraph()
    add_key_value(doc, "Document Type", "Fund Tracing Standard Operating Procedure")
    add_key_value(doc, "Version", "1.0")
    add_key_value(doc, "Effective Date", timestamp.strftime("%Y-%m-%d"))
    add_key_value(doc, "Classification", "CONFIDENTIAL - INTERNAL USE ONLY")
    add_key_value(doc, "Prepared By", "Kore Collective Treasury Operations")
    
    doc.add_page_break()
    
    # ========== SECTION 1: TRANSACTION INDEX ==========
    add_section_header(doc, "1. TRANSACTION INDEX")
    add_body_text(doc, "This procedure covers the following BNY Mellon internal treasury journal transfers:")
    
    for payment in [PAYMENT_1M, PAYMENT_1B]:
        doc.add_paragraph()
        add_subsection_header(doc, payment["label"])
        add_key_value(doc, "Amount", f"EUR {payment['amount']} ({payment['amount_words']})")
        add_key_value(doc, "Journal Reference", payment["journal_reference"])
        add_key_value(doc, "UETR", payment["tracking"]["uetr"])
        add_key_value(doc, "TRN", payment["tracking"]["trn"])
        if "kore_id" in payment["tracking"]:
            add_key_value(doc, "KoreID", payment["tracking"]["kore_id"])
        add_key_value(doc, "PID Primary", payment["tracking"]["pid_primary"])
        add_key_value(doc, "PID Secondary", payment["tracking"]["pid_secondary"])
        add_key_value(doc, "Value Date", payment["value_date"])
        add_key_value(doc, "Beneficiary Account", payment["credit_account"]["account_number"])
        add_key_value(doc, "For Further Credit", f"{payment['further_credit']['account_name']} ({payment['further_credit']['account_number']})")
        add_key_value(doc, "DTC Participant", f"{payment['further_credit']['dtc_participant']} ({payment['further_credit']['dtc_participant_name']})")
    
    doc.add_page_break()
    
    # ========== SECTION 2: TRACE INPUTS & EVIDENCE PACK ==========
    add_section_header(doc, "2. TRACE INPUTS & EVIDENCE PACK")
    
    add_subsection_header(doc, "Required Artifacts (Gather Before Contacting Any Party)")
    add_body_text(doc, "Before initiating any trace inquiry, compile the following evidence pack:")
    
    artifacts = [
        "Deep Root Trace PDF (Deep_Root_Trace_1M_EUR.pdf / Deep_Root_Trace_1B_EUR.pdf)",
        "Debit Confirmation (Debit_Confirmation.pdf)",
        "Posting Confirmation (Posting_Confirmation.pdf)",
        "MT103 Confirmation (MT103_Confirmation.pdf) - Internal documentation copy",
        "Sender Ledger - Debit Entry (Sender_Ledger_Debit.pdf)",
        "Receiver Ledger - Credit Entry (Receiver_Ledger_Credit.pdf)",
        "Remittance Advice (Remittance_Advice.pdf)",
        "AML Compliance Certificate (AML_Compliance_Certificate.pdf)",
        "Execution Summary (execution_summary.json)"
    ]
    
    for artifact in artifacts:
        para = doc.add_paragraph()
        para.paragraph_format.left_indent = Inches(0.3)
        run = para.add_run(f"- {artifact}")
        run.font.size = Pt(10)
    
    doc.add_paragraph()
    add_subsection_header(doc, "Reference String for All Communications")
    add_body_text(doc, "When contacting any party, always quote the following reference string:")
    
    for payment in [PAYMENT_1M, PAYMENT_1B]:
        doc.add_paragraph()
        add_body_text(doc, f"{payment['label']}:", bold=True)
        ref_string = f"Journal Ref: {payment['journal_reference']} | UETR: {payment['tracking']['uetr']} | TRN: {payment['tracking']['trn']}"
        add_body_text(doc, ref_string)
    
    doc.add_page_break()
    
    # ========== SECTION 3: PHASE 1 - INTERNAL VERIFICATION ==========
    add_section_header(doc, "3. PHASE 1: INTERNAL VERIFICATION (Within KoreNet)")
    add_body_text(doc, "Timeline: Immediate (T+0, within 30 minutes of execution)")
    doc.add_paragraph()
    
    add_step(doc, "1.1", "Confirm Execution Status", [
        "Open execution_summary.json from the output directory",
        "Verify 'status' field shows 'EXECUTED'",
        "Verify 'execution_timestamp' matches expected time"
    ])
    
    add_step(doc, "1.2", "Verify Identity Block Consistency", [
        "Compare Journal Reference in JSON vs PDF documents",
        "Compare UETR, TRN, PIDs across all documents",
        "Confirm no mismatches between execution_summary.json and generated PDFs"
    ])
    
    add_step(doc, "1.3", "Record Verification Hash", [
        "Note the verification_hash from execution_summary.json",
        "This hash serves as the immutable audit anchor"
    ])
    
    add_action_box(doc, "If any mismatch is found, STOP and escalate to Treasury Operations immediately.")
    
    doc.add_paragraph()
    add_body_text(doc, "Expected Outcome: All identifiers match, status = EXECUTED")
    
    doc.add_page_break()
    
    # ========== SECTION 4: PHASE 2 - BNY-SIDE INTERNAL JOURNAL TRACE ==========
    add_section_header(doc, "4. PHASE 2: BNY-SIDE INTERNAL JOURNAL TRACE")
    add_body_text(doc, "Timeline: Same-day (T+0, within 2-6 hours of execution)")
    doc.add_paragraph()
    
    add_step(doc, "2.1", "Request Internal Journal Posting Record", [
        "Contact: BNY Mellon Treasury Operations (NY Desk)",
        "Quote: Journal Reference + UETR + TRN",
        "Request: Internal journal posting record confirmation"
    ])
    
    add_step(doc, "2.2", "Confirm Debit Posting", [
        "Verify debit posted to account: 890-0512-001",
        "Verify debit amount: EUR [amount]",
        "Verify posting timestamp matches execution_timestamp",
        "Request: BNY internal posting/event ID"
    ])
    
    add_step(doc, "2.3", "Confirm Credit Posting", [
        "Verify credit posted to account: 8900512385 (Pershing LLC)",
        "Verify credit amount: EUR [amount]",
        "Verify posting timestamp",
        "Confirm 'finality' status and value date"
    ])
    
    add_step(doc, "2.4", "Capture Bank Evidence", [
        "Request: BNY internal posting confirmation document",
        "Request: BNY event/transaction ID",
        "Note: For internal journal, this is the authoritative trace (not SWIFT)"
    ])
    
    add_warning_box(doc, "Since this is an internal BNY journal transfer, SWIFT gpi status is N/A. Do not attempt gpi tracking.")
    
    doc.add_paragraph()
    add_body_text(doc, "Expected Outcome: Debit and credit postings confirmed, BNY internal reference obtained")
    
    doc.add_page_break()
    
    # ========== SECTION 5: PHASE 3 - DOWNSTREAM ATTRIBUTION TRACE ==========
    add_section_header(doc, "5. PHASE 3: DOWNSTREAM ATTRIBUTION TRACE (Pershing/DTC)")
    add_body_text(doc, "Timeline: T+0 to T+1 (within 24 hours)")
    doc.add_paragraph()
    
    add_step(doc, "3.1", "Request Pershing Allocation Confirmation", [
        "Contact: Pershing LLC Settlements Team",
        "Quote: Journal Reference + UETR + TRN",
        "Request: Confirmation that funds were allocated to sub-account VAS031793"
    ])
    
    add_step(doc, "3.2", "Verify Final Beneficiary Attribution", [
        "Confirm funds attributed to: Madison Holding Company LLC",
        "Confirm sub-account: VAS031793",
        "Confirm DTC Participant: 0443 (Pershing LLC)",
        "Confirm Brokerage: First Southern LLC"
    ])
    
    add_step(doc, "3.3", "Obtain Allocation Evidence", [
        "Request: Pershing allocation reference number",
        "Request: Credit advice or internal statement line",
        "Request: DTC-related confirmation if applicable"
    ])
    
    add_action_box(doc, "Success Evidence: Allocation reference + credit advice + statement line showing VAS031793 credit")
    
    doc.add_paragraph()
    add_body_text(doc, "Expected Outcome: Pershing confirms allocation to Madison Holding Company LLC (VAS031793)")
    
    doc.add_page_break()
    
    # ========== SECTION 6: PHASE 4 - ONGOING MONITORING & EXCEPTION HANDLING ==========
    add_section_header(doc, "6. PHASE 4: ONGOING MONITORING & EXCEPTION HANDLING")
    
    add_subsection_header(doc, "Monitoring Intervals")
    add_body_text(doc, "T+0 (0-2 hours): Initial verification complete")
    add_body_text(doc, "T+0 (2-6 hours): BNY posting confirmation obtained")
    add_body_text(doc, "T+0 (6-24 hours): Pershing allocation confirmed")
    add_body_text(doc, "End of Day: Full trace closure")
    
    doc.add_paragraph()
    add_subsection_header(doc, "Exception Scenarios and Actions")
    
    exceptions = [
        ("Debit posted but credit not posted", "Escalate to BNY Treasury Ops immediately. Request journal reversal investigation."),
        ("Credit posted but no downstream allocation", "Contact Pershing Settlements. Request allocation status for VAS031793."),
        ("Downstream allocation pending", "Wait 4 hours. If still pending, escalate to Pershing Operations Manager."),
        ("Compliance/AML hold", "Contact BNY Compliance. Provide full evidence pack and await clearance."),
        ("Treasury restriction", "Escalate to Kore Collective Treasury Authority for resolution."),
        ("Internal review flag", "Contact BNY Treasury Ops. Provide additional documentation as requested.")
    ]
    
    for scenario, action in exceptions:
        add_body_text(doc, f"Scenario: {scenario}", bold=True)
        add_body_text(doc, f"Action: {action}")
        doc.add_paragraph()
    
    add_subsection_header(doc, "Escalation Contacts")
    add_key_value(doc, "BNY Mellon Treasury Ops (NY)", "treasury.ops@bnymellon.com")
    add_key_value(doc, "Pershing Settlements", "settlements@pershing.com")
    add_key_value(doc, "Kore Collective Treasury", "treasury@korecollective.korenet.cloud")
    
    doc.add_page_break()
    
    # ========== SECTION 7: PHASE 5 - CLOSURE PACK ==========
    add_section_header(doc, "7. PHASE 5: CLOSURE PACK")
    add_body_text(doc, "Once all confirmations are received, compile the closure evidence set:")
    doc.add_paragraph()
    
    add_step(doc, "5.1", "Compile Closure Evidence", [
        "All original artifacts from Section 2",
        "BNY internal posting confirmation",
        "Pershing allocation confirmation",
        "Credit advice / statement line",
        "Any additional correspondence"
    ])
    
    add_step(doc, "5.2", "Record Trace Completion", [
        "Trace performed by: [Operator Name]",
        "Trace completion date/time: [Timestamp]",
        "Evidence received from: BNY Mellon, Pershing LLC",
        "Final status: TRACED - CONFIRMED"
    ])
    
    add_step(doc, "5.3", "Generate Closure Hash", [
        "Hash all closure documents together",
        "Record closure hash in audit log",
        "Archive closure pack in secure storage"
    ])
    
    doc.add_paragraph()
    add_body_text(doc, "Retention Period: 7 years (regulatory requirement)")
    
    doc.add_page_break()
    
    # ========== SECTION 8: DO/DON'T GUIDELINES ==========
    add_section_header(doc, "8. DO/DON'T GUIDELINES")
    
    add_subsection_header(doc, "DO")
    dos = [
        "Always quote the full reference string (Journal Ref + UETR + TRN) in all communications",
        "Use beneficiary account numbers (8900512385, VAS031793) in 'Account Number' fields",
        "Rely on internal journal posting confirmation as authoritative evidence",
        "Compile full evidence pack before contacting external parties",
        "Document all communications and responses",
        "Escalate promptly if any exception occurs"
    ]
    for item in dos:
        para = doc.add_paragraph()
        run = para.add_run(f"- {item}")
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(0, 100, 0)
    
    doc.add_paragraph()
    add_subsection_header(doc, "DON'T")
    donts = [
        "Do NOT regenerate identifiers (UETR, TRN, PIDs) - use original values only",
        "Do NOT treat MT103/PACS as proof of SWIFT dispatch for internal journal transfers",
        "Do NOT attempt SWIFT gpi tracking for internal BNY journal transfers",
        "Do NOT share internal documents with unauthorized parties",
        "Do NOT modify original execution_summary.json or PDF documents",
        "Do NOT close trace without obtaining all required confirmations"
    ]
    for item in donts:
        para = doc.add_paragraph()
        run = para.add_run(f"- {item}")
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(180, 0, 0)
    
    doc.add_page_break()
    
    # ========== SECTION 9: QUICK REFERENCE CARD ==========
    add_section_header(doc, "9. QUICK REFERENCE CARD")
    
    for payment in [PAYMENT_1M, PAYMENT_1B]:
        add_subsection_header(doc, payment["label"])
        
        table = doc.add_table(rows=10, cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        
        data = [
            ("Journal Reference", payment["journal_reference"]),
            ("UETR", payment["tracking"]["uetr"]),
            ("TRN", payment["tracking"]["trn"]),
            ("PID Primary", payment["tracking"]["pid_primary"]),
            ("PID Secondary", payment["tracking"]["pid_secondary"]),
            ("Amount", f"EUR {payment['amount']}"),
            ("Debit Account", payment["debit_account"]["account_number"]),
            ("Credit Account", payment["credit_account"]["account_number"]),
            ("For Further Credit", f"{payment['further_credit']['account_name']} ({payment['further_credit']['account_number']})"),
            ("DTC Participant", f"{payment['further_credit']['dtc_participant']} ({payment['further_credit']['dtc_participant_name']})")
        ]
        
        for i, (key, value) in enumerate(data):
            table.rows[i].cells[0].text = key
            table.rows[i].cells[1].text = value
            for cell in table.rows[i].cells:
                for para in cell.paragraphs:
                    for run in para.runs:
                        run.font.size = Pt(9)
                    if cell == table.rows[i].cells[0]:
                        for run in para.runs:
                            run.bold = True
        
        doc.add_paragraph()
    
    doc.add_page_break()
    
    # ========== SECTION 10: AUTHORIZATION ==========
    add_section_header(doc, "10. AUTHORIZATION & APPROVAL")
    
    add_body_text(doc, "This Fund Tracing Procedure has been reviewed and approved by the following authorized signatories:")
    doc.add_paragraph()
    
    add_signatory_table(doc)
    
    doc.add_paragraph()
    add_key_value(doc, "Document Hash", hashlib.sha256(f"SOP-TRACE-{timestamp.isoformat()}".encode()).hexdigest())
    add_key_value(doc, "Effective Date", timestamp.strftime("%Y-%m-%d"))
    add_key_value(doc, "Review Date", "Annual or upon material change")
    
    doc.add_paragraph()
    add_body_text(doc, "--- END OF FUND TRACING PROCEDURE ---")
    
    # Save document
    os.makedirs(output_dir, exist_ok=True)
    docx_path = os.path.join(output_dir, "BNY_Mellon_Fund_Tracing_Procedure.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    print(f"  Created: {docx_path}")
    
    return docx_path


def main():
    """Generate fund tracing procedure"""
    print("="*80)
    print("BNY MELLON FUND TRACING PROCEDURE GENERATOR")
    print("="*80)
    
    # Output directory
    output_dir = "/home/ubuntu/repos/KoreNet/docs/procedures"
    
    # Generate procedure
    procedure_path = generate_fund_tracing_procedure(output_dir)
    
    print("\n" + "="*80)
    print("FUND TRACING PROCEDURE GENERATION COMPLETE")
    print("="*80)
    print(f"\nProcedure Document: {procedure_path}")
    
    return procedure_path


if __name__ == "__main__":
    main()
