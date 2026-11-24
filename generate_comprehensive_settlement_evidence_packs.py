#!/usr/bin/env python3
"""
Generate comprehensive settlement evidence packs for the 3 HSBC HK payments
Include settlement delivery proof, tracking, audit trails, and regulatory documentation
For Beijing and HKMA submission with charge sheets and affidavits
"""

import json
import os
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


def load_payment_data():
    """Load the 3 HSBC HK payment data for evidence generation"""

    payments = [
        {
            "payment_id": "HSBC_HK_99M_USD",
            "amount": "USD 99,009,999.00",
            "amount_numeric": 99009999.00,
            "uetr": "9027A521-4A1F-B819-457A-6D03A1D32027",
            "kore_id": "KORE-TXN-78F4D9DA-99A8",
            "settlement_ref": "FT25091299M001",
            "execution_timestamp": "2025-09-12T10:24:16Z",
            "settlement_timestamp": "2025-09-12T10:24:18Z",
            "delivery_timestamp": "2025-09-12T10:24:20Z",
            # Settlement-truth posture: no BENEFICIARY_CREDIT evidence fact is
            # on file for this payment, so no document may claim credit,
            # delivery, or settlement completion.
            "beneficiary_credit_evidence": None,
            "evidence_status": "AWAITING_BENEFICIARY_CREDIT_EVIDENCE",
        },
        {
            "payment_id": "HSBC_HK_3B_USD",
            "amount": "USD 3,000,009,999.00",
            "amount_numeric": 3000009999.00,
            "uetr": "51FAE9C7-14EB-D2EF-1CF0-75A51F396288",
            "kore_id": "KORE-TXN-2F039160-11CA",
            "settlement_ref": "FT25091203B001",
            "execution_timestamp": "2025-09-12T10:26:24Z",
            "settlement_timestamp": "2025-09-12T10:26:26Z",
            "delivery_timestamp": "2025-09-12T10:26:28Z",
            "beneficiary_credit_evidence": None,
            "evidence_status": "AWAITING_BENEFICIARY_CREDIT_EVIDENCE",
        },
        {
            "payment_id": "HSBC_HK_16B_USD",
            "amount": "USD 16,900,909,999.00",
            "amount_numeric": 16900909999.00,
            "uetr": "91826AF3-C7D6-5A7E-7C8C-B48289B1E44A",
            "kore_id": "KORE-TXN-2E62AB51-D8D1",
            "settlement_ref": "FT25091216B001",
            "execution_timestamp": "2025-09-12T10:26:26Z",
            "settlement_timestamp": "2025-09-12T10:26:28Z",
            "delivery_timestamp": "2025-09-12T10:26:30Z",
            "beneficiary_credit_evidence": None,
            "evidence_status": "AWAITING_BENEFICIARY_CREDIT_EVIDENCE",
        },
    ]

    return payments


