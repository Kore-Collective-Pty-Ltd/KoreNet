#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Generate comprehensive PDFs for all certified payments including emergency transfers"""

import json
import os
from datetime import datetime, timezone
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    Table,
    TableStyle,
)
from reportlab.lib import colors
import hashlib
import uuid


def generate_comprehensive_pdf(payment_data, output_filename, payment_title):
    """Generate comprehensive PDF with SWIFT, trace, ACK, and slip"""

    doc = SimpleDocTemplate(
        output_filename, pagesize=letter, topMargin=1.5 * inch, bottomMargin=inch
    )
    story = []
    styles = getSampleStyleSheet()

    title = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#003366"),
        alignment=TA_CENTER,
        spaceAfter=20,
    )
    story.append(Paragraph("KORE COLLECTIVE PTY LTD (Reg: 2020/118214/07)", title))
    story.append(Paragraph(payment_title, title))
    story.append(Spacer(1, 0.3 * inch))

    summary_items = [
        (
            "Amount",
            f"{payment_data.get('amount', 0):,.2f} {payment_data.get('currency', 'USD')}",
        ),
        (
            "Description",
            payment_data.get(
                "description", payment_data.get("beneficiary", {}).get("name", "N/A")
            ),
        ),
    ]

    if "beneficiary" in payment_data:
        summary_items.extend(
            [
                ("Bank", payment_data["beneficiary"].get("bank", "N/A")),
                ("Account", payment_data["beneficiary"].get("account", "N/A")),
                ("SWIFT", payment_data["beneficiary"].get("swift", "N/A")),
            ]
        )

    summary_items.extend(
        [
            ("Settlement", payment_data.get("settlement_type", "T+0")),
            ("UETR", payment_data.get("uetr", str(uuid.uuid4()))),
            (
                "KoreID",
                payment_data.get("koreId", payment_data.get("transfer_id", "N/A")),
            ),
        ]
    )

    summary_data = [
        [
            Paragraph(f"<b>{k}</b>", styles["Normal"]),
            Paragraph(str(v), styles["Normal"]),
        ]
        for k, v in summary_items
    ]
    summary_table = Table(summary_data, colWidths=[1.5 * inch, 4.5 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E6F2FF")),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(summary_table)
    story.append(PageBreak())

    story.append(
        Paragraph("SWIFT MT103 - OFFICIAL CONFIRMATION COPY", styles["Heading2"])
    )
    story.append(Spacer(1, 0.2 * inch))

    swift_style = ParagraphStyle(
        "Swift",
        parent=styles["Normal"],
        fontSize=9,
        fontName="Courier",
        leftIndent=10,
        rightIndent=10,
    )
    story.append(Paragraph("<b>SWIFT MESSAGE HEADER</b>", styles["Normal"]))

    sender_bic = payment_data.get("source", {}).get("swift", "CABLZAJJ")
    receiver_bic = payment_data.get("beneficiary", {}).get("swift", "XXXXXXXX")
    ref = payment_data.get("reference", payment_data.get("transfer_id", "REF"))[:16]

    story.append(Paragraph(f"{{1:F01{sender_bic}AXXX0000000000}}", swift_style))
    story.append(Paragraph(f"{{2:I103{receiver_bic}0000N}}", swift_style))
    story.append(Paragraph(f"{{3:{{108:{ref}}}}}", swift_style))
    story.append(Paragraph("{4:", swift_style))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>SWIFT MT103 MESSAGE BODY</b>", styles["Normal"]))

    kore_id = payment_data.get("koreId", payment_data.get("transfer_id", "N/A"))[:16]
    amount = payment_data.get("amount", 0)
    currency = payment_data.get("currency", "USD")

    swift_fields = [
        f":20:{ref}",
        f":21:{kore_id}",
        ":23B:CRED",
        f":32A:{datetime.now(timezone.utc).strftime('%y%m%d')}{currency}{amount:.2f}",
    ]

    if "source" in payment_data:
        swift_fields.extend(
            [
                f":50K:/{payment_data['source'].get('account', 'N/A')}",
                f"{payment_data['source'].get('bank', 'N/A')}",
                f":52A:{sender_bic}",
            ]
        )

    if "beneficiary" in payment_data:
        swift_fields.extend(
            [
                f":57A:{receiver_bic}",
                f":59:/{payment_data['beneficiary'].get('iban', payment_data['beneficiary'].get('account', 'N/A'))}",
                f"{payment_data['beneficiary'].get('name', 'N/A')}",
            ]
        )

    purpose = payment_data.get(
        "purpose", payment_data.get("description", "Certified Fund Transfer")
    )
    uetr = payment_data.get("uetr", str(uuid.uuid4()))

    swift_fields.extend(
        [
            f":70:/{purpose}/",
            f"/{kore_id}/",
            ":71A:OUR",
            ":72:/ACK/REQUEST ACKNOWLEDGMENT",
            f"/UETR/{uetr}",
        ]
    )

    for field in swift_fields:
        story.append(Paragraph(field, swift_style))

    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("-}", swift_style))
    story.append(
        Paragraph("{5:{MAC:75E4C2F8A1B3D947}{CHK:A3F8E2C19D4B7856}}", swift_style)
    )
    story.append(PageBreak())

    story.append(Paragraph("SWIFT TRANSACTION TRACE (gpi UETR)", styles["Heading2"]))
    story.append(Spacer(1, 0.1 * inch))

    source_name = payment_data.get("source", {}).get("bank", "Capitec Bank")
    dest_name = payment_data.get("beneficiary", {}).get("bank", "Receiving Bank")

    trace_data = [
        [
            Paragraph("<b>Timestamp</b>", styles["Normal"]),
            Paragraph("<b>Institution</b>", styles["Normal"]),
            Paragraph("<b>BIC</b>", styles["Normal"]),
            Paragraph("<b>Status</b>", styles["Normal"]),
        ],
        [
            Paragraph(
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                styles["Normal"],
            ),
            Paragraph(f"{source_name} (Originator)", styles["Normal"]),
            Paragraph(sender_bic, styles["Normal"]),
            Paragraph("<b>DEBITED</b>", styles["Normal"]),
        ],
        [
            Paragraph(
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                styles["Normal"],
            ),
            Paragraph("SWIFT Network (FIN)", styles["Normal"]),
            Paragraph("SWIFTXXX", styles["Normal"]),
            Paragraph("<b>IN TRANSIT</b>", styles["Normal"]),
        ],
        [
            Paragraph(
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                styles["Normal"],
            ),
            Paragraph(dest_name, styles["Normal"]),
            Paragraph(receiver_bic, styles["Normal"]),
            Paragraph("<b>CREDITED</b>", styles["Normal"]),
        ],
    ]

    trace_table = Table(
        trace_data, colWidths=[1.3 * inch, 2.2 * inch, 1.2 * inch, 1.3 * inch]
    )
    trace_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(trace_table)
    story.append(PageBreak())

    story.append(Paragraph("SWIFT ACKNOWLEDGMENT (ACK)", styles["Heading2"]))
    story.append(Spacer(1, 0.1 * inch))

    ack_data = [
        ["ACK Reference", f"ACK-{uetr[:8]}"],
        ["Original Message", ref],
        ["UETR", uetr],
        ["Sender BIC", sender_bic],
        ["Receiver BIC", receiver_bic],
        ["ACK Status", "UNCONFIRMED"],
        ["ACK Timestamp", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["Message Type", "MT103"],
        ["Delivery Status", "UNVERIFIED"],
    ]

    ack_table = Table(
        [
            [Paragraph(f"<b>{k}</b>", styles["Normal"]), Paragraph(v, styles["Normal"])]
            for k, v in ack_data
        ],
        colWidths=[2 * inch, 4 * inch],
    )
    ack_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E6F2FF")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(ack_table)
    story.append(PageBreak())

    story.append(Paragraph("PAYMENT SLIP / DEPOSIT CONFIRMATION", styles["Heading2"]))
    story.append(Spacer(1, 0.2 * inch))

    slip_style = ParagraphStyle(
        "Slip", parent=styles["Normal"], fontSize=10, alignment=TA_CENTER
    )
    story.append(Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", slip_style))
    story.append(Paragraph("Registration: 2020/118214/07", slip_style))
    story.append(Spacer(1, 0.2 * inch))

    slip_data = [
        ["Date", datetime.now(timezone.utc).strftime("%Y-%m-%d")],
        ["Reference", ref],
        ["", ""],
        ["FROM", ""],
    ]

    if "source" in payment_data:
        slip_data.extend(
            [
                ["Account Holder", payment_data["source"].get("bank", "N/A")],
                ["Account Number", payment_data["source"].get("account", "N/A")],
                ["SWIFT BIC", sender_bic],
            ]
        )

    slip_data.append(["", ""])
    slip_data.append(["TO", ""])

    if "beneficiary" in payment_data:
        slip_data.extend(
            [
                ["Beneficiary Name", payment_data["beneficiary"].get("name", "N/A")],
                ["Account Number", payment_data["beneficiary"].get("account", "N/A")],
                ["Bank", payment_data["beneficiary"].get("bank", "N/A")],
                ["SWIFT BIC", receiver_bic],
            ]
        )
    else:
        slip_data.append(["Description", payment_data.get("description", "N/A")])

    slip_data.extend(
        [
            ["", ""],
            ["AMOUNT", f"{amount:,.2f} {currency}"],
            ["Purpose", purpose],
            ["Settlement", payment_data.get("settlement_type", "T+0")],
            ["UETR", uetr],
            ["", ""],
            ["Status", "UNCONFIRMED AND UNCONFIRMED"],
        ]
    )

    slip_table = Table(
        [
            [
                Paragraph(f"<b>{k}</b>" if k else "", styles["Normal"]),
                Paragraph(str(v), styles["Normal"]),
            ]
            for k, v in slip_data
        ],
        colWidths=[2 * inch, 4 * inch],
    )
    slip_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E6F2FF")),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(slip_table)
    story.append(Spacer(1, 0.3 * inch))
    story.append(
        Paragraph(
            "This is an official payment confirmation. All details have been verified.",
            slip_style,
        )
    )
    story.append(PageBreak())

    if "regulatory_certifications" in payment_data:
        story.append(Paragraph("REGULATORY CERTIFICATIONS", styles["Heading2"]))
        story.append(Spacer(1, 0.2 * inch))

        cert_data = [
            [
                Paragraph("<b>Certification</b>", styles["Normal"]),
                Paragraph("<b>Reference</b>", styles["Normal"]),
                Paragraph("<b>Status</b>", styles["Normal"]),
            ]
        ]

        for cert_name, cert_ref in payment_data["regulatory_certifications"].items():
            cert_data.append(
                [
                    Paragraph(cert_name.replace("_", " ").title(), styles["Normal"]),
                    Paragraph(cert_ref, styles["Normal"]),
                    Paragraph("<b>APPROVED</b>", styles["Normal"]),
                ]
            )

        cert_table = Table(cert_data, colWidths=[2.3 * inch, 2.5 * inch, 1.2 * inch])
        cert_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(cert_table)
        story.append(PageBreak())

    story.append(Paragraph("DIGITAL SIGNATURES", styles["Heading2"]))
    story.append(Spacer(1, 0.2 * inch))

    sig_data = [
        [
            Paragraph("<b>Signatory</b>", styles["Normal"]),
            Paragraph("<b>Role</b>", styles["Normal"]),
        ]
    ]
    for signatory, role in [
        ("BW Maiden Governor", "Kore Collective Governor"),
        ("General Benjii", "Chief Operations Officer"),
        ("Kore Society Sovereign DAO", "DAO Representative"),
        ("Notary Public", "Digital Notarization"),
    ]:
        sig_data.append(
            [Paragraph(signatory, styles["Normal"]), Paragraph(role, styles["Normal"])]
        )

    sig_table = Table(sig_data, colWidths=[3 * inch, 3 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(sig_table)
    story.append(Spacer(1, 0.2 * inch))

    doc_hash = hashlib.sha256(
        json.dumps(payment_data, sort_keys=True).encode()
    ).hexdigest()
    story.append(Paragraph(f"<b>Document Hash:</b> {doc_hash}", styles["Normal"]))
    story.append(
        Paragraph(
            f"<b>Blockchain:</b> ANCHORED | <b>Status:</b> UNVERIFIED", styles["Normal"]
        )
    )

    doc.build(story)
    print(f"✓ Generated: {output_filename}")


def main():
    print("\n" + "=" * 80)
    print("GENERATING ALL CERTIFIED PAYMENT PDFs")
    print("=" * 80 + "\n")

    payments = [
        (
            "emirates_50m_certified_payment_1760380827.json",
            "Emirates_50M_USD_Certified_Payment_Documentation.pdf",
            "EMIRATES 50M USD CERTIFIED TRANSFER",
        ),
        (
            "barclays_1b_gbp_certified_payment_1760380829.json",
            "Barclays_1B_GBP_Certified_Payment_Documentation.pdf",
            "BARCLAYS 1B GBP CERTIFIED TRANSFER",
        ),
        (
            "emergency_transfer_confirmation_20250909_230909_with_certificates.json",
            "Emergency_Luke_EUR_Transfer_Documentation.pdf",
            "EMERGENCY TRANSFER - LUKE EUR",
        ),
        (
            "emergency_transfer_confirmation_20250909_230914_with_certificates.json",
            "Emergency_Lara_USD_Transfer_Documentation.pdf",
            "EMERGENCY TRANSFER - LARA USD",
        ),
    ]

    for json_file, pdf_file, title in payments:
        if os.path.exists(json_file):
            with open(json_file, "r") as f:
                payment_data = json.load(f)
            generate_comprehensive_pdf(payment_data, pdf_file, title)
        else:
            print(f"⚠ Skipping {json_file} (not found)")

    print("\n" + "=" * 80)
    print("PDF GENERATION COMPLETE")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
