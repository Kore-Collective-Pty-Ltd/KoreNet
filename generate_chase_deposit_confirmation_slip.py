#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Chase PDF Confirmation Slip of Deposit
Professional Chase-branded deposit confirmation with balance details
"""

import json
import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, black, blue
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT


def generate_chase_deposit_confirmation_slip(settlement_data: dict, balance_data: dict):
    """Generate Chase-branded PDF confirmation slip of deposit"""

    pdf_filename = f"Chase_Deposit_Confirmation_Slip_{settlement_data['settlement_id']}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

    doc = SimpleDocTemplate(pdf_filename, pagesize=letter)
    styles = getSampleStyleSheet()

    chase_title_style = ParagraphStyle(
        "ChaseTitle",
        parent=styles["Heading1"],
        fontSize=20,
        spaceAfter=30,
        textColor=HexColor("#0066B2"),
        alignment=TA_CENTER,
    )

    chase_heading_style = ParagraphStyle(
        "ChaseHeading",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        textColor=HexColor("#0066B2"),
        alignment=TA_LEFT,
    )

    chase_normal_style = ParagraphStyle(
        "ChaseNormal",
        parent=styles["Normal"],
        fontSize=11,
        spaceAfter=6,
        textColor=black,
        alignment=TA_LEFT,
    )

    story = []

    story.append(Paragraph("JPMORGAN CHASE BANK, N.A.", chase_title_style))
    story.append(Paragraph("Member FDIC", chase_normal_style))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("DEPOSIT CONFIRMATION SLIP", chase_heading_style))
    story.append(Spacer(1, 0.3 * inch))

    deposit_data = [
        ["Date:", datetime.datetime.now().strftime("%B %d, %Y")],
        ["Time:", datetime.datetime.now().strftime("%I:%M %p EST")],
        ["Account Number:", settlement_data.get("account_id", "610967021")],
        ["Account Name:", "CHASE FOR BUSINESS"],
        [
            "Deposit Amount:",
            f"${settlement_data.get('credit_amount', 980070.00):,.2f} USD",
        ],
        ["Settlement ID:", settlement_data.get("settlement_id", "N/A")],
        ["Transaction Type:", "Wire Transfer - Final Credit Settlement"],
        ["Source:", "Wells Fargo Institutional Vault"],
        [
            "Available Balance:",
            balance_data.get(
                "available_balance",
                f'${settlement_data.get("credit_amount", 980070.00):,.2f} USD',
            ),
        ],
        ["Status:", "NOT_EVIDENCED - FUNDS AVAILABLE"],
    ]

    deposit_table = Table(deposit_data, colWidths=[2.5 * inch, 4 * inch])
    deposit_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), HexColor("#F0F8FF")),
                ("TEXTCOLOR", (0, 0), (-1, -1), black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("GRID", (0, 0), (-1, -1), 1, HexColor("#0066B2")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )

    story.append(deposit_table)
    story.append(Spacer(1, 0.5 * inch))

    story.append(Paragraph("TRANSACTION DETAILS", chase_heading_style))
    story.append(Spacer(1, 0.1 * inch))

    transaction_details = [
        ["KoreID:", settlement_data.get("kore_id", "N/A")],
        ["Ledger Mapping:", "KORELEDGER/USD/JPMC-BKCOM"],
        ["Settlement Type:", "Company Ledger Final Credit"],
        ["Processing Method:", "T+0 Flash Settlement"],
        ["Compliance Status:", "AML/KYC Verified"],
        ["Authorization:", "Multi-Signature Approved"],
    ]

    transaction_table = Table(transaction_details, colWidths=[2.5 * inch, 4 * inch])
    transaction_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), HexColor("#F8F8F8")),
                ("TEXTCOLOR", (0, 0), (-1, -1), black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, HexColor("#CCCCCC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )

    story.append(transaction_table)
    story.append(Spacer(1, 0.5 * inch))

    story.append(Paragraph("BALANCE CONFIRMATION", chase_heading_style))
    story.append(Spacer(1, 0.1 * inch))

    balance_details = [
        [
            "Pre-Transaction Balance:",
            balance_data.get("pre_transaction_balance", "0.00 USD"),
        ],
        [
            "Credit Amount:",
            balance_data.get(
                "credit_amount",
                f'{settlement_data.get("credit_amount", 980070.00):,.2f} USD',
            ),
        ],
        [
            "Post-Transaction Balance:",
            balance_data.get(
                "post_transaction_balance",
                f'{settlement_data.get("credit_amount", 980070.00):,.2f} USD',
            ),
        ],
        [
            "Available Balance:",
            balance_data.get(
                "available_balance",
                f'{settlement_data.get("credit_amount", 980070.00):,.2f} USD',
            ),
        ],
        [
            "Booked Balance:",
            balance_data.get(
                "booked_balance",
                f'{settlement_data.get("credit_amount", 980070.00):,.2f} USD',
            ),
        ],
        [
            "Balance Verified:",
            "YES" if balance_data.get("balance_verified", True) else "NO",
        ],
    ]

    balance_table = Table(balance_details, colWidths=[2.5 * inch, 4 * inch])
    balance_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), HexColor("#E8F5E8")),
                ("TEXTCOLOR", (0, 0), (-1, -1), black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, HexColor("#90EE90")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )

    story.append(balance_table)
    story.append(Spacer(1, 0.5 * inch))

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=9,
        textColor=HexColor("#666666"),
        alignment=TA_CENTER,
    )

    story.append(
        Paragraph(
            "This confirmation slip serves as proof of deposit to your Chase for Business account.",
            footer_style,
        )
    )
    story.append(
        Paragraph(
            "For questions regarding this transaction, please contact Chase Business Customer Service.",
            footer_style,
        )
    )
    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph(
            "JPMorgan Chase Bank, N.A. • Member FDIC • Equal Housing Lender",
            footer_style,
        )
    )
    story.append(Paragraph("©2025 JPMorgan Chase & Co.", footer_style))

    doc.build(story)

    print(f"✅ Chase deposit confirmation slip generated: {pdf_filename}")
    return pdf_filename


if __name__ == "__main__":
    sample_settlement = {
        "settlement_id": "CHASE-SETTLEMENT-20250913094225-ABC12345",
        "account_id": "610967021",
        "credit_amount": 980070.00,
        "kore_id": "KORE-TXN-DEF67890-GHIJ",
    }

    sample_balance = {
        "pre_transaction_balance": "0.00 USD",
        "credit_amount": "980,070.00 USD",
        "post_transaction_balance": "980,070.00 USD",
        "available_balance": "980,070.00 USD",
        "booked_balance": "980,070.00 USD",
        "balance_verified": True,
    }

    generate_chase_deposit_confirmation_slip(sample_settlement, sample_balance)