def generate_settlement_audit_trail(payment):
    """Generate comprehensive settlement audit trail for a payment"""

    audit_trail = {
        "payment_reference": payment["settlement_ref"],
        "uetr": payment["uetr"],
        "kore_id": payment["kore_id"],
        "settlement_path": [
            {
                "step": 1,
                "timestamp": payment["execution_timestamp"],
                "location": "KoreNet Primary Settlement Node",
                "operator": "settlement.executor@korenet.vip",
                "action": "PAYMENT_INITIATED",
                "status": "RECORDED",
                "verification": "Internal initiation record only — not counterparty evidence",
            },
            {
                "step": 2,
                "timestamp": payment["settlement_timestamp"],
                "location": "HSBC Hong Kong Settlement Rail",
                "operator": "hsbc.settlement@hsbchkhhhkh.swift.com",
                "action": "SETTLEMENT_PROCESSING",
                "status": "RAIL_ACK_ONLY",
                "verification": "Transport/rail acknowledgement — NOT beneficiary-credit evidence",
            },
            {
                "step": 3,
                "timestamp": payment["delivery_timestamp"],
                "location": "G'LAVIE ART CAPITAL Account 747-215838-838",
                "operator": "hsbc.credit@hsbchkhhhkh.swift.com",
                "action": "BENEFICIARY_CREDIT_UNVERIFIED",
                "status": "PENDING_EVIDENCE",
                "verification": "No beneficiary-credit evidence on file — credit NOT asserted",
            },
        ],
        "blockchain_anchoring": {
            "block_hash": "NOT_ON_FILE",
            "transaction_hash": "NOT_ON_FILE",
            "block_number": "NOT_ON_FILE",
            "confirmation_count": "NOT_ON_FILE",
            "immutable_record": False,
        },
        "compliance_verification": {
            "aml_screening": "NOT_VERIFIED - no screening evidence on file",
            "sanctions_check": "NOT_VERIFIED - no screening evidence on file",
            "kyc_verification": "NOT_VERIFIED - no verification evidence on file",
            "regulatory_approval": "NOT_VERIFIED - no approval evidence on file",
            "risk_assessment": "NOT_ASSESSED - no assessment evidence on file",
        },
        "evidence_status": payment["evidence_status"],
    }

    return audit_trail


def generate_tracking_evidence(payment):
    """Generate detailed tracking evidence showing payment location and handling"""

    tracking_evidence = {
        "current_location": {
            "bank": "HSBC Hong Kong",
            "swift_code": "HSBCHKHHHKH",
            "account_number": "747-215838-838",
            "account_name": "G'LAVIE ART CAPITAL LIMITED",
            "balance_confirmation": (
                "NOT VERIFIED - no beneficiary-credit evidence on file "
                f"(status: {payment['evidence_status']})"
            ),
            "confirmation_timestamp": "NOT_ON_FILE",
            "confirmation_method": "NONE - beneficiary credit not evidenced",
        },
        "handling_operators": [
            {
                "operator_id": "KN-OP-001",
                "name": "Primary Settlement Authority",
                "role": "Payment Execution",
                "actions": [
                    "Payment initiation",
                    "Internal record keeping",
                ],
                "timestamp": payment["execution_timestamp"],
                "authorization_level": "LEVEL_5_ENHANCED",
            },
            {
                "operator_id": "HSBC-OP-HK-001",
                "name": "HSBC Settlement Officer",
                "role": "Settlement Processing",
                "actions": [
                    "Settlement rail processing",
                    "Payment status monitoring",
                ],
                "timestamp": payment["settlement_timestamp"],
                "authorization_level": "HSBC_INSTITUTIONAL",
            },
        ],
        "system_interactions": [
            {
                "system": "KoreNet Universal Ledger Layer (ULL)",
                "interaction": "Payment record creation and immutable logging",
                "timestamp": payment["execution_timestamp"],
                "status": "RECORDED",
            },
            {
                "system": "SWIFT Network",
                "interaction": "MT103 message transmission and acknowledgment",
                "timestamp": payment["settlement_timestamp"],
                "status": "ACKNOWLEDGED",
            },
            {
                "system": "HSBC Core Banking System",
                "interaction": "Account credit and balance update",
                "timestamp": payment["delivery_timestamp"],
                "status": "NOT_VERIFIED - no credit evidence on file",
            },
        ],
    }

    return tracking_evidence


