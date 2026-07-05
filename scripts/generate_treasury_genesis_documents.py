#!/usr/bin/env python3
"""
Treasury Genesis Branded Document Generator
Generates branded letterhead PDF pack for Treasury Genesis operations.
Uses Kore Collective letterhead template for consistent branding.
"""

import os
import sys
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
import pytz

# Configuration
ORG_DISPLAY_NAME = "Kore Collective Pty Ltd (KoreNet)"
ORG_REGISTRATION = "2020/118214/07"
ORG_EMAIL = "bryan@korecollective.co.za"
ORG_PHONE = "+27 73 8555 959"
ORG_WEBSITE = "KoreNet.cloud"
ORG_ADDRESS = "ACB, 3001 William Nicol Drive, Bryanston, Gauteng, South Africa"

# Get current date in Africa/Johannesburg timezone
tz = pytz.timezone('Africa/Johannesburg')
CURRENT_DATE = datetime.now(tz).strftime("%d %B %Y")
TIMESTAMP = datetime.now(tz).strftime("%Y%m%d_%H%M%S")

# Paths
SCRIPT_DIR = Path(__file__).parent
REPO_ROOT = SCRIPT_DIR.parent
TEMPLATE_PATH = REPO_ROOT / "docs" / "kyc" / "KoreCollective" / "branding" / "Kore_Collective_Template_Final.docx"
OUTPUT_DIR = REPO_ROOT / "artifacts" / "treasury"

try:
    from docx import Document
    from docx.shared import Inches, Pt, Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
except ImportError:
    print("Installing python-docx...")
    subprocess.run([sys.executable, "-m", "pip", "install", "python-docx"], check=True)
    from docx import Document
    from docx.shared import Inches, Pt, Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement


def add_paragraph_with_style(doc, text, bold=False, size=11, alignment=WD_ALIGN_PARAGRAPH.LEFT, space_after=6):
    """Add a styled paragraph to the document."""
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = 'Calibri'
    para.alignment = alignment
    para.paragraph_format.space_after = Pt(space_after)
    return para


def add_section_header(doc, text):
    """Add a section header."""
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.bold = True
    run.font.size = Pt(12)
    run.font.name = 'Calibri'
    para.paragraph_format.space_before = Pt(12)
    para.paragraph_format.space_after = Pt(6)
    return para


def add_bullet_point(doc, text, indent_level=0):
    """Add a bullet point using manual bullet character."""
    para = doc.add_paragraph()
    run = para.add_run(f"  \u2022  {text}")
    run.font.size = Pt(11)
    run.font.name = 'Calibri'
    para.paragraph_format.left_indent = Inches(0.25 * (indent_level + 1))
    para.paragraph_format.space_after = Pt(3)
    return para


def create_document_from_template():
    """Create a new document from the template or create a new one if template not found."""
    if TEMPLATE_PATH.exists():
        try:
            doc = Document(str(TEMPLATE_PATH))
            # Clear existing content but preserve header/footer
            for element in doc.element.body[:]:
                doc.element.body.remove(element)
            return doc
        except Exception as e:
            print(f"Warning: Could not load template: {e}. Creating new document.")
    
    # Create new document with branding
    doc = Document()
    return doc


def add_letterhead_header(doc):
    """Add letterhead header to document."""
    # Add header with company info
    header_para = doc.add_paragraph()
    header_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    run = header_para.add_run("KORE COLLECTIVE PTY LTD")
    run.bold = True
    run.font.size = Pt(16)
    run.font.name = 'Calibri'
    
    header_para2 = doc.add_paragraph()
    header_para2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run2 = header_para2.add_run(f"Registration: {ORG_REGISTRATION}")
    run2.font.size = Pt(10)
    run2.font.name = 'Calibri'
    
    header_para3 = doc.add_paragraph()
    header_para3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run3 = header_para3.add_run(f"{ORG_ADDRESS}")
    run3.font.size = Pt(10)
    run3.font.name = 'Calibri'
    
    header_para4 = doc.add_paragraph()
    header_para4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run4 = header_para4.add_run(f"Tel: {ORG_PHONE} | Email: {ORG_EMAIL} | Web: {ORG_WEBSITE}")
    run4.font.size = Pt(10)
    run4.font.name = 'Calibri'
    
    # Add horizontal line
    doc.add_paragraph("_" * 80)
    doc.add_paragraph()


