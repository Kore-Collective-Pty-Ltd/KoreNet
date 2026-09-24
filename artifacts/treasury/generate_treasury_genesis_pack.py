#!/usr/bin/env python3
"""
Treasury Genesis Branded Letterhead PDF Pack Generator
Version: 7.7.7

Generates name-neutral, bank-agnostic Treasury Genesis documentation
on Kore Collective letterhead for operational enablement of EXISTING treasury relationships.

Deliverables:
- Treasury_RM_Note_Branded.pdf/.docx
- Treasury_Clarification_Notice_Branded.pdf/.docx
- Treasury_Genesis_PreGenesis_Handbook_Branded.pdf/.docx
- Treasury_AllInOne_Branded.pdf/.docx
- Operator_Runbook_1pager.pdf/.docx
"""

import os
import sys
import json
import datetime
import subprocess
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
    ListFlowable,
    ListItem,
    KeepTogether,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# Configuration - using existing values from notes
ORG_DISPLAY_NAME = "Kore Collective Pty Ltd"
ORG_REGISTRATION = "2020/118214/07"
ORG_EMAIL = "bryan@korenet.cloud"
ORG_PHONE = "+27 73 855 5959 | +27 71 233 7311"
ORG_WEBSITE = "www.korecollective.co.za"
ORG_ADDRESS = "70 Kruger St, President Park AH, Midrand, 1685, South Africa"
TAGLINE = "Shaping the Character of Africa and now the story is Ours"

# Treasury references - "on file" as per prompt
PRIMARY_TREASURY_ACCOUNT_REFERENCE = "on file"
OPERATING_ACCOUNT_REFERENCE = "on file"
SETTLEMENT_ACCOUNT_REFERENCE = "on file"


# Get current date in Africa/Johannesburg timezone
def get_local_date():
    """Get current date in Africa/Johannesburg timezone."""
    import pytz

    tz = pytz.timezone("Africa/Johannesburg")
    return datetime.datetime.now(tz).strftime("%d %B %Y")


# Output directory
OUTPUT_DIR = Path(__file__).parent
ASSETS_DIR = OUTPUT_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "image1.png"


def create_styles():
    """Create custom paragraph styles for the documents."""
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            "LetterheadTitle",
            parent=styles["Heading1"],
            fontSize=22,
            textColor=colors.HexColor("#0563C1"),
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            "Tagline",
            parent=styles["Normal"],
            fontSize=12,
            textColor=colors.HexColor("#605E5C"),
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName="Helvetica-Oblique",
        )
    )

    styles.add(
        ParagraphStyle(
            "DateStyle",
            parent=styles["Normal"],
            fontSize=11,
            textColor=colors.HexColor("#333333"),
            alignment=TA_RIGHT,
            spaceAfter=12,
            fontName="Helvetica",
        )
    )

    styles.add(
        ParagraphStyle(
            "SectionHeader",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#0563C1"),
            spaceBefore=18,
            spaceAfter=8,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            "SubSectionHeader",
            parent=styles["Heading3"],
            fontSize=12,
            textColor=colors.HexColor("#0b3d91"),
            spaceBefore=12,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            "KoreBodyText",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.black,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
            fontName="Helvetica",
            leading=14,
        )
    )

    styles.add(
        ParagraphStyle(
            "BulletText",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.black,
            leftIndent=20,
            spaceAfter=4,
            fontName="Helvetica",
        )
    )

    styles.add(
        ParagraphStyle(
            "FooterText",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#605E5C"),
            alignment=TA_CENTER,
            fontName="Helvetica",
        )
    )

    styles.add(
        ParagraphStyle(
            "SignatureBlock",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.black,
            spaceBefore=24,
            spaceAfter=6,
            fontName="Helvetica",
        )
    )

    styles.add(
        ParagraphStyle(
            "Confidential",
            parent=styles["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#999999"),
            alignment=TA_CENTER,
            fontName="Helvetica-Oblique",
        )
    )

    return styles