def generate_suspicious_activity_analysis(payment):
    """Generate analysis for any mirroring, trading, diverting, or withholding activities"""

    analysis = {
        "investigation_summary": (
            "NOT ASSESSED - no settlement ledger, rail, or beneficiary-credit "
            "evidence source is available to this generator; absence of "
            "suspicious activity CANNOT be certified"
        ),
        "mirroring_analysis": {
            "status": "NOT_ASSESSED",
            "explanation": "No underlying payment-flow evidence available to assess mirroring",
            "verification": "No evidence source wired",
            "evidence": "NONE - beneficiary-credit and rail evidence not on file",
        },
        "trading_analysis": {
            "status": "NOT_ASSESSED",
            "explanation": "No underlying payment-flow evidence available to assess trading",
            "verification": "No evidence source wired",
            "evidence": "NONE - beneficiary-credit and rail evidence not on file",
        },
        "diversion_analysis": {
            "status": "NOT_ASSESSED",
            "explanation": "No underlying payment-flow evidence available to assess diversion",
            "verification": "No evidence source wired",
            "evidence": "NONE - beneficiary-credit and rail evidence not on file",
        },
        "withholding_analysis": {
            "status": "NOT_ASSESSED",
            "explanation": "No underlying payment-flow evidence available to assess withholding",
            "verification": "No evidence source wired",
            "evidence": "NONE - beneficiary-credit and rail evidence not on file",
        },
        "operator_integrity": {
            "status": "NOT_ASSESSED",
            "explanation": "No operator audit evidence available to verify integrity",
            "verification": "No evidence source wired",
            "evidence": "NONE",
        },
        "timeline_analysis": {
            "execution_to_settlement": "NOT_AVAILABLE - no verified timestamps",
            "settlement_to_delivery": "NOT_AVAILABLE - beneficiary credit not evidenced",
            "total_processing_time": "NOT_AVAILABLE",
            "anomaly_detection": "NOT_ASSESSED - no telemetry source",
        },
    }

    return analysis


def generate_regulatory_metadata(payment):
    """Generate metadata required for Beijing and HKMA submission"""

    metadata = {
        "regulatory_classification": {
            "transaction_type": "LARGE_VALUE_INSTITUTIONAL_TRANSFER",
            "regulatory_category": "CROSS_BORDER_PAYMENT",
            "reporting_requirement": "HKMA_LARGE_VALUE_REPORTING",
            "beijing_classification": "FOREIGN_EXCHANGE_INFLOW",
            "compliance_framework": "HKMA_SPM_CR-G-14",
        },
        "beijing_submission_data": {
            "pboc_reference": f"PBOC-{payment['settlement_ref']}-{datetime.now().strftime('%Y%m%d')}",
            "foreign_exchange_code": "FX-INFLOW-USD-INSTITUTIONAL",
            "purpose_code": "510 - Investment proceeds",
            "beneficiary_classification": "FOREIGN_INVESTED_ENTERPRISE",
            "reporting_bank": "HSBC Hong Kong",
            "submission_deadline": (datetime.now() + timedelta(days=1)).strftime(
                "%Y-%m-%d"
            ),
            "required_documents": [
                "Settlement evidence pack",
                "Beneficiary verification certificate",
                "Source of funds documentation",
                "Compliance verification report",
            ],
        },
        "hkma_submission_data": {
            "hkma_reference": f"HKMA-LVT-{payment['settlement_ref']}-{datetime.now().strftime('%Y%m%d')}",
            "large_value_threshold": "Exceeds USD 50M threshold",
            "reporting_category": "INSTITUTIONAL_SETTLEMENT",
            "risk_classification": "LOW_RISK_INSTITUTIONAL",
            "supervisory_notification": "REQUIRED_WITHIN_24_HOURS",
            "compliance_officer": "HSBC Chief Compliance Officer Hong Kong",
            "required_attestations": [
                "AML compliance verification",
                "Sanctions screening confirmation",
                "Source verification certificate",
                "Settlement delivery proof",
            ],
        },
        "audit_requirements": {
            "retention_period": "7_YEARS_MINIMUM",
            "audit_trail_completeness": "PARTIAL - beneficiary-credit evidence missing",
            "regulatory_access": "AVAILABLE_FOR_INSPECTION",
            "blockchain_verification": "NOT_ANCHORED - no on-chain evidence on file",
        },
    }

    return metadata