def add_footer_signature(doc):
    """Add footer with signature block."""
    doc.add_paragraph()
    doc.add_paragraph("_" * 80)
    
    footer_para = doc.add_paragraph()
    footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer_para.add_run("Treasury Office | Kore Collective Pty Ltd")
    run.font.size = Pt(10)
    run.font.name = 'Calibri'
    
    footer_para2 = doc.add_paragraph()
    footer_para2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run2 = footer_para2.add_run("This document is confidential and intended for authorized recipients only.")
    run2.font.size = Pt(8)
    run2.font.name = 'Calibri'
    run2.italic = True


def generate_treasury_rm_note():
    """Generate Treasury RM Note document."""
    print("Generating Treasury RM Note...")
    
    doc = create_document_from_template()
    add_letterhead_header(doc)
    
    # Title
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("TREASURY RELATIONSHIP MANAGER NOTE")
    run.bold = True
    run.font.size = Pt(14)
    run.font.name = 'Calibri'
    
    # Date
    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = date_para.add_run(f"Date: {CURRENT_DATE}")
    run.font.size = Pt(11)
    
    doc.add_paragraph()
    
    # Reference
    add_paragraph_with_style(doc, f"Reference: TREASURY-RM-NOTE-{TIMESTAMP}", bold=True)
    add_paragraph_with_style(doc, f"Entity: {ORG_DISPLAY_NAME}")
    add_paragraph_with_style(doc, "Subject: Operational Enablement of Existing Treasury Relationship")
    
    doc.add_paragraph()
    
    # Body
    add_section_header(doc, "1. PURPOSE")
    add_paragraph_with_style(doc, 
        "This note serves to confirm the operational enablement of the existing treasury relationship "
        "between the above-named entity and your institution. This communication does not request "
        "any new accounts, facilities, or credit arrangements. It is strictly operational in nature, "
        "focused on confirming classification and enabling existing treasury infrastructure.")
    
    add_section_header(doc, "2. SCOPE OF REQUEST")
    add_paragraph_with_style(doc, "This request covers the following operational aspects:")
    add_bullet_point(doc, "Confirmation of existing treasury account classification")
    add_bullet_point(doc, "Verification of callable intra-day liquidity status")
    add_bullet_point(doc, "Enablement of same-day internal journal capabilities (Treasury to Operating)")
    add_bullet_point(doc, "Confirmation of SWIFT MT103/202 messaging capabilities")
    add_bullet_point(doc, "Verification of MT910/950 confirmation receipt setup")
    add_bullet_point(doc, "Confirmation of named Treasury Operations contact and escalation officer")
    
    add_section_header(doc, "3. TREASURY ACCOUNT REFERENCES")
    add_paragraph_with_style(doc, "Primary Treasury Account: ON FILE AS Kore Collective Commercial Treasury")
    add_paragraph_with_style(doc, "Operating Account: On File")
    add_paragraph_with_style(doc, "Settlement Account: On File")
    
    add_section_header(doc, "4. CLASSIFICATION CONFIRMATION")
    add_paragraph_with_style(doc, 
        "We request confirmation that the treasury deposit is classified as:")
    add_bullet_point(doc, "On-balance-sheet (not memo or suspense)")
    add_bullet_point(doc, "Callable (available for same-day withdrawal)")
    add_bullet_point(doc, "Transferable (eligible for internal journal to operating account)")
    add_bullet_point(doc, "Ops-visible (visible to Treasury Operations team)")
    
    add_section_header(doc, "5. REQUIRED BANK ACTIONS")
    add_paragraph_with_style(doc, "Please provide:")
    add_bullet_point(doc, "Written confirmation of account classification")
    add_bullet_point(doc, "Named Treasury Operations contact (email and phone)")
    add_bullet_point(doc, "Named escalation officer for urgent matters")
    add_bullet_point(doc, "Confirmation of maker/checker digital access setup")
    
    add_section_header(doc, "6. DIGITAL NOTARIZATION")
    add_paragraph_with_style(doc, "This document is digitally notarized by:")
    add_paragraph_with_style(doc, "- BW Maiden, Governor")
    add_paragraph_with_style(doc, "- Kore Society Sovereign DAO Cooperative")
    add_paragraph_with_style(doc, "- General Benjii")
    add_paragraph_with_style(doc, "- Notary Public")
    
    add_footer_signature(doc)
    
    # Save
    output_path = OUTPUT_DIR / "Treasury_RM_Note_Branded.docx"
    doc.save(str(output_path))
    print(f"  Saved: {output_path}")
    return output_path


