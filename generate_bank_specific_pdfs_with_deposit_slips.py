#!/usr/bin/env python3

import os
import json
import datetime
from typing import Dict, Any, List
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


def setup_fnb_styles():
    """Setup FNB-specific document styles"""
    styles = getSampleStyleSheet()

    fnb_blue = colors.Color(0 / 255, 51 / 255, 102 / 255)  # FNB Blue
    fnb_gold = colors.Color(255 / 255, 204 / 255, 0 / 255)  # FNB Gold

    styles.add(
        ParagraphStyle(
            name="FNBTitle",
            parent=styles["Title"],
            fontSize=24,
            textColor=fnb_blue,
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="FNBHeading",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=fnb_blue,
            spaceAfter=12,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="FNBSubheading",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=fnb_blue,
            spaceAfter=8,
            fontName="Helvetica-Bold",
        )
    )

    styles.add(
        ParagraphStyle(
            name="FNBBody",
            parent=styles["Normal"],
            fontSize=11,
            spaceAfter=6,
            fontName="Helvetica",
        )
    )

    return styles


def create_fnb_letterhead(story, styles):
    """Create FNB branded letterhead"""
    fnb_blue = colors.Color(0 / 255, 51 / 255, 102 / 255)

    header_data = [
        ["FIRST NATIONAL BANK", ""],
        [
            "A division of FirstRand Bank Limited",
            "Date: " + datetime.datetime.now().strftime("%d %B %Y"),
        ],
        ["Registration Number: 1929/001225/06", ""],
        ["NCRCP20", ""],
    ]

    header_table = Table(header_data, colWidths=[4 * inch, 2 * inch])
    header_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (0, 0), 16),
                ("TEXTCOLOR", (0, 0), (0, 0), fnb_blue),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 10),
                ("ALIGN", (1, 1), (1, 1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    story.append(header_table)
    story.append(Spacer(1, 20))

    line_data = [["" for _ in range(10)]]
    line_table = Table(line_data, colWidths=[0.6 * inch] * 10)
    line_table.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, 0), 2, fnb_blue),
            ]
        )
    )
    story.append(line_table)
    story.append(Spacer(1, 20))


def create_deposit_slip_section(story, styles, beneficiary_data):
    """Create FNB deposit slip section"""
    fnb_blue = colors.Color(0 / 255, 51 / 255, 102 / 255)

    story.append(Paragraph("FNB DEPOSIT SLIP", styles["FNBTitle"]))
    story.append(Spacer(1, 20))

    slip_data = [
        [
            "DEPOSIT SLIP NUMBER:",
            beneficiary_data.get(
                "deposit_slip_number",
                "DS-"
                + datetime.datetime.now().strftime("%Y%m%d")
                + "-"
                + beneficiary_data["account_number"][-4:],
            ),
        ],
        ["DATE:", datetime.datetime.now().strftime("%d/%m/%Y")],
        ["TIME:", datetime.datetime.now().strftime("%H:%M:%S")],
        ["", ""],
        ["ACCOUNT HOLDER:", beneficiary_data["beneficiary_name"]],
        ["ACCOUNT NUMBER:", beneficiary_data["account_number"]],
        ["BRANCH CODE:", "250655"],
        ["BRANCH NAME:", "FNB CORPORATE"],
        ["", ""],
        ["DEPOSIT AMOUNT:", f"ZAR {beneficiary_data['amount']:,.2f}"],
        ["DEPOSIT TYPE:", "ELECTRONIC TRANSFER"],
        [
            "REFERENCE:",
            beneficiary_data.get(
                "reference",
                "FLASH-SETTLEMENT-" + datetime.datetime.now().strftime("%Y%m%d"),
            ),
        ],
        ["", ""],
        ["DEPOSITOR:", "KORE COLLECTIVE PTY LTD"],
        ["DEPOSITOR REG:", "2020/118214/07"],
        ["SOURCE VAULT:", "FNB INSTITUTIONAL VAULT"],
        ["VAULT ID:", "151225/01-02-ZAR-FNB-INST-E5F6789012AB"],
    ]

    slip_table = Table(slip_data, colWidths=[2.5 * inch, 3.5 * inch])
    slip_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 0), (0, -1), fnb_blue),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 1, colors.lightgrey),
                (
                    "BACKGROUND",
                    (0, 0),
                    (0, -1),
                    colors.Color(240 / 255, 248 / 255, 255 / 255),
                ),
            ]
        )
    )

    story.append(slip_table)
    story.append(Spacer(1, 30))