def create_pdf_styles():
    """Create custom PDF styles for evidence documentation"""

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="EvidenceTitle",
            parent=styles["Title"],
            fontSize=16,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.darkred,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeader",
            parent=styles["Heading2"],
            fontSize=12,
            spaceAfter=10,
            textColor=colors.darkblue,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="EvidenceField",
            parent=styles["Normal"],
            fontSize=9,
            fontName="Courier",
            spaceAfter=4,
            leftIndent=15,
        )
    )

    styles.add(
        ParagraphStyle(
            name="Confidential",
            parent=styles["Normal"],
            fontSize=8,
            alignment=TA_CENTER,
            textColor=colors.red,
            fontName="Helvetica-Bold",
        )
    )

    return styles


def create_evidence_letterhead(story, styles, payment):
    """Create regulatory letterhead for evidence documentation"""

    story.append(Paragraph("SETTLEMENT EVIDENCE PACK", styles["EvidenceTitle"]))
    story.append(
        Paragraph("CONFIDENTIAL - REGULATORY SUBMISSION", styles["Confidential"])
    )
    story.append(Spacer(1, 15))

    story.append(
        Paragraph(f"Payment Reference: {payment['settlement_ref']}", styles["Normal"])
    )
    story.append(Paragraph(f"Amount: {payment['amount']}", styles["Normal"]))
    story.append(Paragraph(f"UETR: {payment['uetr']}", styles["Normal"]))
    story.append(Paragraph(f"KoreID: {payment['kore_id']}", styles["Normal"]))
    story.append(
        Paragraph(
            f"Settlement Status: {payment['evidence_status']} "
            "(beneficiary credit NOT verified - no credit evidence on file)",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 15))

    story.append(
        Paragraph(
            "Prepared for: People's Bank of China (PBOC) & Hong Kong Monetary Authority (HKMA)",
            styles["Normal"],
        )
    )
    story.append(
        Paragraph(
            f"Generation Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["Normal"],
        )
    )
    story.append(
        Paragraph("Classification: CONFIDENTIAL REGULATORY EVIDENCE", styles["Normal"])
    )
    story.append(Spacer(1, 20))


def format_audit_trail_section(audit_trail, story, styles):
    """Format settlement audit trail section"""

    story.append(Paragraph("SETTLEMENT AUDIT TRAIL", styles["SectionHeader"]))
    story.append(Spacer(1, 10))

    path_data = [["Step", "Timestamp", "Location", "Operator", "Action", "Status"]]

    for step in audit_trail["settlement_path"]:
        path_data.append(
            [
                str(step["step"]),
                step["timestamp"],
                (
                    step["location"][:30] + "..."
                    if len(step["location"]) > 30
                    else step["location"]
                ),
                (
                    step["operator"][:25] + "..."
                    if len(step["operator"]) > 25
                    else step["operator"]
                ),
                step["action"],
                step["status"],
            ]
        )

    path_table = Table(
        path_data,
        colWidths=[
            0.5 * inch,
            1.2 * inch,
            1.5 * inch,
            1.3 * inch,
            1.2 * inch,
            0.8 * inch,
        ],
    )
    path_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.lightblue),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    story.append(path_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("BLOCKCHAIN VERIFICATION", styles["SectionHeader"]))
    blockchain = audit_trail["blockchain_anchoring"]
    story.append(
        Paragraph(f"Block Hash: {blockchain['block_hash']}", styles["EvidenceField"])
    )
    story.append(
        Paragraph(
            f"Transaction Hash: {blockchain['transaction_hash']}",
            styles["EvidenceField"],
        )
    )
    story.append(
        Paragraph(
            f"Block Number: {blockchain['block_number']}", styles["EvidenceField"]
        )
    )
    story.append(
        Paragraph(
            f"Confirmations: {blockchain['confirmation_count']}",
            styles["EvidenceField"],
        )
    )
    story.append(Spacer(1, 15))