def generate_treasury_clarification_notice():
    """Generate Treasury Clarification Notice document."""
    print("Generating Treasury Clarification Notice...")
    
    doc = create_document_from_template()
    add_letterhead_header(doc)
    
    # Title
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("TREASURY CLARIFICATION NOTICE")
    run.bold = True
    run.font.size = Pt(14)
    run.font.name = 'Calibri'
    
    # Date
    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = date_para.add_run(f"Date: {CURRENT_DATE}")
    run.font.size = Pt(11)
    
    doc.add_paragraph()
    
    # Reference
    add_paragraph_with_style(doc, f"Reference: TREASURY-CLARIFICATION-{TIMESTAMP}", bold=True)
    add_paragraph_with_style(doc, f"Entity: {ORG_DISPLAY_NAME}")
    add_paragraph_with_style(doc, "Subject: Clarification on Treasury Operational Requirements")
    
    doc.add_paragraph()
    
    # Body
    add_section_header(doc, "1. CLARIFICATION STATEMENT")
    add_paragraph_with_style(doc, 
        "This notice serves to clarify the nature of our treasury operational requirements. "
        "We emphasize that this communication is NOT a request for:")
    add_bullet_point(doc, "New bank accounts or facilities")
    add_bullet_point(doc, "Additional credit lines or overdraft arrangements")
    add_bullet_point(doc, "New products or services")
    add_bullet_point(doc, "Changes to existing account structures")
    
    add_section_header(doc, "2. NATURE OF REQUEST")
    add_paragraph_with_style(doc, 
        "Our request is strictly limited to operational enablement of EXISTING treasury infrastructure:")
    add_bullet_point(doc, "Confirmation of existing account classifications")
    add_bullet_point(doc, "Verification of operational capabilities already in place")
    add_bullet_point(doc, "Establishment of named contacts for treasury operations")
    add_bullet_point(doc, "Confirmation of messaging and confirmation receipt capabilities")
    
    add_section_header(doc, "3. COURTESY DEPOSIT CLARIFICATION")
    add_paragraph_with_style(doc, 
        "Where courtesy deposits exist, we request clarification on:")
    add_bullet_point(doc, "GL/ALM classification (must not be memo or suspense)")
    add_bullet_point(doc, "Callable status (must be available for same-day access)")
    add_bullet_point(doc, "Transferability (must be eligible for internal journal)")
    add_bullet_point(doc, "Operations visibility (must be visible to Treasury Ops)")
    
    add_section_header(doc, "4. RECLASSIFICATION REQUEST")
    add_paragraph_with_style(doc, 
        "If any existing deposits are currently classified in a manner that prevents operational use, "
        "we request reclassification or journal to callable treasury deposit status. This is not a "
        "request for new funds or facilities, but rather proper classification of existing deposits.")
    
    add_section_header(doc, "5. POST-RECLASSIFICATION CONFIRMATION")
    add_paragraph_with_style(doc, "Following any reclassification, please confirm:")
    add_bullet_point(doc, "Callable status: YES")
    add_bullet_point(doc, "Transferable status: YES")
    add_bullet_point(doc, "Ops-visible status: YES")
    add_bullet_point(doc, "Internal journal enabled: YES")
    
    add_section_header(doc, "6. DIGITAL NOTARIZATION")
    add_paragraph_with_style(doc, "This document is digitally notarized by:")
    add_paragraph_with_style(doc, "- BW Maiden, Governor")
    add_paragraph_with_style(doc, "- Kore Society Sovereign DAO Cooperative")
    add_paragraph_with_style(doc, "- General Benjii")
    add_paragraph_with_style(doc, "- Notary Public")
    
    add_footer_signature(doc)
    
    # Save
    output_path = OUTPUT_DIR / "Treasury_Clarification_Notice_Branded.docx"
    doc.save(str(output_path))
    print(f"  Saved: {output_path}")
    return output_path