def add_letterhead(story, styles, title=""):
    """Add Kore Collective letterhead to the document."""
    # Logo
    if LOGO_PATH.exists():
        logo = Image(str(LOGO_PATH), width=2 * inch, height=1 * inch)
        logo.hAlign = "CENTER"
        story.append(logo)

    # Company name
    story.append(Paragraph(ORG_DISPLAY_NAME.upper(), styles["LetterheadTitle"]))

    # Tagline
    story.append(Paragraph(TAGLINE, styles["Tagline"]))

    # Divider line
    line_data = [["" for _ in range(6)]]
    line_table = Table(line_data, colWidths=[1 * inch] * 6)
    line_table.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, 0), 2, colors.HexColor("#0563C1")),
            ]
        )
    )
    story.append(line_table)
    story.append(Spacer(1, 0.2 * inch))

    # Date
    story.append(Paragraph(get_local_date(), styles["DateStyle"]))

    # Document title if provided
    if title:
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph(title, styles["SectionHeader"]))
        story.append(Spacer(1, 0.1 * inch))


def add_footer(story, styles):
    """Add footer with contact information."""
    story.append(Spacer(1, 0.3 * inch))

    # Divider
    line_data = [["" for _ in range(6)]]
    line_table = Table(line_data, colWidths=[1 * inch] * 6)
    line_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 1, colors.HexColor("#0563C1")),
            ]
        )
    )
    story.append(line_table)
    story.append(Spacer(1, 0.1 * inch))

    # Contact info
    story.append(Paragraph(f"Phone: {ORG_PHONE}", styles["FooterText"]))
    story.append(
        Paragraph(f"Email: {ORG_EMAIL} | Website: {ORG_WEBSITE}", styles["FooterText"])
    )
    story.append(Paragraph(f"Address: {ORG_ADDRESS}", styles["FooterText"]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(f"Registration: {ORG_REGISTRATION}", styles["FooterText"]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(
        Paragraph(
            "Confidential. Digital signatures and blockchain anchoring applied.",
            styles["Confidential"],
        )
    )


def add_signature_block(story, styles):
    """Add name-neutral signature block."""
    story.append(Spacer(1, 0.3 * inch))

    sig_data = [
        ["Treasury Office", "Operations Desk"],
        ["_____________________", "_____________________"],
        ["Treasury Signatory", "Operations Signatory"],
        ["", ""],
        ["Kore Society Sovereign DAO", "Notary Public"],
        ["_____________________", "_____________________"],
        ["DAO Representative", "Notarial Certification"],
    ]

    sig_table = Table(sig_data, colWidths=[3 * inch, 3 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(sig_table)


def generate_rm_note():
    """Generate Treasury RM Note - Branded PDF."""
    filename = OUTPUT_DIR / "Treasury_RM_Note_Branded.pdf"
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
    )
    styles = create_styles()
    story = []

    add_letterhead(story, styles, "TREASURY RELATIONSHIP MANAGER NOTE")

    # Introduction
    story.append(
        Paragraph(
            "This note confirms the operational enablement of the EXISTING treasury relationship. "
            "This is NOT a request for new accounts, facilities, or credit lines. This document serves "
            "to clarify classification, confirm operational readiness, and establish minimum service "
            "requirements for treasury operations.",
            styles["KoreBodyText"],
        )
    )

    # Purpose section
    story.append(Paragraph("1. PURPOSE", styles["SectionHeader"]))
    story.append(
        Paragraph("The purpose of this communication is to:", styles["KoreBodyText"])
    )

    purposes = [
        "Confirm the classification of existing treasury deposits as callable, on-balance-sheet assets",
        "Establish operational visibility requirements for Treasury Operations",
        "Define minimum service requirements for treasury relationship enablement",
        "Clarify that courtesy deposits must be reclassified to usable treasury positions",
    ]
    for p in purposes:
        story.append(Paragraph(f"• {p}", styles["BulletText"]))

    # Account References
    story.append(Paragraph("2. ACCOUNT REFERENCES", styles["SectionHeader"]))

    ref_data = [
        ["Reference Type", "Status"],
        ["Primary Treasury Account", PRIMARY_TREASURY_ACCOUNT_REFERENCE],
        ["Operating Account", OPERATING_ACCOUNT_REFERENCE],
        ["Settlement Account", SETTLEMENT_ACCOUNT_REFERENCE],
    ]
    ref_table = Table(ref_data, colWidths=[3 * inch, 2.5 * inch])
    ref_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0563C1")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(ref_table)

    # Classification Requirements
    story.append(Paragraph("3. CLASSIFICATION REQUIREMENTS", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "All treasury deposits must be classified as follows:",
            styles["KoreBodyText"],
        )
    )

    classifications = [
        "GL/ALM Classification: Treasury Deposit (not memo/suspense)",
        "Callable Status: Intra-day callable without prior notice",
        "Visibility: On-balance-sheet with Treasury Operations visibility",
        "Journal Capability: Same-day internal journal (Treasury → Operating)",
    ]
    for c in classifications:
        story.append(Paragraph(f"• {c}", styles["BulletText"]))

    # Minimum Go-Live Requirements
    story.append(Paragraph("4. MINIMUM GO-LIVE REQUIREMENTS", styles["SectionHeader"]))

    min_reqs = [
        "On-balance-sheet treasury visibility to Treasury Operations",
        "Callable intra-day without prior notice",
        "Same-day internal journal capability (Treasury → Operating)",
        "SWIFT MT103/202 + confirmations (MT910/950) OR ISO 20022 pacs/camt",
        "Named Treasury Operations mailbox + escalation officer",
        "Maker/checker digital access for authorized signatories",
    ]
    for i, req in enumerate(min_reqs, 1):
        story.append(Paragraph(f"{i}. {req}", styles["BulletText"]))

    # Confirmation
    story.append(Paragraph("5. CONFIRMATION REQUESTED", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "Please confirm receipt of this note and provide the following:",
            styles["KoreBodyText"],
        )
    )

    confirmations = [
        "Named Treasury Operations contact (not TBD)",
        "Named escalation officer contact (not TBD)",
        "Confirmation of classification flags (ledger_classification_confirmed, callable, internal_journal_enabled)",
    ]
    for c in confirmations:
        story.append(Paragraph(f"• {c}", styles["BulletText"]))

    add_signature_block(story, styles)
    add_footer(story, styles)

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


def generate_clarification_notice():
    """Generate Treasury Clarification Notice - Branded PDF."""
    filename = OUTPUT_DIR / "Treasury_Clarification_Notice_Branded.pdf"
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
    )
    styles = create_styles()
    story = []

    add_letterhead(story, styles, "TREASURY CLARIFICATION NOTICE")

    # Notice
    story.append(
        Paragraph("<b>IMPORTANT CLARIFICATION</b>", styles["SubSectionHeader"])
    )

    story.append(
        Paragraph(
            "This notice serves to clarify that the Treasury Genesis operational enablement process "
            "is NOT additive. We are NOT requesting:",
            styles["KoreBodyText"],
        )
    )

    not_requesting = [
        "New accounts or facilities",
        "Additional credit lines or overdraft facilities",
        "New banking relationships",
        "Changes to existing account structures",
    ]
    for item in not_requesting:
        story.append(Paragraph(f"• {item}", styles["BulletText"]))

    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("This process IS focused on:", styles["KoreBodyText"]))

    is_focused = [
        "Operational enablement of EXISTING treasury relationships",
        "Confirmation of correct classification of existing deposits",
        "Establishing minimum service requirements for treasury operations",
        "Ensuring proper visibility and callable status of treasury positions",
    ]
    for item in is_focused:
        story.append(Paragraph(f"• {item}", styles["BulletText"]))

    # Courtesy Deposits Section
    story.append(
        Paragraph("COURTESY DEPOSITS TO USABLE TREASURY", styles["SectionHeader"])
    )

    story.append(
        Paragraph(
            "Where courtesy deposits exist, the following process must be completed:",
            styles["KoreBodyText"],
        )
    )

    courtesy_steps = [
        "Identify GL/ALM classification of the deposit",
        "Confirm the deposit is NOT classified as memo/suspense",
        "Reclassify or journal to callable treasury deposit",
        "Confirm post-move status: callable + transferable + ops-visible",
    ]
    for i, step in enumerate(courtesy_steps, 1):
        story.append(Paragraph(f"{i}. {step}", styles["BulletText"]))

    # Classification Confirmation
    story.append(Paragraph("CLASSIFICATION CONFIRMATION", styles["SectionHeader"]))

    story.append(
        Paragraph(
            "The following classification flags must be confirmed as TRUE:",
            styles["KoreBodyText"],
        )
    )

    class_data = [
        ["Flag", "Required Value", "Description"],
        ["ledger_classification_confirmed", "TRUE", "Ledger classification verified"],
        ["callable", "TRUE", "Intra-day callable status confirmed"],
        ["internal_journal_enabled", "TRUE", "Same-day internal journal enabled"],
    ]
    class_table = Table(class_data, colWidths=[2.5 * inch, 1.5 * inch, 2 * inch])
    class_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0563C1")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(class_table)

    add_signature_block(story, styles)
    add_footer(story, styles)

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


def generate_handbook():
    """Generate Treasury Genesis Pre-Genesis Handbook - Branded PDF."""
    filename = OUTPUT_DIR / "Treasury_Genesis_PreGenesis_Handbook_Branded.pdf"
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
    )
    styles = create_styles()
    story = []

    add_letterhead(story, styles, "TREASURY GENESIS & PRE-GENESIS HANDBOOK")

    # Introduction
    story.append(Paragraph("INTRODUCTION", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "This handbook provides comprehensive guidance for the Treasury Genesis operational "
            "enablement process. It covers both Pre-Genesis (validation) and Genesis (execution) "
            "phases, ensuring proper classification, operational readiness, and compliance with "
            "minimum service requirements.",
            styles["KoreBodyText"],
        )
    )

    # Phase 1: Pre-Genesis
    story.append(Paragraph("PHASE 1: PRE-GENESIS", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "The Pre-Genesis phase validates that all requirements are met before proceeding to "
            "Genesis execution. No money movement occurs during this phase.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("Pre-Genesis Checklist:", styles["SubSectionHeader"]))
    pregenesis_checks = [
        "Classification flags confirmed (ledger_classification_confirmed=true)",
        "Callable status confirmed (callable=true)",
        "Internal journal enabled (internal_journal_enabled=true)",
        "Named Treasury Operations contact provided (not TBD)",
        "Named escalation officer contact provided (not TBD)",
        "LICK signature validation passed",
    ]
    for check in pregenesis_checks:
        story.append(Paragraph(f"☐ {check}", styles["BulletText"]))

    # Phase 2: Genesis
    story.append(Paragraph("PHASE 2: GENESIS", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "The Genesis phase executes controlled test actions to validate operational readiness. "
            "This includes test journal requests and settlement test requests via Azure Service Bus.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("Genesis Test Actions:", styles["SubSectionHeader"]))
    genesis_actions = [
        "TreasuryJournalRequest message to treasury-journals queue",
        "SettlementTestRequest message to treasury-settlement-tests queue",
        "Await confirmations via treasury-confirmations queue or HTTP callbacks",
        "Mark status as GENESIS_COMPLETE upon successful completion",
    ]
    for action in genesis_actions:
        story.append(Paragraph(f"• {action}", styles["BulletText"]))

    # Minimum Go-Live Requirements
    story.append(PageBreak())
    add_letterhead(story, styles, "")

    story.append(Paragraph("MINIMUM GO-LIVE REQUIREMENTS", styles["SectionHeader"]))

    min_req_data = [
        ["Requirement", "Description"],
        [
            "Treasury Visibility",
            "On-balance-sheet treasury visibility to Treasury Operations",
        ],
        ["Callable Status", "Intra-day callable without prior notice"],
        ["Internal Journal", "Same-day internal journal (Treasury → Operating)"],
        ["SWIFT/ISO 20022", "MT103/202 + confirmations (MT910/950) OR pacs/camt"],
        ["Named Contacts", "Treasury Operations mailbox + escalation officer"],
        ["Digital Access", "Maker/checker digital access for authorized signatories"],
    ]
    min_req_table = Table(min_req_data, colWidths=[2 * inch, 4 * inch])
    min_req_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0563C1")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(min_req_table)

    # Best-Case Requirements
    story.append(Paragraph("BEST-CASE REQUIREMENTS", styles["SectionHeader"]))

    best_req_data = [
        ["Requirement", "Description"],
        ["ISO 20022 Full", "Full ISO 20022 support for all message types"],
        ["UETR Tracking", "Real-time UETR tracking and amendments"],
        ["API Integration", "Host-to-host/API integration capability"],
        ["SSI", "Standing Settlement Instructions configured"],
        ["Mirror View", "Mirror/read-only visibility view for monitoring"],
        ["Treasury Cards", "Treasury-funded cards for operating spend"],
    ]
    best_req_table = Table(best_req_data, colWidths=[2 * inch, 4 * inch])
    best_req_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3d91")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(best_req_table)

    # Status Codes
    story.append(Paragraph("STATUS CODES", styles["SectionHeader"]))

    status_data = [
        ["Status", "Description", "Action Required"],
        [
            "PRE-GENESIS",
            "Pre-Genesis checks passed",
            "Proceed to Genesis if mode=genesis",
        ],
        [
            "GENESIS_COMPLETE",
            "Genesis tests completed successfully",
            "Treasury relationship enabled",
        ],
        [
            "BLOCKED",
            "Validation failed",
            "Review reason codes and required bank actions",
        ],
    ]
    status_table = Table(status_data, colWidths=[1.5 * inch, 2.5 * inch, 2 * inch])
    status_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0563C1")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(status_table)

    add_signature_block(story, styles)
    add_footer(story, styles)

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


def generate_operator_runbook():
    """Generate Operator Runbook 1-pager - Branded PDF."""
    filename = OUTPUT_DIR / "Operator_Runbook_1pager.pdf"
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=0.4 * inch,
        bottomMargin=0.4 * inch,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
    )
    styles = create_styles()
    story = []

    add_letterhead(story, styles, "OPERATOR RUNBOOK - TREASURY GENESIS")

    # Quick Reference Table
    story.append(Paragraph("QUICK REFERENCE", styles["SubSectionHeader"]))

    quick_ref = [
        ["Item", "Details"],
        ["Endpoint", "/treasury/genesis/enforce"],
        ["Modes", "pre-genesis, genesis"],
        ["LICK Auth", "Required (x-lick-ts, x-lick-sig headers)"],
        ["Key Vault", "koreconfigsa"],
        ["Service Bus", "korenet namespace"],
    ]
    quick_table = Table(quick_ref, colWidths=[1.5 * inch, 4.5 * inch])
    quick_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0563C1")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(quick_table)

    # What to Send to RM
    story.append(Paragraph("1. WHAT TO SEND TO RM", styles["SubSectionHeader"]))
    rm_items = [
        "Treasury_RM_Note_Branded.pdf",
        "Treasury_Clarification_Notice_Branded.pdf",
        "Request for named contacts (ops + escalation)",
    ]
    for item in rm_items:
        story.append(Paragraph(f"• {item}", styles["BulletText"]))

    # What to Send to Treasury Ops
    story.append(
        Paragraph("2. WHAT TO SEND TO TREASURY OPS", styles["SubSectionHeader"])
    )
    ops_items = [
        "Treasury_Genesis_PreGenesis_Handbook_Branded.pdf",
        "Classification confirmation request",
        "Minimum go-live requirements checklist",
    ]
    for item in ops_items:
        story.append(Paragraph(f"• {item}", styles["BulletText"]))

    # Pre-Genesis Gate
    story.append(Paragraph("3. PRE-GENESIS GATE", styles["SubSectionHeader"]))
    pregenesis_items = [
        "Verify: ledger_classification_confirmed = true",
        "Verify: callable = true",
        "Verify: internal_journal_enabled = true",
        "Verify: ops_contact != TBD (named contact required)",
        "Verify: escalation_contact != TBD (named contact required)",
    ]
    for item in pregenesis_items:
        story.append(Paragraph(f"☐ {item}", styles["BulletText"]))

    # Genesis Test Steps
    story.append(Paragraph("4. GENESIS TEST STEPS", styles["SubSectionHeader"]))
    genesis_steps = [
        "Submit request with mode=genesis and testAmount",
        "Monitor treasury-journals queue for TreasuryJournalRequest",
        "Monitor treasury-settlement-tests queue for SettlementTestRequest",
        "Await confirmations (30s timeout)",
        "Verify GENESIS_COMPLETE status in response",
    ]
    for i, step in enumerate(genesis_steps, 1):
        story.append(Paragraph(f"{i}. {step}", styles["BulletText"]))

    # Evidence to Capture
    story.append(Paragraph("5. EVIDENCE TO CAPTURE", styles["SubSectionHeader"]))
    evidence_items = [
        "MT910/camt confirmations from bank",
        "UETR for all test transactions",
        "Ops acknowledgement email/ticket",
        "KRPT event confirmation (TREASURY_GENESIS_ENFORCEMENT)",
        "Audit trail from KoreLedger",
    ]
    for item in evidence_items:
        story.append(Paragraph(f"• {item}", styles["BulletText"]))

    # Sample curl
    story.append(Paragraph("SAMPLE CURL (PRE-GENESIS)", styles["SubSectionHeader"]))
    curl_text = """curl -X POST https://api.korenet.cloud/treasury/genesis/enforce \\
  -H "Content-Type: application/json" \\
  -H "x-lick-ts: $(date +%s)" \\
  -H "x-lick-sig: <LICK_SIGNATURE>" \\
  -d '{"bank":"BANK_ID","treasuryRef":"on file","operatingRef":"on file",
       "settlementRef":"on file","currency":"ZAR","jurisdiction":"ZA",
       "mode":"pre-genesis","ledger_classification_confirmed":true,
       "callable":true,"internal_journal_enabled":true,
       "ops_contact":"treasury.ops@bank.com","escalation_contact":"escalation@bank.com"}'"""

    story.append(
        Paragraph(
            f"<font name='Courier' size='7'>{curl_text}</font>", styles["KoreBodyText"]
        )
    )

    add_footer(story, styles)

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


def generate_all_in_one():
    """Generate All-In-One combined document - Branded PDF."""
    filename = OUTPUT_DIR / "Treasury_AllInOne_Branded.pdf"
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
    )
    styles = create_styles()
    story = []

    # Cover page
    add_letterhead(story, styles, "")
    story.append(Spacer(1, 1 * inch))

    cover_style = ParagraphStyle(
        "CoverTitle",
        parent=styles["Heading1"],
        fontSize=28,
        textColor=colors.HexColor("#0563C1"),
        alignment=TA_CENTER,
        spaceAfter=24,
        fontName="Helvetica-Bold",
    )

    story.append(Paragraph("TREASURY GENESIS", cover_style))
    story.append(Paragraph("OPERATIONAL ENABLEMENT PACK", cover_style))
    story.append(Spacer(1, 0.5 * inch))
    story.append(
        Paragraph(
            "Comprehensive Documentation for Treasury Relationship Enablement",
            styles["Tagline"],
        )
    )
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph(f"Generated: {get_local_date()}", styles["DateStyle"]))
    story.append(Spacer(1, 1 * inch))

    # Table of Contents
    story.append(Paragraph("CONTENTS", styles["SectionHeader"]))
    toc_items = [
        "1. Treasury RM Note",
        "2. Treasury Clarification Notice",
        "3. Treasury Genesis & Pre-Genesis Handbook",
        "4. Operator Runbook",
    ]
    for item in toc_items:
        story.append(Paragraph(item, styles["KoreBodyText"]))

    add_footer(story, styles)

    # Section 1: RM Note
    story.append(PageBreak())
    add_letterhead(story, styles, "SECTION 1: TREASURY RM NOTE")

    story.append(
        Paragraph(
            "This note confirms the operational enablement of the EXISTING treasury relationship. "
            "This is NOT a request for new accounts, facilities, or credit lines.",
            styles["KoreBodyText"],
        )
    )

    story.append(Paragraph("Purpose:", styles["SubSectionHeader"]))
    purposes = [
        "Confirm classification of existing treasury deposits as callable, on-balance-sheet assets",
        "Establish operational visibility requirements for Treasury Operations",
        "Define minimum service requirements for treasury relationship enablement",
    ]
    for p in purposes:
        story.append(Paragraph(f"• {p}", styles["BulletText"]))

    story.append(Paragraph("Account References:", styles["SubSectionHeader"]))
    ref_data = [
        ["Primary Treasury", PRIMARY_TREASURY_ACCOUNT_REFERENCE],
        ["Operating Account", OPERATING_ACCOUNT_REFERENCE],
        ["Settlement Account", SETTLEMENT_ACCOUNT_REFERENCE],
    ]
    ref_table = Table(ref_data, colWidths=[2.5 * inch, 3 * inch])
    ref_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(ref_table)

    # Section 2: Clarification Notice
    story.append(PageBreak())
    add_letterhead(story, styles, "SECTION 2: CLARIFICATION NOTICE")

    story.append(
        Paragraph(
            "<b>This process is NOT additive. We are NOT requesting:</b>",
            styles["KoreBodyText"],
        )
    )
    not_items = [
        "New accounts",
        "New facilities",
        "Additional credit lines",
        "New banking relationships",
    ]
    for item in not_items:
        story.append(Paragraph(f"• {item}", styles["BulletText"]))

    story.append(
        Paragraph("<b>This process IS focused on:</b>", styles["KoreBodyText"])
    )
    is_items = [
        "Operational enablement of EXISTING relationships",
        "Correct classification confirmation",
        "Minimum service requirements",
    ]
    for item in is_items:
        story.append(Paragraph(f"• {item}", styles["BulletText"]))

    # Section 3: Handbook Summary
    story.append(PageBreak())
    add_letterhead(story, styles, "SECTION 3: GENESIS HANDBOOK SUMMARY")

    story.append(Paragraph("Minimum Go-Live Requirements:", styles["SubSectionHeader"]))
    min_reqs = [
        "On-balance-sheet treasury visibility",
        "Callable intra-day",
        "Same-day internal journal",
        "SWIFT MT103/202 + confirmations OR ISO 20022",
        "Named Treasury Ops contact + escalation officer",
        "Maker/checker digital access",
    ]
    for req in min_reqs:
        story.append(Paragraph(f"• {req}", styles["BulletText"]))

    story.append(Paragraph("Best-Case Requirements:", styles["SubSectionHeader"]))
    best_reqs = [
        "ISO 20022 full support",
        "UETR real-time tracking",
        "Host-to-host/API integration",
        "Standing Settlement Instructions",
        "Mirror/read-only visibility",
        "Treasury-funded cards",
    ]
    for req in best_reqs:
        story.append(Paragraph(f"• {req}", styles["BulletText"]))

    # Section 4: Runbook Summary
    story.append(PageBreak())
    add_letterhead(story, styles, "SECTION 4: OPERATOR RUNBOOK SUMMARY")

    story.append(Paragraph("Pre-Genesis Gate Checklist:", styles["SubSectionHeader"]))
    checks = [
        "ledger_classification_confirmed = true",
        "callable = true",
        "internal_journal_enabled = true",
        "ops_contact provided (not TBD)",
        "escalation_contact provided (not TBD)",
    ]
    for check in checks:
        story.append(Paragraph(f"☐ {check}", styles["BulletText"]))

    story.append(Paragraph("Evidence to Capture:", styles["SubSectionHeader"]))
    evidence = [
        "MT910/camt confirmations",
        "UETR references",
        "Ops acknowledgement",
        "KRPT event confirmation",
    ]
    for e in evidence:
        story.append(Paragraph(f"• {e}", styles["BulletText"]))

    add_signature_block(story, styles)
    add_footer(story, styles)

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


def convert_pdf_to_docx(pdf_path):
    """Convert PDF to DOCX using LibreOffice (best effort)."""
    docx_path = pdf_path.with_suffix(".docx")
    try:
        # Try using LibreOffice for conversion
        result = subprocess.run(
            [
                "libreoffice",
                "--headless",
                "--convert-to",
                "docx",
                "--outdir",
                str(pdf_path.parent),
                str(pdf_path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode == 0 and docx_path.exists():
            print(f"Converted: {docx_path}")
            return docx_path
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    # Fallback: create a simple text-based docx
    try:
        from docx import Document
        from docx.shared import Inches, Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = Document()

        # Add header
        header = doc.sections[0].header
        header_para = header.paragraphs[0]
        header_para.text = f"{ORG_DISPLAY_NAME} - {TAGLINE}"
        header_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Add title
        title = doc.add_heading(pdf_path.stem.replace("_", " "), 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Add date
        date_para = doc.add_paragraph(get_local_date())
        date_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT

        # Add companion notice
        doc.add_paragraph(
            "This document is a companion DOCX version of the PDF. "
            "Please refer to the PDF for the fully formatted version with letterhead branding."
        )

        # Add footer
        footer = doc.sections[0].footer
        footer_para = footer.paragraphs[0]
        footer_para.text = f"{ORG_EMAIL} | {ORG_WEBSITE} | {ORG_ADDRESS}"
        footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.save(str(docx_path))
        print(f"Created DOCX: {docx_path}")
        return docx_path
    except ImportError:
        print(
            f"Warning: python-docx not available, skipping DOCX creation for {pdf_path.name}"
        )
        return None


def create_zip_package():
    """Create ZIP package with all artifacts."""
    import zipfile

    zip_path = OUTPUT_DIR / "treasury_genesis_pack.zip"

    # Files to include
    files_to_include = [
        "Treasury_RM_Note_Branded.pdf",
        "Treasury_RM_Note_Branded.docx",
        "Treasury_Clarification_Notice_Branded.pdf",
        "Treasury_Clarification_Notice_Branded.docx",
        "Treasury_Genesis_PreGenesis_Handbook_Branded.pdf",
        "Treasury_Genesis_PreGenesis_Handbook_Branded.docx",
        "Treasury_AllInOne_Branded.pdf",
        "Treasury_AllInOne_Branded.docx",
        "Operator_Runbook_1pager.pdf",
        "Operator_Runbook_1pager.docx",
    ]

    # Also include Logic App and IaC files
    iac_files = [
        (
            "../../infra/logicapp/logicapp_treasury_genesis_enforcer.json",
            "logicapp/logicapp_treasury_genesis_enforcer.json",
        ),
        ("../../infra/logicapp/parameters.json", "logicapp/parameters.json"),
        ("../../infra/logicapp/README.md", "logicapp/README.md"),
        (
            "../../infra/bicep/logicapp_treasury_genesis_enforcer.bicep",
            "bicep/logicapp_treasury_genesis_enforcer.bicep",
        ),
        (
            "../../infra/terraform/logicapp_treasury_genesis_enforcer.tf",
            "terraform/logicapp_treasury_genesis_enforcer.tf",
        ),
    ]

    # Sentinel/KRPT files
    sentinel_files = [
        (
            "../../Sentinel.Core/Config/krpt/treasury_genesis_enforcement.yaml",
            "sentinel/treasury_genesis_enforcement.yaml",
        ),
        (
            "../../Sentinel.Core/Triggers/TreasuryGenesisEnforcementTrigger.cs",
            "sentinel/TreasuryGenesisEnforcementTrigger.cs",
        ),
        (
            "../../Sentinel.Core/Handlers/TreasuryGenesisEnforcementHandler.cs",
            "sentinel/TreasuryGenesisEnforcementHandler.cs",
        ),
    ]

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # Add PDF/DOCX files
        for filename in files_to_include:
            filepath = OUTPUT_DIR / filename
            if filepath.exists():
                zf.write(filepath, f"documents/{filename}")

        # Add IaC files
        for src, dst in iac_files:
            src_path = OUTPUT_DIR / src
            if src_path.exists():
                zf.write(src_path, dst)

        # Add Sentinel files
        for src, dst in sentinel_files:
            src_path = OUTPUT_DIR / src
            if src_path.exists():
                zf.write(src_path, dst)

    print(f"Created ZIP: {zip_path}")
    return zip_path


def main():
    """Main function to generate all Treasury Genesis documents."""
    print("=" * 60)
    print("Treasury Genesis Branded Letterhead PDF Pack Generator")
    print("=" * 60)
    print(f"Date: {get_local_date()}")
    print(f"Organization: {ORG_DISPLAY_NAME}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("=" * 60)

    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    # Generate all PDFs
    pdfs = []
    pdfs.append(generate_rm_note())
    pdfs.append(generate_clarification_notice())
    pdfs.append(generate_handbook())
    pdfs.append(generate_operator_runbook())
    pdfs.append(generate_all_in_one())

    # Convert PDFs to DOCX
    print("\n" + "=" * 60)
    print("Converting PDFs to DOCX...")
    print("=" * 60)
    for pdf in pdfs:
        convert_pdf_to_docx(Path(pdf))

    # Create ZIP package
    print("\n" + "=" * 60)
    print("Creating ZIP package...")
    print("=" * 60)
    create_zip_package()

    print("\n" + "=" * 60)
    print("Generation Complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