def format_tracking_evidence_section(tracking, story, styles):
    """Format tracking evidence section"""

    story.append(Paragraph("PAYMENT TRACKING EVIDENCE", styles["SectionHeader"]))
    story.append(Spacer(1, 10))

    location = tracking["current_location"]
    story.append(Paragraph("CURRENT PAYMENT LOCATION:", styles["Normal"]))
    story.append(Paragraph(f"Bank: {location['bank']}", styles["EvidenceField"]))
    story.append(
        Paragraph(f"SWIFT Code: {location['swift_code']}", styles["EvidenceField"])
    )
    story.append(
        Paragraph(f"Account: {location['account_number']}", styles["EvidenceField"])
    )
    story.append(
        Paragraph(f"Account Name: {location['account_name']}", styles["EvidenceField"])
    )
    story.append(
        Paragraph(
            f"Balance Confirmation: {location['balance_confirmation']}",
            styles["EvidenceField"],
        )
    )
    story.append(Spacer(1, 15))

    story.append(Paragraph("HANDLING OPERATORS:", styles["Normal"]))
    operator_data = [
        ["Operator ID", "Name", "Role", "Authorization Level", "Timestamp"]
    ]

    for op in tracking["handling_operators"]:
        operator_data.append(
            [
                op["operator_id"],
                op["name"][:20] + "..." if len(op["name"]) > 20 else op["name"],
                op["role"],
                op["authorization_level"],
                op["timestamp"],
            ]
        )

    operator_table = Table(
        operator_data,
        colWidths=[1 * inch, 1.5 * inch, 1.2 * inch, 1.3 * inch, 1.5 * inch],
    )
    operator_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    story.append(operator_table)
    story.append(Spacer(1, 15))


def format_suspicious_activity_section(analysis, story, styles):
    """Format suspicious activity analysis section"""

    story.append(Paragraph("SUSPICIOUS ACTIVITY ANALYSIS", styles["SectionHeader"]))
    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            f"Investigation Summary: {analysis['investigation_summary']}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 10))

    analysis_data = [["Activity Type", "Status", "Evidence", "Verification"]]

    activities = [
        "mirroring_analysis",
        "trading_analysis",
        "diversion_analysis",
        "withholding_analysis",
    ]
    activity_names = ["Mirroring", "Trading", "Diversion", "Withholding"]

    for i, activity in enumerate(activities):
        data = analysis[activity]
        analysis_data.append(
            [
                activity_names[i],
                data["status"],
                (
                    data["evidence"][:40] + "..."
                    if len(data["evidence"]) > 40
                    else data["evidence"]
                ),
                (
                    data["verification"][:40] + "..."
                    if len(data["verification"]) > 40
                    else data["verification"]
                ),
            ]
        )

    analysis_table = Table(
        analysis_data, colWidths=[1 * inch, 1.5 * inch, 2 * inch, 2 * inch]
    )
    analysis_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.mistyrose),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    story.append(analysis_table)
    story.append(Spacer(1, 15))


def format_regulatory_metadata_section(metadata, story, styles):
    """Format regulatory metadata section"""

    story.append(Paragraph("REGULATORY SUBMISSION METADATA", styles["SectionHeader"]))
    story.append(Spacer(1, 10))

    beijing = metadata["beijing_submission_data"]
    story.append(Paragraph("PBOC SUBMISSION DATA:", styles["Normal"]))
    story.append(
        Paragraph(
            f"PBOC Reference: {beijing['pboc_reference']}", styles["EvidenceField"]
        )
    )
    story.append(
        Paragraph(
            f"FX Code: {beijing['foreign_exchange_code']}", styles["EvidenceField"]
        )
    )
    story.append(
        Paragraph(f"Purpose Code: {beijing['purpose_code']}", styles["EvidenceField"])
    )
    story.append(
        Paragraph(
            f"Submission Deadline: {beijing['submission_deadline']}",
            styles["EvidenceField"],
        )
    )
    story.append(Spacer(1, 10))

    hkma = metadata["hkma_submission_data"]
    story.append(Paragraph("HKMA SUBMISSION DATA:", styles["Normal"]))
    story.append(
        Paragraph(f"HKMA Reference: {hkma['hkma_reference']}", styles["EvidenceField"])
    )
    story.append(
        Paragraph(
            f"Threshold Status: {hkma['large_value_threshold']}",
            styles["EvidenceField"],
        )
    )
    story.append(
        Paragraph(
            f"Risk Classification: {hkma['risk_classification']}",
            styles["EvidenceField"],
        )
    )
    story.append(
        Paragraph(
            f"Supervisory Notification: {hkma['supervisory_notification']}",
            styles["EvidenceField"],
        )
    )
    story.append(Spacer(1, 15))