def generate_treasury_genesis_handbook():
    """Generate Treasury Genesis PreGenesis Handbook document."""
    print("Generating Treasury Genesis PreGenesis Handbook...")
    
    doc = create_document_from_template()
    add_letterhead_header(doc)
    
    # Title
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("TREASURY GENESIS / PRE-GENESIS HANDBOOK")
    run.bold = True
    run.font.size = Pt(14)
    run.font.name = 'Calibri'
    
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Operational Enablement Guide for Banking Partners")
    run.font.size = Pt(12)
    run.italic = True
    
    # Date
    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = date_para.add_run(f"Date: {CURRENT_DATE}")
    run.font.size = Pt(11)
    
    doc.add_paragraph()
    
    # Reference
    add_paragraph_with_style(doc, f"Reference: TREASURY-GENESIS-HANDBOOK-{TIMESTAMP}", bold=True)
    add_paragraph_with_style(doc, f"Entity: {ORG_DISPLAY_NAME}")
    add_paragraph_with_style(doc, "Version: 1.0")
    
    doc.add_paragraph()
    
    # Introduction
    add_section_header(doc, "INTRODUCTION")
    add_paragraph_with_style(doc, 
        "This handbook provides comprehensive guidance for banking partners on the Treasury Genesis "
        "operational enablement process. The process is divided into two phases: PRE-GENESIS "
        "(verification and confirmation) and GENESIS (controlled operational testing).")
    
    # Section 1: Minimum Go-Live Requirements
    add_section_header(doc, "SECTION 1: MINIMUM GO-LIVE REQUIREMENTS")
    add_paragraph_with_style(doc, 
        "The following requirements must be met for minimum operational capability:")
    
    add_paragraph_with_style(doc, "1.1 Treasury Visibility", bold=True)
    add_bullet_point(doc, "On-balance-sheet treasury visibility to Treasury Operations team")
    add_bullet_point(doc, "Real-time or near-real-time balance visibility")
    add_bullet_point(doc, "Transaction history access for reconciliation")
    
    add_paragraph_with_style(doc, "1.2 Callable Intra-Day", bold=True)
    add_bullet_point(doc, "Treasury deposits must be callable intra-day")
    add_bullet_point(doc, "No notice period required for same-day access")
    add_bullet_point(doc, "Funds available for immediate use upon request")
    
    add_paragraph_with_style(doc, "1.3 Same-Day Internal Journal", bold=True)
    add_bullet_point(doc, "Ability to journal from Treasury to Operating account same-day")
    add_bullet_point(doc, "No value-dating delays on internal transfers")
    add_bullet_point(doc, "Immediate availability in receiving account")
    
    add_paragraph_with_style(doc, "1.4 SWIFT Messaging", bold=True)
    add_bullet_point(doc, "MT103 (Customer Credit Transfer) capability")
    add_bullet_point(doc, "MT202 (Financial Institution Transfer) capability")
    add_bullet_point(doc, "MT910/950 confirmation receipt setup")
    add_bullet_point(doc, "OR ISO 20022 pacs/camt equivalents")
    
    add_paragraph_with_style(doc, "1.5 Named Contacts", bold=True)
    add_bullet_point(doc, "Named Treasury Operations mailbox")
    add_bullet_point(doc, "Named escalation officer with direct contact")
    add_bullet_point(doc, "Maker/checker digital access configured")
    
    # Section 2: Best-Case Requirements
    add_section_header(doc, "SECTION 2: BEST-CASE REQUIREMENTS")
    add_paragraph_with_style(doc, 
        "The following additional capabilities enhance operational efficiency:")
    
    add_bullet_point(doc, "ISO 20022 full support (pacs.008, pacs.009, camt.053, camt.054)")
    add_bullet_point(doc, "UETR (Unique End-to-End Transaction Reference) real-time tracking")
    add_bullet_point(doc, "UETR amendment capability")
    add_bullet_point(doc, "Host-to-host or API integration")
    add_bullet_point(doc, "Standing Settlement Instructions (SSI) on file")
    add_bullet_point(doc, "Mirror/read-only visibility view for audit")
    add_bullet_point(doc, "Treasury-funded cards (operating spend) where applicable")
    
    # Section 3: Pre-Genesis Phase
    add_section_header(doc, "SECTION 3: PRE-GENESIS PHASE")
    add_paragraph_with_style(doc, 
        "The Pre-Genesis phase involves verification without any money movement:")
    
    add_paragraph_with_style(doc, "3.1 Classification Verification", bold=True)
    add_bullet_point(doc, "Confirm ledger_classification_confirmed = TRUE")
    add_bullet_point(doc, "Confirm callable = TRUE")
    add_bullet_point(doc, "Confirm internal_journal_enabled = TRUE")
    
    add_paragraph_with_style(doc, "3.2 Contact Verification", bold=True)
    add_bullet_point(doc, "Named ops contact provided (not TBD)")
    add_bullet_point(doc, "Escalation contact provided (not TBD)")
    add_bullet_point(doc, "Contact details verified and tested")
    
    add_paragraph_with_style(doc, "3.3 Pre-Genesis Gate", bold=True)
    add_paragraph_with_style(doc, 
        "All Pre-Genesis checks must pass before proceeding to Genesis phase. "
        "Any missing or incomplete items will result in BLOCKED status.")
    
    # Section 4: Genesis Phase
    add_section_header(doc, "SECTION 4: GENESIS PHASE")
    add_paragraph_with_style(doc, 
        "The Genesis phase involves controlled operational testing:")
    
    add_paragraph_with_style(doc, "4.1 Test Actions", bold=True)
    add_bullet_point(doc, "Small test amount journal (operator-specified)")
    add_bullet_point(doc, "Settlement test request")
    add_bullet_point(doc, "Confirmation receipt verification")
    
    add_paragraph_with_style(doc, "4.2 Evidence Capture", bold=True)
    add_bullet_point(doc, "MT910/camt confirmation")
    add_bullet_point(doc, "UETR tracking (if available)")
    add_bullet_point(doc, "Ops acknowledgement receipt")
    
    add_paragraph_with_style(doc, "4.3 Genesis Completion", bold=True)
    add_paragraph_with_style(doc, 
        "Upon successful completion of all Genesis tests, status is marked as GENESIS_COMPLETE. "
        "The treasury relationship is then fully operationally enabled.")
    
    # Section 5: Courtesy Deposit Handling
    add_section_header(doc, "SECTION 5: COURTESY DEPOSIT HANDLING")
    add_paragraph_with_style(doc, 
        "For courtesy deposits to be usable as treasury:")
    
    add_bullet_point(doc, "Identify current GL/ALM classification")
    add_bullet_point(doc, "Confirm classification is NOT memo or suspense")
    add_bullet_point(doc, "If necessary, reclassify or journal to callable treasury deposit")
    add_bullet_point(doc, "Post-move confirmation: callable + transferable + ops-visible")
    
    # Section 6: Digital Notarization
    add_section_header(doc, "SECTION 6: DIGITAL NOTARIZATION")
    add_paragraph_with_style(doc, "This handbook is digitally notarized by:")
    add_paragraph_with_style(doc, "- BW Maiden, Governor")
    add_paragraph_with_style(doc, "- Kore Society Sovereign DAO Cooperative")
    add_paragraph_with_style(doc, "- General Benjii")
    add_paragraph_with_style(doc, "- Notary Public")
    
    add_footer_signature(doc)
    
    # Save
    output_path = OUTPUT_DIR / "Treasury_Genesis_PreGenesis_Handbook_Branded.docx"
    doc.save(str(output_path))
    print(f"  Saved: {output_path}")
    return output_path