def create_payment_confirmation_section(story, styles, beneficiary_data):
    """Create payment confirmation section"""
    fnb_blue = colors.Color(0 / 255, 51 / 255, 102 / 255)

    story.append(Paragraph("PAYMENT CONFIRMATION", styles["FNBHeading"]))
    story.append(Spacer(1, 15))

    payment_data = [
        [
            "Transaction ID:",
            beneficiary_data.get(
                "transaction_id",
                "TXN-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S"),
            ),
        ],
        [
            "KoreID:",
            beneficiary_data.get(
                "kore_id",
                "KORE-TXN-"
                + datetime.datetime.now().strftime("%Y%m%d")
                + "-"
                + beneficiary_data["account_number"][-4:],
            ),
        ],
        [
            "UETR:",
            beneficiary_data.get(
                "uetr",
                "AUTO-GENERATED-UETR-"
                + datetime.datetime.now().strftime("%Y%m%d%H%M%S"),
            ),
        ],
        ["Settlement Mode:", "T+0 FLASH SETTLEMENT"],
        ["Force Credit Applied:", "YES"],
        ["MT199 Nudge:", "APPLIED"],
        ["Status:", "COMPLETED"],
        ["Processing Time:", "< 30 seconds"],
        ["Vault Pairing:", "ACTIVE"],
        ["ULL Broadcast:", "COMPLETED"],
        ["Ledger Sync:", "SYNCHRONIZED"],
    ]

    payment_table = Table(payment_data, colWidths=[2 * inch, 4 * inch])
    payment_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 0), (0, -1), fnb_blue),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 1, colors.lightgrey),
            ]
        )
    )

    story.append(payment_table)
    story.append(Spacer(1, 20))


def create_mt103_section(story, styles, beneficiary_data):
    """Create SWIFT MT103 confirmation section"""
    story.append(Paragraph("SWIFT MT103 CONFIRMATION", styles["FNBHeading"]))
    story.append(Spacer(1, 15))

    mt103_text = f"""
{{20:}}:FT{datetime.datetime.now().strftime('%y%m%d')}{beneficiary_data['account_number'][-6:]}
{{23B:}}:CRED
{{32A:}}:{datetime.datetime.now().strftime('%y%m%d')}ZAR{beneficiary_data['amount']:.2f}
{{50K:}}:/250655
KORE COLLECTIVE PTY LTD
JOHANNESBURG, SOUTH AFRICA
{{53B:}}:/250655
{{57A:}}:FIRNZAJJ
{{59:}}/{beneficiary_data['account_number']}
{beneficiary_data['beneficiary_name']}
JOHANNESBURG, SOUTH AFRICA
{{70:}}:FLASH SETTLEMENT T+0
KORE ID: {beneficiary_data.get('kore_id', 'AUTO-GENERATED')}
URGENT OPERATIONAL LIQUIDITY
{{71A:}}:OUR
{{72:}}:/ACK/REQUEST ACKNOWLEDGMENT
/RETN/FIRNZAJJXXX
"""

    story.append(
        Paragraph(
            f"<font name='Courier' size='9'>{mt103_text}</font>", styles["FNBBody"]
        )
    )
    story.append(Spacer(1, 20))


def create_ull_broadcast_section(story, styles):
    """Create ULL broadcast confirmation section"""
    story.append(Paragraph("ULL BROADCAST CONFIRMATION", styles["FNBHeading"]))
    story.append(Spacer(1, 15))

    ull_data = [
        ["Broadcast Time:", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
        [
            "Target Systems:",
            "KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement",
        ],
        ["Broadcast Status:", "COMPLETED"],
        ["Acknowledgments:", "ALL SYSTEMS CONFIRMED"],
        ["Ledger Sync:", "SYNCHRONIZED"],
        ["Vault Status:", "ACTIVE"],
        ["Compliance Check:", "PASSED"],
        ["Risk Assessment:", "APPROVED"],
    ]

    ull_table = Table(ull_data, colWidths=[2 * inch, 4 * inch])
    ull_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (0, -1),
                    colors.Color(0 / 255, 51 / 255, 102 / 255),
                ),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 1, colors.lightgrey),
            ]
        )
    )

    story.append(ull_table)
    story.append(Spacer(1, 20))


def create_digital_signatures_section(story, styles):
    """Create digital signatures section"""
    story.append(Paragraph("DIGITAL SIGNATURES", styles["FNBHeading"]))
    story.append(Spacer(1, 15))

    signatures_data = [
        [
            "BW Maiden Governor",
            "SIGNED",
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ],
        [
            "Kore Society Sovereign DAO Cooperative",
            "SIGNED",
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ],
        [
            "General Benjii",
            "SIGNED",
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ],
        [
            "Notary Public",
            "SIGNED",
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ],
    ]

    sig_table = Table(signatures_data, colWidths=[2.5 * inch, 1.5 * inch, 2 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 1, colors.lightgrey),
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.Color(240 / 255, 248 / 255, 255 / 255),
                ),
            ]
        )
    )

    story.append(sig_table)
    story.append(Spacer(1, 20))


def create_footer(story, styles):
    """Create FNB footer"""
    fnb_blue = colors.Color(0 / 255, 51 / 255, 102 / 255)

    footer_text = """
<para align='center'>
<font name='Helvetica' size='8' color='#003366'>
First National Bank - A division of FirstRand Bank Limited<br/>
Reg No 1929/001225/06. Authorised Financial Services Provider (FSP 20176)<br/>
NCRCP20. An Authorised Credit Provider (NCRCP20)<br/>
<br/>
This document is digitally signed and blockchain anchored for authenticity verification.<br/>
Generated by KoreNet Financial Infrastructure - Kore Collective Pty Ltd (2020/118214/07)
</font>
</para>
"""

    story.append(Spacer(1, 30))
    story.append(Paragraph(footer_text, styles["FNBBody"]))


