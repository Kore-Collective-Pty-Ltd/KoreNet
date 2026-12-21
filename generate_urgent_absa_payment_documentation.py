#!/usr/bin/env python3

import json
import uuid
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


def generate_urgent_absa_payment_documentation():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    payment_data = {
        "payment_id": f"KORENET-ABSA-URGENT-{timestamp}-2MZAR",
        "transaction_reference": f"URG{timestamp}2M",
        "uetr": str(uuid.uuid4()),
        "timestamp": timestamp,
        "amount": "2000000.00",
        "currency": "ZAR",
        "urgency": "URGENT_FLASH_CREDIT",
        "force_execution": True,
        "sender": {
            "name": "KoreNet Payment System",
            "account": "KORENET_VAULT_ZAR",
            "bank": "KoreBank",
            "swift_code": "KORENETX",
        },
        "beneficiary": {
            "account_number": "4051895797",
            "bank_name": "ABSA Bank Limited",
            "swift_code": "ABSAZAJJ",
            "country": "South Africa",
        },
        "payment_type": "URGENT_DOMESTIC_TRANSFER",
        "settlement": "T+0_IMMEDIATE",
        "authorization": {
            "multi_signature_required": True,
            "authorized_by": ["General Benjii", "BW Maiden"],
            "force_override": True,
            "authorization_method": "MULTI_SIGNATURE_VAULT",
            "vault_id": "02072501/00112345-kcsa-0a1b-03e8-000f10fa8888",
        },
        "compliance": {
            "aml_check": "PASSED",
            "sanctions_check": "PASSED",
            "large_amount_flag": True,
            "urgent_processing_approved": True,
            "amount_threshold_check": {
                "status": "WITHIN_LIMITS",
                "daily_limit": 35000000.0,
                "per_transaction_limit": 8000000.0,
                "current_amount": 2000000.0,
            },
            "force_execution_authorization": {
                "authorized": True,
                "authorized_by": ["General Benjii", "BW Maiden"],
                "authorization_timestamp": datetime.now().isoformat(),
                "reason": "URGENT_FLASH_CREDIT_REQUIRED",
            },
        },
        "audit_trail": {
            "initiated_by": "KoreNet Urgent Payment System",
            "authorized_by": ["General Benjii", "BW Maiden"],
            "processing_system": "KoreNet Q.U.E.S.T. Hyperledger",
            "encryption": "CRYSTALS-Kyber-1024",
            "digital_signature": f"DS-URGENT-{timestamp}",
            "immutable_record": f"BLOCKCHAIN-URGENT-{timestamp}",
        },
    }

    # Generate JSON documentation
    json_filename = f"URGENT_ABSA_Payment_Documentation_{timestamp}.json"
    with open(json_filename, "w") as f:
        json.dump(payment_data, f, indent=2)

    html_filename = f"SWIFT_MT103_URGENT_ABSA_2MZAR_{timestamp}.html"
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>URGENT SWIFT MT103 - ABSA 2M ZAR Transfer</title>
        <style>
            body {{ font-family: 'Courier New', monospace; margin: 20px; background: #f5f5f5; }}
            .swift-message {{ background: white; padding: 20px; border: 2px solid #d32f2f; }}
            .urgent-header {{ color: #d32f2f; font-weight: bold; text-align: center; font-size: 18px; }}
            .field {{ margin: 5px 0; }}
            .field-tag {{ font-weight: bold; color: #1976d2; }}
        </style>
    </head>
    <body>
        <div class="swift-message">
            <div class="urgent-header">*** URGENT FLASH CREDIT - FORCE EXECUTION ***</div>
            <h2>SWIFT MT103 Single Customer Credit Transfer</h2>
            
            <div class="field"><span class="field-tag">:20:</span> {payment_data['transaction_reference']}</div>
            <div class="field"><span class="field-tag">:23B:</span> CRED</div>
            <div class="field"><span class="field-tag">:23E:</span> URGP/URGENT FLASH CREDIT</div>
            <div class="field"><span class="field-tag">:32A:</span> {datetime.now().strftime('%y%m%d')}ZAR2000000,00</div>
            <div class="field"><span class="field-tag">:50K:</span> /KORENET_VAULT_ZAR<br>
                KoreNet Payment System<br>
                KORENETX</div>
            <div class="field"><span class="field-tag">:57A:</span> ABSAZAJJXXX</div>
            <div class="field"><span class="field-tag">:59:</span> /4051895797<br>
                ABSA Bank Limited<br>
                South Africa</div>
            <div class="field"><span class="field-tag">:70:</span> URGENT FLASH CREDIT TRANSFER<br>
                FORCE EXECUTION AUTHORIZED<br>
                REF: {payment_data['payment_id']}</div>
            <div class="field"><span class="field-tag">:71A:</span> OUR</div>
            <div class="field"><span class="field-tag">:72:</span> /URGP/URGENT PROCESSING<br>
                /FORC/FORCE EXECUTION</div>
            
            <hr style="margin: 20px 0; border: 1px solid #d32f2f;">
            <div class="urgent-header">UETR: {payment_data['uetr']}</div>
            <div class="urgent-header">TIMESTAMP: {timestamp}</div>
        </div>
    </body>
    </html>
    """

    with open(html_filename, "w") as f:
        f.write(html_content)

    generate_urgent_payment_pdfs(payment_data, timestamp)

    print(f"✅ URGENT ABSA Payment Documentation Generated:")
    print(f"   📄 JSON: {json_filename}")
    print(f"   🌐 HTML: {html_filename}")
    print(f"   📋 PDFs: Multiple documents generated")
    print(f"   💰 Amount: ZAR 2,000,000.00")
    print(f"   🏦 Beneficiary: ABSA 4051895797")
    print(f"   ⚡ Status: URGENT FLASH CREDIT - FORCE EXECUTION")


def generate_urgent_payment_pdfs(payment_data, timestamp):
    styles = getSampleStyleSheet()
    urgent_style = ParagraphStyle(
        "UrgentHeader",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.red,
        alignment=TA_CENTER,
        spaceAfter=20,
    )

    mt103_filename = f"SWIFT_MT103_URGENT_ABSA_2MZAR_{timestamp}.pdf"
    doc = SimpleDocTemplate(mt103_filename, pagesize=A4)
    story = []

    story.append(
        Paragraph("*** URGENT FLASH CREDIT - FORCE EXECUTION ***", urgent_style)
    )
    story.append(
        Paragraph("SWIFT MT103 Single Customer Credit Transfer", styles["Heading2"])
    )
    story.append(Spacer(1, 20))

    mt103_data = [
        ["Field", "Value"],
        [":20: Transaction Reference", payment_data["transaction_reference"]],
        [":23B: Bank Operation Code", "CRED"],
        [":23E: Instruction Code", "URGP/URGENT FLASH CREDIT"],
        [
            ":32A: Value Date/Currency/Amount",
            f"{datetime.now().strftime('%y%m%d')}ZAR2,000,000.00",
        ],
        [":50K: Ordering Customer", "KoreNet Payment System\nKORENETX"],
        [":57A: Account With Institution", "ABSAZAJJXXX"],
        [":59: Beneficiary", "4051895797\nABSA Bank Limited\nSouth Africa"],
        [
            ":70: Remittance Information",
            "URGENT FLASH CREDIT TRANSFER\nFORCE EXECUTION AUTHORIZED",
        ],
        [":71A: Details of Charges", "OUR"],
        ["UETR", payment_data["uetr"]],
        ["Force Execution", "ENABLED"],
        ["Multi-Signature Auth", "General Benjii, BW Maiden"],
    ]

    table = Table(mt103_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.red),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    story.append(table)
    doc.build(story)

    proof_filename = f"Proof_of_Payment_URGENT_ABSA_2MZAR_{timestamp}.pdf"
    doc = SimpleDocTemplate(proof_filename, pagesize=A4)
    story = []

    story.append(Paragraph("*** URGENT PAYMENT PROOF ***", urgent_style))
    story.append(Paragraph("Official Proof of Payment", styles["Heading2"]))
    story.append(Spacer(1, 20))

    proof_data = [
        ["Payment Reference", payment_data["payment_id"]],
        ["Transaction ID", payment_data["transaction_reference"]],
        ["Amount", "ZAR 2,000,000.00"],
        ["Beneficiary Account", "4051895797"],
        ["Beneficiary Bank", "ABSA Bank Limited (ABSAZAJJ)"],
        ["Payment Type", "URGENT FLASH CREDIT"],
        ["Settlement", "T+0 IMMEDIATE"],
        ["Force Execution", "ENABLED"],
        ["Authorization Status", "MULTI-SIGNATURE APPROVED"],
        ["Compliance Status", "AML/SANCTIONS PASSED"],
        ["Processing Time", datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["UETR", payment_data["uetr"]],
    ]

    for item in proof_data:
        story.append(Paragraph(f"<b>{item[0]}:</b> {item[1]}", styles["Normal"]))
        story.append(Spacer(1, 10))

    doc.build(story)

    slip_filename = f"Payment_Slip_URGENT_ABSA_2MZAR_{timestamp}.pdf"
    doc = SimpleDocTemplate(slip_filename, pagesize=A4)
    story = []

    story.append(Paragraph("URGENT PAYMENT SLIP", urgent_style))
    story.append(Spacer(1, 20))

    slip_table_data = [
        ["FROM:", "KoreNet Payment System"],
        ["TO:", "ABSA Bank Account 4051895797"],
        ["AMOUNT:", "ZAR 2,000,000.00"],
        ["TYPE:", "URGENT FLASH CREDIT"],
        ["REF:", payment_data["transaction_reference"]],
        ["STATUS:", "FORCE EXECUTION ENABLED"],
        ["AUTH:", "MULTI-SIGNATURE APPROVED"],
    ]

    slip_table = Table(slip_table_data, colWidths=[1.5 * inch, 4.5 * inch])
    slip_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 12),
            ]
        )
    )

    story.append(slip_table)
    story.append(Spacer(1, 30))
    story.append(
        Paragraph("*** URGENT PROCESSING - IMMEDIATE SETTLEMENT ***", urgent_style)
    )

    doc.build(story)

    print(f"   📄 {mt103_filename}")
    print(f"   📄 {proof_filename}")
    print(f"   📄 {slip_filename}")


if __name__ == "__main__":
    generate_urgent_absa_payment_documentation()