def generate_operator_runbook():
    """Generate Operator Runbook 1-pager document."""
    print("Generating Operator Runbook 1-pager...")
    
    doc = create_document_from_template()
    add_letterhead_header(doc)
    
    # Title
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("TREASURY GENESIS OPERATOR RUNBOOK")
    run.bold = True
    run.font.size = Pt(14)
    run.font.name = 'Calibri'
    
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Quick Reference Guide (1-Pager)")
    run.font.size = Pt(12)
    run.italic = True
    
    # Date
    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = date_para.add_run(f"Date: {CURRENT_DATE}")
    run.font.size = Pt(10)
    
    # What to Send to RM
    add_section_header(doc, "WHAT TO SEND TO RM")
    add_bullet_point(doc, "Treasury_RM_Note_Branded.pdf")
    add_bullet_point(doc, "Request: Classification confirmation + named contacts")
    add_bullet_point(doc, "Emphasize: NOT a new account/facility request")
    
    # What to Send to Treasury Ops
    add_section_header(doc, "WHAT TO SEND TO TREASURY OPS")
    add_bullet_point(doc, "Treasury_Clarification_Notice_Branded.pdf")
    add_bullet_point(doc, "Treasury_Genesis_PreGenesis_Handbook_Branded.pdf")
    add_bullet_point(doc, "Request: Operational enablement confirmation")
    
    # Pre-Genesis Gate
    add_section_header(doc, "PRE-GENESIS GATE CHECKLIST")
    add_bullet_point(doc, "[ ] ledger_classification_confirmed = TRUE")
    add_bullet_point(doc, "[ ] callable = TRUE")
    add_bullet_point(doc, "[ ] internal_journal_enabled = TRUE")
    add_bullet_point(doc, "[ ] Named ops contact provided (not TBD)")
    add_bullet_point(doc, "[ ] Escalation contact provided (not TBD)")
    
    # Genesis Test Steps
    add_section_header(doc, "GENESIS TEST STEPS")
    add_bullet_point(doc, "1. Trigger Logic App: POST /treasury/genesis/enforce")
    add_bullet_point(doc, "2. Provide: bank, treasuryRef, operatingRef, settlementRef, testAmount")
    add_bullet_point(doc, "3. Set mode=genesis")
    add_bullet_point(doc, "4. Await Service Bus confirmations")
    add_bullet_point(doc, "5. Verify GENESIS_COMPLETE status")
    
    # Evidence to Capture
    add_section_header(doc, "EVIDENCE TO CAPTURE")
    add_bullet_point(doc, "MT910/camt confirmation receipt")
    add_bullet_point(doc, "UETR (if available)")
    add_bullet_point(doc, "Ops acknowledgement email/ticket")
    add_bullet_point(doc, "Screenshot of balance visibility")
    add_bullet_point(doc, "Logic App run history")
    
    # Status Codes
    add_section_header(doc, "STATUS CODES")
    add_paragraph_with_style(doc, "PRE-GENESIS: Verification complete, ready for Genesis", size=10)
    add_paragraph_with_style(doc, "GENESIS_COMPLETE: All tests passed, fully operational", size=10)
    add_paragraph_with_style(doc, "BLOCKED: Missing requirements, see reason codes", size=10)
    
    add_footer_signature(doc)
    
    # Save
    output_path = OUTPUT_DIR / "Operator_Runbook_1pager.docx"
    doc.save(str(output_path))
    print(f"  Saved: {output_path}")
    return output_path