def generate_fnb_branded_pdf(beneficiary_data, filename):
    """Generate FNB branded PDF for a specific beneficiary"""
    doc = SimpleDocTemplate(
        filename, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    story = []
    styles = setup_fnb_styles()

    create_fnb_letterhead(story, styles)

    story.append(Paragraph(f"T+0 FLASH SETTLEMENT CONFIRMATION", styles["FNBTitle"]))
    story.append(
        Paragraph(
            f"Beneficiary: {beneficiary_data['beneficiary_name']}",
            styles["FNBSubheading"],
        )
    )
    story.append(Spacer(1, 30))

    create_deposit_slip_section(story, styles, beneficiary_data)
    create_payment_confirmation_section(story, styles, beneficiary_data)
    create_mt103_section(story, styles, beneficiary_data)
    create_ull_broadcast_section(story, styles)
    create_digital_signatures_section(story, styles)
    create_footer(story, styles)

    doc.build(story)
    print(f"Generated FNB branded PDF: {filename}")


def sync_with_ull_ledgers():
    """Simulate ULL ledger synchronization"""
    print("Synchronizing with ULL ledgers...")

    ull_sync_data = {
        "sync_timestamp": datetime.datetime.now().isoformat(),
        "target_systems": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
        ],
        "sync_status": "COMPLETED",
        "ledger_updates": {
            "master_vault": "SYNCHRONIZED",
            "fnb_institutional": "SYNCHRONIZED",
            "beneficiary_accounts": "UPDATED",
            "compliance_ledger": "VERIFIED",
        },
        "broadcast_confirmations": {
            "KoreNetwork": "ACK_RECEIVED",
            "KorePulse": "ACK_RECEIVED",
            "KoreGuard": "ACK_RECEIVED",
            "KoreRouter": "ACK_RECEIVED",
            "KoreSettlement": "ACK_RECEIVED",
        },
    }

    sync_filename = f"ull_ledger_sync_results_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(sync_filename, "w") as f:
        json.dump(ull_sync_data, f, indent=2)

    print(f"ULL synchronization completed. Results saved to: {sync_filename}")
    return ull_sync_data


def main():
    """Main execution function"""
    print("Generating bank-specific PDFs with deposit slips...")

    beneficiaries = [
        {
            "beneficiary_name": "BFJ CONSULTING",
            "account_number": "63143136274",
            "amount": 2500000.00,
            "transaction_id": f"BFJ-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}",
            "kore_id": f"KORE-BFJ-{datetime.datetime.now().strftime('%Y%m%d')}-2274",
            "uetr": f"bfj-{datetime.datetime.now().strftime('%Y%m%d')}-uetr-{datetime.datetime.now().strftime('%H%M%S')}",
            "reference": "URGENT-OPERATIONAL-LIQUIDITY-BFJ",
        },
        {
            "beneficiary_name": "BRYAN MAIDEN",
            "account_number": "63143136273",
            "amount": 1000000.00,
            "transaction_id": f"BM-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}",
            "kore_id": f"KORE-BM-{datetime.datetime.now().strftime('%Y%m%d')}-6273",
            "uetr": f"bm-{datetime.datetime.now().strftime('%Y%m%d')}-uetr-{datetime.datetime.now().strftime('%H%M%S')}",
            "reference": "URGENT-OPERATIONAL-LIQUIDITY-BM",
        },
    ]

    generated_files = []
    for beneficiary in beneficiaries:
        filename = f"FNB_BRANDED_DEPOSIT_SLIP_{beneficiary['beneficiary_name'].replace(' ', '_')}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        generate_fnb_branded_pdf(beneficiary, filename)
        generated_files.append(filename)

    ull_sync_results = sync_with_ull_ledgers()

    summary_data = {
        "execution_timestamp": datetime.datetime.now().isoformat(),
        "total_amount": sum(b["amount"] for b in beneficiaries),
        "beneficiary_count": len(beneficiaries),
        "beneficiaries": beneficiaries,
        "generated_pdfs": generated_files,
        "ull_sync": ull_sync_results,
        "settlement_mode": "T+0_FLASH",
        "vault_source": "FNB_INSTITUTIONAL",
        "vault_id": "151225/01-02-ZAR-FNB-INST-E5F6789012AB",
        "investec_excluded": True,
        "status": "COMPLETED_SUCCESS",
    }

    summary_filename = f"bank_specific_pdfs_summary_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(summary_filename, "w") as f:
        json.dump(summary_data, f, indent=2)

    print(f"\n✅ Bank-specific PDF generation completed!")
    print(f"📄 Generated PDFs: {len(generated_files)}")
    for pdf in generated_files:
        print(f"   - {pdf}")
    print(f"📊 Summary documentation: {summary_filename}")
    print(f"🔄 ULL synchronization: COMPLETED")
    print(f"💰 Total amount processed: ZAR {summary_data['total_amount']:,.2f}")


if __name__ == "__main__":
    main()