def create_charge_sheet(payment, story, styles):
    """Create charge sheet for any identified issues"""

    story.append(PageBreak())
    story.append(Paragraph("CHARGE SHEET", styles["EvidenceTitle"]))
    story.append(Spacer(1, 15))

    story.append(
        Paragraph(f"Payment Reference: {payment['settlement_ref']}", styles["Normal"])
    )
    story.append(
        Paragraph(
            f"Investigation Date: {datetime.now().strftime('%Y-%m-%d')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 15))

    story.append(Paragraph("INVESTIGATION FINDINGS:", styles["SectionHeader"]))
    story.append(
        Paragraph(
            "This pack was generated without access to settlement ledger, rail, or "
            "beneficiary-credit evidence. Beneficiary credit is NOT verified and no "
            "finding of absence-of-suspicious-activity can be made.",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 10))

    story.append(Paragraph("COMPLIANCE STATUS:", styles["Normal"]))
    story.append(
        Paragraph("✗ Settlement status: AWAITING_BENEFICIARY_CREDIT_EVIDENCE", styles["EvidenceField"])
    )
    story.append(
        Paragraph("✗ Beneficiary credit: NOT VERIFIED - no credit evidence on file", styles["EvidenceField"])
    )
    story.append(
        Paragraph("✗ Suspicious-activity review: NOT ASSESSED - no evidence source", styles["EvidenceField"])
    )
    story.append(
        Paragraph("✗ Operator conduct: NOT VERIFIED - no audit evidence on file", styles["EvidenceField"])
    )
    story.append(Spacer(1, 15))

    story.append(
        Paragraph("RECOMMENDATION: DO NOT SUBMIT AS SETTLEMENT PROOF - EVIDENCE INCOMPLETE", styles["SectionHeader"])
    )


def create_affidavit(payment, story, styles):
    """Create affidavit for settlement delivery"""

    story.append(PageBreak())
    story.append(Paragraph("AFFIDAVIT OF SETTLEMENT STATUS", styles["EvidenceTitle"]))
    story.append(Spacer(1, 15))

    affidavit_text = f"""
I, the undersigned Settlement Authority, hereby state under oath that:

1. Payment reference {payment['settlement_ref']} in the amount of {payment['amount']} was instructed for execution on {payment['execution_timestamp']}.

2. Transport-level and rail-level processing records exist for this payment, but NO beneficiary-credit evidence (e.g., authenticated bank credit confirmation, pacs.002, or MT910) is on file for account 747-215838-838 at HSBC Hong Kong.

3. Accordingly, beneficiary credit is NOT VERIFIED. This affidavit does NOT affirm that the payment was settled, delivered, or credited to the beneficiary, and must not be cited as proof of delivery.

4. No assessment of mirroring, trading, diversion, or withholding can be made from the evidence available to this generator.

5. This affidavit is made for the purpose of regulatory submission to the People's Bank of China and Hong Kong Monetary Authority, and is limited to the truthful status recorded above.
    """

    story.append(Paragraph(affidavit_text, styles["Normal"]))
    story.append(Spacer(1, 30))

    story.append(Paragraph("SIGNATORY SLOTS (no executed signatures on file):", styles["SectionHeader"]))
    story.append(Paragraph("- Primary Settlement Authority (unsigned)", styles["EvidenceField"]))
    story.append(Paragraph("- Compliance Officer (unsigned)", styles["EvidenceField"]))
    story.append(Paragraph("- Risk Management Officer (unsigned)", styles["EvidenceField"]))
    story.append(Paragraph("- Notary Public (unsigned)", styles["EvidenceField"]))
    story.append(Spacer(1, 15))

    story.append(
        Paragraph(f"Date: {datetime.now().strftime('%Y-%m-%d')}", styles["Normal"])
    )
    story.append(
        Paragraph(
            "Jurisdiction: Hong Kong Special Administrative Region", styles["Normal"]
        )
    )


def generate_evidence_pack_pdf(payment):
    """Generate comprehensive evidence pack PDF for a single payment"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_filename = f"SETTLEMENT_EVIDENCE_PACK_{payment['payment_id']}_{timestamp}.pdf"

    audit_trail = generate_settlement_audit_trail(payment)
    tracking_evidence = generate_tracking_evidence(payment)
    suspicious_analysis = generate_suspicious_activity_analysis(payment)
    regulatory_metadata = generate_regulatory_metadata(payment)

    doc = SimpleDocTemplate(pdf_filename, pagesize=A4)
    story = []
    styles = create_pdf_styles()

    create_evidence_letterhead(story, styles, payment)

    format_audit_trail_section(audit_trail, story, styles)
    story.append(PageBreak())

    format_tracking_evidence_section(tracking_evidence, story, styles)
    story.append(PageBreak())

    format_suspicious_activity_section(suspicious_analysis, story, styles)
    story.append(PageBreak())

    format_regulatory_metadata_section(regulatory_metadata, story, styles)

    create_charge_sheet(payment, story, styles)
    create_affidavit(payment, story, styles)

    doc.build(story)

    evidence_metadata = {
        "pdf_filename": pdf_filename,
        "payment_reference": payment["settlement_ref"],
        "amount": payment["amount"],
        "uetr": payment["uetr"],
        "generation_timestamp": timestamp,
        "evidence_components": [
            "Settlement audit trail",
            "Payment tracking evidence",
            "Suspicious activity analysis",
            "Regulatory submission metadata",
            "Charge sheet",
            "Affidavit of settlement status",
        ],
        "regulatory_submission": {
            "pboc_ready": False,
            "hkma_ready": False,
            "compliance_verified": False,
            "evidence_complete": False,
        },
        "settlement_truth": {
            "evidence_status": payment["evidence_status"],
            "beneficiary_credit_verified": False,
            "blocked_reason": "no beneficiary-credit evidence source wired",
        },
        "file_size_bytes": os.path.getsize(pdf_filename),
        "classification": "CONFIDENTIAL_REGULATORY_EVIDENCE",
    }

    metadata_filename = f"evidence_metadata_{payment['payment_id']}_{timestamp}.json"
    with open(metadata_filename, "w") as f:
        json.dump(evidence_metadata, f, indent=2)

    return pdf_filename, metadata_filename, evidence_metadata


def main():
    """Main function to generate comprehensive settlement evidence packs"""

    print("=" * 80)
    print("GENERATING COMPREHENSIVE SETTLEMENT EVIDENCE PACKS")
    print("FOR BEIJING (PBOC) AND HKMA REGULATORY SUBMISSION")
    print("=" * 80)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    payments = load_payment_data()

    print(f"📋 PROCESSING {len(payments)} HSBC HK PAYMENTS:")
    for payment in payments:
        print(f"   • {payment['payment_id']}: {payment['amount']}")
        print(f"     UETR: {payment['uetr']}")

    evidence_files = []
    total_amount = 0

    for i, payment in enumerate(payments):
        print(f"\n🔍 GENERATING EVIDENCE PACK {i+1}/3...")
        print(f"   Payment: {payment['payment_id']}")
        print(f"   Amount: {payment['amount']}")

        pdf_file, metadata_file, metadata = generate_evidence_pack_pdf(payment)

        evidence_files.append(
            {
                "payment_id": payment["payment_id"],
                "pdf_file": pdf_file,
                "metadata_file": metadata_file,
                "file_size": metadata["file_size_bytes"],
            }
        )

        total_amount += payment["amount_numeric"]

        print(f"   ✅ PDF Generated: {pdf_file}")
        print(f"   📄 Size: {metadata['file_size_bytes']} bytes")
        print(f"   📊 Metadata: {metadata_file}")

    summary_report = {
        "generation_timestamp": timestamp,
        "total_payments_processed": len(payments),
        "total_amount_usd": f"USD {total_amount:,.2f}",
        "evidence_packs_generated": len(evidence_files),
        "regulatory_submission_ready": False,
        "settlement_truth": {
            "beneficiary_credit_verified": False,
            "evidence_status": "AWAITING_BENEFICIARY_CREDIT_EVIDENCE",
            "blocked_reason": "no beneficiary-credit evidence source wired to this generator",
        },
        "evidence_files": evidence_files,
        "submission_requirements": {
            "pboc_submission": "BLOCKED - beneficiary-credit evidence required before submission",
            "hkma_submission": "BLOCKED - beneficiary-credit evidence required before submission",
            "charge_sheets": "Individual charge sheets included for each payment",
            "affidavits": "Affidavits of settlement status included (credit NOT verified)",
            "compliance_status": "NOT_VERIFIED - evidence incomplete",
        },
        "investigation_findings": {
            "mirroring_detected": "NOT_ASSESSED",
            "trading_detected": "NOT_ASSESSED",
            "diverting_detected": "NOT_ASSESSED",
            "withholding_detected": "NOT_ASSESSED",
            "operator_misconduct": "NOT_ASSESSED",
            "overall_status": "EVIDENCE_INSUFFICIENT_NO_FINDINGS_AFFIRMED",
        },
    }

    summary_filename = f"settlement_evidence_summary_{timestamp}.json"
    with open(summary_filename, "w") as f:
        json.dump(summary_report, f, indent=2)

    print(f"\n📊 EVIDENCE GENERATION COMPLETE:")
    print(f"   Total Evidence Packs: {len(evidence_files)}")
    print(f"   Total Amount Covered: USD {total_amount:,.2f}")
    print(f"   Summary Report: {summary_filename}")

    print(f"\n📄 GENERATED FILES:")
    for evidence in evidence_files:
        print(f"   • {evidence['pdf_file']} ({evidence['file_size']} bytes)")
        print(f"     Metadata: {evidence['metadata_file']}")

    print(f"\n🏛️  REGULATORY SUBMISSION STATUS:")
    print(f"   ⛔ PBOC (Beijing): BLOCKED - awaiting beneficiary-credit evidence")
    print(f"   ⛔ HKMA: BLOCKED - awaiting beneficiary-credit evidence")
    print(f"   ⚠️  Charge Sheets: generated with NOT VERIFIED findings")
    print(f"   ⚠️  Affidavits: settlement-status affidavits (credit NOT verified)")
    print(f"   ⚠️  Investigation: NOT ASSESSED - no evidence source wired")

    print("\n" + "=" * 80)
    print("EVIDENCE PACKS GENERATED - SETTLEMENT TRUTH: AWAITING_BENEFICIARY_CREDIT_EVIDENCE")
    print("NOT READY FOR REGULATORY SUBMISSION AS SETTLEMENT PROOF")
    print("=" * 80)

    return summary_filename, evidence_files


if __name__ == "__main__":
    main()
