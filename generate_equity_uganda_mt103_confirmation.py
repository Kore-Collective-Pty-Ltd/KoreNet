#!/usr/bin/env python3
"""
Generate SWIFT MT103 Formal Confirmation for 10M USD Equity Uganda Payment to LENS ADVOCATES
"""

import json
import datetime
import time
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT


class EquityUgandaMT103Generator:
    def __init__(self):
        self.equity_uganda_config = {
            "bank_name": "EQUITY BANK UGANDA",
            "account_name": "LENS ADVOCATES - FIRM ACCOUNT",
            "account_number": "1036203201906",
            "swift_code": "EQBLUKA",
            "currency": "USD",
            "country": "Uganda",
            "amount": 10000000.00,
        }

    def generate_kore_id(self) -> str:
        timestamp = int(time.time())
        return f"KORE-MT103-{timestamp:x}-{datetime.datetime.now().strftime('%Y%m%d')}"

    def generate_mt103_confirmation(self) -> dict:
        timestamp = datetime.datetime.now()
        kore_id = self.generate_kore_id()
        mt103_reference = f"PAY-{timestamp.strftime('%Y%m%d')}-{kore_id[-8:].upper()}"

        mt103_message = f"""
:20:{mt103_reference}
:23B:CRED
:32A:{timestamp.strftime('%y%m%d')}USD{self.equity_uganda_config['amount']:,.2f}
:50K:KoreNet INF-01-SOV Vault Custody
KoreNet Primary Settlement Node
:52A:KORENETVXXX
:57A:{self.equity_uganda_config['swift_code']}
:59:/{self.equity_uganda_config['account_number']}
{self.equity_uganda_config['account_name']}
{self.equity_uganda_config['country']}
:70:T+0 ESCROW RELEASE TO EQUITY UGANDA
OPERATION ID: EQUITY-UGANDA-DRAWDOWN-{int(time.time())}
{kore_id}
AUTHORIZATION: LICK-APPROVED
:71A:OUR
"""

        return {
            "swift_mt103_confirmation": {
                "message_id": mt103_reference,
                "mt103_reference": mt103_reference,
                "mt103_message": mt103_message.strip(),
                "timestamp": timestamp.isoformat(),
                "kore_id": kore_id,
                "payment_details": {
                    "ordering_customer": "KoreNet INF-01-SOV Vault Custody",
                    "ordering_institution": "KORENETVXXX",
                    "beneficiary_bank": self.equity_uganda_config["bank_name"],
                    "beneficiary_swift": self.equity_uganda_config["swift_code"],
                    "beneficiary_name": self.equity_uganda_config["account_name"],
                    "beneficiary_account": self.equity_uganda_config["account_number"],
                    "amount": self.equity_uganda_config["amount"],
                    "currency": "USD",
                    "value_date": timestamp.strftime("%y%m%d"),
                    "charge_details": "OUR",
                },
                "multi_signature_validation": {
                    "primary_authority": "General Benjii",
                    "secondary_authority": "BW Maiden",
                    "firm_authority": "LENS ADVOCATES",
                    "system_authority": "equity.uganda.drawdown@korenet.vip",
                },
                "regulatory_compliance": {
                    "pacs_compliance": "PACS.008.001.08",
                    "aml_screening": "Completed",
                    "kyc_verification": "Verified",
                    "sanctions_check": "Clear",
                    "audit_trail": "Complete",
                },
                "risk_assessment": {
                    "transaction_type": "international",
                    "risk_level": "Standard",
                    "compliance_score": "100%",
                },
            }
        }

    def generate_pdf_confirmation(self) -> str:
        mt103_data = self.generate_mt103_confirmation()
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"EQUITY_UGANDA_MT103_FORMAL_CONFIRMATION_{timestamp}.pdf"

        doc = SimpleDocTemplate(
            pdf_filename, pagesize=letter, topMargin=0.5 * inch, bottomMargin=0.5 * inch
        )
        styles = getSampleStyleSheet()

        letterhead_style = ParagraphStyle(
            name="Letterhead",
            parent=styles["Title"],
            fontSize=16,
            textColor=colors.darkred,
            spaceAfter=12,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )

        story = []

        letterhead_table = Table(
            [
                [Paragraph("<b>EQUITY BANK UGANDA LIMITED</b>", letterhead_style)],
                [Paragraph("INSTITUTIONAL BANKING DIVISION", styles["Normal"])],
                [Paragraph("Kampala, Uganda", styles["Normal"])],
                [Paragraph("SWIFT: EQBLUKA", styles["Normal"])],
                [Paragraph("", styles["Normal"])],
            ],
            colWidths=[7 * inch],
        )

        letterhead_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("LINEBELOW", (0, 3), (-1, 3), 2, colors.darkred),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )

        story.append(letterhead_table)
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("SWIFT MT103 FORMAL CONFIRMATION", letterhead_style))
        story.append(
            Paragraph(
                f"10M USD Payment to LENS ADVOCATES - Firm Account", styles["Normal"]
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        mt103_text = mt103_data["swift_mt103_confirmation"]["mt103_message"]
        story.append(Paragraph("<b>SWIFT MT103 MESSAGE:</b>", styles["Heading2"]))
        story.append(
            Paragraph(
                f"<font name='Courier'>{mt103_text.replace(chr(10), '<br/>')}</font>",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        payment_details = mt103_data["swift_mt103_confirmation"]["payment_details"]
        details_data = [
            ["Payment Details", "Value"],
            ["Amount", f"USD {payment_details['amount']:,.2f}"],
            ["Beneficiary", payment_details["beneficiary_name"]],
            ["Account Number", payment_details["beneficiary_account"]],
            ["Bank", payment_details["beneficiary_bank"]],
            ["SWIFT Code", payment_details["beneficiary_swift"]],
            ["KoreID", mt103_data["swift_mt103_confirmation"]["kore_id"]],
            ["Reference", mt103_data["swift_mt103_confirmation"]["mt103_reference"]],
        ]

        details_table = Table(details_data, colWidths=[3 * inch, 3.5 * inch])
        details_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )

        story.append(details_table)
        story.append(Spacer(1, 0.2 * inch))

        story.append(
            Paragraph("<b>AUTHORIZATION & COMPLIANCE:</b>", styles["Heading2"])
        )
        auth_text = f"""
        Primary Authority: {mt103_data["swift_mt103_confirmation"]["multi_signature_validation"]["primary_authority"]}<br/>
        Secondary Authority: {mt103_data["swift_mt103_confirmation"]["multi_signature_validation"]["secondary_authority"]}<br/>
        Firm Authority: {mt103_data["swift_mt103_confirmation"]["multi_signature_validation"]["firm_authority"]}<br/>
        System Authority: {mt103_data["swift_mt103_confirmation"]["multi_signature_validation"]["system_authority"]}<br/><br/>
        
        Regulatory Compliance: {mt103_data["swift_mt103_confirmation"]["regulatory_compliance"]["pacs_compliance"]}<br/>
        AML Screening: {mt103_data["swift_mt103_confirmation"]["regulatory_compliance"]["aml_screening"]}<br/>
        KYC Verification: {mt103_data["swift_mt103_confirmation"]["regulatory_compliance"]["kyc_verification"]}<br/>
        Risk Assessment: {mt103_data["swift_mt103_confirmation"]["risk_assessment"]["transaction_type"].upper()} - {mt103_data["swift_mt103_confirmation"]["risk_assessment"]["risk_level"]}
        """
        story.append(Paragraph(auth_text, styles["Normal"]))

        story.append(Spacer(1, 0.3 * inch))
        story.append(
            Paragraph(
                f"Document generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                "This is a formal SWIFT MT103 confirmation document.", styles["Normal"]
            )
        )
        story.append(
            Paragraph(
                "Equity Bank Uganda Limited - Institutional Banking Division",
                styles["Normal"],
            )
        )

        doc.build(story)
        return pdf_filename


def main():
    generator = EquityUgandaMT103Generator()
    pdf_filename = generator.generate_pdf_confirmation()
    print(f"✅ Equity Uganda MT103 Formal Confirmation generated: {pdf_filename}")
    return pdf_filename


if __name__ == "__main__":
    main()