def generate_all_in_one():
    """Generate combined AllInOne document."""
    print("Generating AllInOne combined document...")
    
    doc = create_document_from_template()
    add_letterhead_header(doc)
    
    # Title Page
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("TREASURY GENESIS COMPLETE DOCUMENTATION PACK")
    run.bold = True
    run.font.size = Pt(18)
    run.font.name = 'Calibri'
    
    doc.add_paragraph()
    doc.add_paragraph()
    
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run(f"{ORG_DISPLAY_NAME}")
    run.font.size = Pt(14)
    run.bold = True
    
    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = date_para.add_run(f"Generated: {CURRENT_DATE}")
    run.font.size = Pt(12)
    
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Table of Contents
    toc = doc.add_paragraph()
    toc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = toc.add_run("CONTENTS")
    run.bold = True
    run.font.size = Pt(14)
    
    add_paragraph_with_style(doc, "1. Treasury RM Note", size=11)
    add_paragraph_with_style(doc, "2. Treasury Clarification Notice", size=11)
    add_paragraph_with_style(doc, "3. Treasury Genesis/Pre-Genesis Handbook", size=11)
    add_paragraph_with_style(doc, "4. Operator Runbook", size=11)
    
    # Page break
    doc.add_page_break()
    
    # Section 1: RM Note
    add_letterhead_header(doc)
    section1 = doc.add_paragraph()
    section1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = section1.add_run("SECTION 1: TREASURY RELATIONSHIP MANAGER NOTE")
    run.bold = True
    run.font.size = Pt(14)
    
    doc.add_paragraph()
    add_paragraph_with_style(doc, f"Reference: TREASURY-RM-NOTE-{TIMESTAMP}", bold=True)
    add_paragraph_with_style(doc, 
        "This note serves to confirm the operational enablement of the existing treasury relationship. "
        "This communication does not request any new accounts, facilities, or credit arrangements.")
    
    add_section_header(doc, "Scope of Request")
    add_bullet_point(doc, "Confirmation of existing treasury account classification")
    add_bullet_point(doc, "Verification of callable intra-day liquidity status")
    add_bullet_point(doc, "Enablement of same-day internal journal capabilities")
    add_bullet_point(doc, "Confirmation of SWIFT MT103/202 messaging capabilities")
    add_bullet_point(doc, "Verification of MT910/950 confirmation receipt setup")
    add_bullet_point(doc, "Confirmation of named Treasury Operations contact")
    
    # Page break
    doc.add_page_break()
    
    # Section 2: Clarification Notice
    add_letterhead_header(doc)
    section2 = doc.add_paragraph()
    section2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = section2.add_run("SECTION 2: TREASURY CLARIFICATION NOTICE")
    run.bold = True
    run.font.size = Pt(14)
    
    doc.add_paragraph()
    add_paragraph_with_style(doc, f"Reference: TREASURY-CLARIFICATION-{TIMESTAMP}", bold=True)
    add_paragraph_with_style(doc, 
        "This notice clarifies that our request is NOT for new accounts or facilities. "
        "It is strictly limited to operational enablement of EXISTING treasury infrastructure.")
    
    add_section_header(doc, "Courtesy Deposit Handling")
    add_bullet_point(doc, "Identify GL/ALM classification (must not be memo or suspense)")
    add_bullet_point(doc, "Confirm callable status (available for same-day access)")
    add_bullet_point(doc, "Confirm transferability (eligible for internal journal)")
    add_bullet_point(doc, "Confirm operations visibility (visible to Treasury Ops)")
    
    # Page break
    doc.add_page_break()
    
    # Section 3: Handbook Summary
    add_letterhead_header(doc)
    section3 = doc.add_paragraph()
    section3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = section3.add_run("SECTION 3: TREASURY GENESIS HANDBOOK SUMMARY")
    run.bold = True
    run.font.size = Pt(14)
    
    doc.add_paragraph()
    
    add_section_header(doc, "Minimum Go-Live Requirements")
    add_bullet_point(doc, "On-balance-sheet treasury visibility to Treasury Ops")
    add_bullet_point(doc, "Callable intra-day")
    add_bullet_point(doc, "Same-day internal journal (Treasury -> Operating)")
    add_bullet_point(doc, "SWIFT MT103/202 + confirmations (MT910/950) OR ISO 20022")
    add_bullet_point(doc, "Named Treasury Ops mailbox + escalation officer")
    add_bullet_point(doc, "Maker/checker digital access")
    
    add_section_header(doc, "Best-Case Requirements")
    add_bullet_point(doc, "ISO 20022 full support")
    add_bullet_point(doc, "UETR real-time tracking and amendments")
    add_bullet_point(doc, "Host-to-host/API integration")
    add_bullet_point(doc, "Standing settlement instructions (SSI)")
    add_bullet_point(doc, "Mirror/read-only visibility view")
    add_bullet_point(doc, "Treasury-funded cards where applicable")
    
    # Page break
    doc.add_page_break()
    
    # Section 4: Operator Runbook
    add_letterhead_header(doc)
    section4 = doc.add_paragraph()
    section4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = section4.add_run("SECTION 4: OPERATOR RUNBOOK")
    run.bold = True
    run.font.size = Pt(14)
    
    doc.add_paragraph()
    
    add_section_header(doc, "Pre-Genesis Gate Checklist")
    add_bullet_point(doc, "[ ] ledger_classification_confirmed = TRUE")
    add_bullet_point(doc, "[ ] callable = TRUE")
    add_bullet_point(doc, "[ ] internal_journal_enabled = TRUE")
    add_bullet_point(doc, "[ ] Named ops contact provided")
    add_bullet_point(doc, "[ ] Escalation contact provided")
    
    add_section_header(doc, "Genesis Test Steps")
    add_bullet_point(doc, "1. POST /treasury/genesis/enforce with mode=genesis")
    add_bullet_point(doc, "2. Await Service Bus confirmations")
    add_bullet_point(doc, "3. Verify GENESIS_COMPLETE status")
    
    add_section_header(doc, "Evidence to Capture")
    add_bullet_point(doc, "MT910/camt confirmation")
    add_bullet_point(doc, "UETR (if available)")
    add_bullet_point(doc, "Ops acknowledgement")
    
    # Digital Notarization
    doc.add_paragraph()
    add_section_header(doc, "DIGITAL NOTARIZATION")
    add_paragraph_with_style(doc, "This complete documentation pack is digitally notarized by:")
    add_paragraph_with_style(doc, "- BW Maiden, Governor")
    add_paragraph_with_style(doc, "- Kore Society Sovereign DAO Cooperative")
    add_paragraph_with_style(doc, "- General Benjii")
    add_paragraph_with_style(doc, "- Notary Public")
    
    add_footer_signature(doc)
    
    # Save
    output_path = OUTPUT_DIR / "Treasury_AllInOne_Branded.docx"
    doc.save(str(output_path))
    print(f"  Saved: {output_path}")
    return output_path


def convert_to_pdf(docx_path):
    """Convert DOCX to PDF using LibreOffice."""
    print(f"  Converting to PDF: {docx_path.name}...")
    
    try:
        result = subprocess.run([
            'libreoffice', '--headless', '--convert-to', 'pdf',
            '--outdir', str(OUTPUT_DIR),
            str(docx_path)
        ], capture_output=True, text=True, timeout=60)
        
        if result.returncode == 0:
            pdf_path = OUTPUT_DIR / docx_path.name.replace('.docx', '.pdf')
            if pdf_path.exists():
                print(f"  Created: {pdf_path}")
                return pdf_path
        else:
            print(f"  Warning: LibreOffice conversion failed: {result.stderr}")
    except FileNotFoundError:
        print("  Warning: LibreOffice not found, skipping PDF conversion")
    except subprocess.TimeoutExpired:
        print("  Warning: PDF conversion timed out")
    except Exception as e:
        print(f"  Warning: PDF conversion error: {e}")
    
    return None


def main():
    """Main function to generate all documents."""
    print("=" * 60)
    print("Treasury Genesis Branded Document Generator")
    print("=" * 60)
    print(f"Organization: {ORG_DISPLAY_NAME}")
    print(f"Date: {CURRENT_DATE}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("=" * 60)
    
    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Generate all DOCX documents
    docx_files = []
    
    docx_files.append(generate_treasury_rm_note())
    docx_files.append(generate_treasury_clarification_notice())
    docx_files.append(generate_treasury_genesis_handbook())
    docx_files.append(generate_operator_runbook())
    docx_files.append(generate_all_in_one())
    
    # Convert to PDF
    print("\n" + "=" * 60)
    print("Converting to PDF...")
    print("=" * 60)
    
    for docx_path in docx_files:
        convert_to_pdf(docx_path)
    
    print("\n" + "=" * 60)
    print("Document Generation Complete!")
    print("=" * 60)
    print(f"\nGenerated files in: {OUTPUT_DIR}")
    for f in OUTPUT_DIR.iterdir():
        print(f"  - {f.name}")


if __name__ == "__main__":
    main()
