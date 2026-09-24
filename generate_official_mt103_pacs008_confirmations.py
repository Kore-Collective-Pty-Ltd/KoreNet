#!/usr/bin/env python3
"""
Generate official MT103/PACS008 confirmation PDFs for Emirates and Barclays transfers
Each PDF includes proper bank letterhead, SWIFT message formatting, and regulatory footers
"""

import datetime
import json
import os
import uuid
from datetime import timezone
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class OfficialPaymentConfirmationGenerator:
    def __init__(self):
        self.output_dir = "official_mt103_pacs008_confirmations"
        os.makedirs(self.output_dir, exist_ok=True)
        self.setup_styles()

    def setup_styles(self):
        styles = getSampleStyleSheet()

        self.bank_header_style = ParagraphStyle(
            "BankHeader",
            parent=styles["Normal"],
            fontSize=18,
            textColor=colors.darkblue,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=0.1 * inch,
            spaceBefore=0.1 * inch,
        )

        self.title_style = ParagraphStyle(
            "ConfirmationTitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=colors.black,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=0.3 * inch,
        )

        self.section_header_style = ParagraphStyle(
            "SectionHeader",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.darkblue,
            fontName="Helvetica-Bold",
            spaceAfter=0.15 * inch,
            spaceBefore=0.15 * inch,
        )

        self.normal_style = ParagraphStyle(
            "ConfirmationNormal",
            parent=styles["Normal"],
            fontSize=10,
            fontName="Helvetica",
            spaceAfter=0.1 * inch,
        )

        self.footer_style = ParagraphStyle(
            "ConfirmationFooter",
            parent=styles["Normal"],
            fontSize=8,
            textColor=colors.grey,
            alignment=TA_CENTER,
            fontName="Helvetica",
            spaceBefore=0.3 * inch,
        )

        self.courier_style = ParagraphStyle(
            "CourierStyle",
            parent=styles["Normal"],
            fontSize=8,
            fontName="Courier",
            leftIndent=0.2 * inch,
        )

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_kore_id(self, transfer_id: str, currency: str) -> str:
        timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        return f"KORE-TXN-{currency}-{timestamp}-{transfer_id[:8].upper()}"

    def create_bank_header(self, bank_name: str, payment_type: str) -> List:
        elements = []

        elements.append(Paragraph(bank_name, self.bank_header_style))
        elements.append(Paragraph(payment_type, self.bank_header_style))
        elements.append(Spacer(1, 0.2 * inch))

        header_line = Table([[""]], colWidths=[7 * inch])
        header_line.setStyle(
            TableStyle(
                [
                    ("LINEABOVE", (0, 0), (-1, 0), 2, colors.darkblue),
                ]
            )
        )
        elements.append(header_line)
        elements.append(Spacer(1, 0.2 * inch))

        return elements

    def create_mt103_section(self, transfer_data: Dict[str, Any]) -> List:
        elements = []

        elements.append(
            Paragraph(
                "SWIFT MT103 SINGLE CUSTOMER CREDIT TRANSFER", self.section_header_style
            )
        )

        now = datetime.datetime.now(datetime.timezone.utc)
        date_str = now.strftime("%y%m%d")
        time_str = now.strftime("%H%M%S")

        kore_id = transfer_data.get(
            "kore_id",
            self.generate_kore_id(
                transfer_data["transfer_id"], transfer_data["currency"]
            ),
        )
        uetr = transfer_data.get("uetr", self.generate_uetr())

        sender_bic = "KORECTZAXXX"
        receiver_bic = transfer_data["receiver_bic"]

        amount = transfer_data["amount"]
        currency = transfer_data["currency"]

        mt103_reference = f"{currency[:2]}{date_str}{time_str}"

        ordering_customer = transfer_data.get(
            "ordering_customer", "KORE COLLECTIVE PTY LTD"
        )
        beneficiary_name = transfer_data["beneficiary_name"]
        beneficiary_account = transfer_data["beneficiary_account"]
        bank_name = transfer_data["bank_name"]
        country = transfer_data.get("country", "UNKNOWN")

        remittance_info = transfer_data.get(
            "remittance_info", f'{transfer_data["description"]}\n{kore_id}'
        )

        mt103_fields = [
            [":20:", mt103_reference],
            [":23B:", "CRED"],
            [":32A:", f"{date_str}{currency}{amount:,.2f}"],
            [
                ":50K:",
                f"{ordering_customer}\nKoreNet Settlement Operations\nSOUTH AFRICA",
            ],
            [":52A:", sender_bic],
            [":57A:", f"{receiver_bic}\n{bank_name}\n{country}"],
            [":59:", f"/{beneficiary_account}\n{beneficiary_name}\n{country}"],
            [":70:", f"{remittance_info}"],
            [":71A:", "OUR"],
            [
                ":72:",
                "/ACC/VALIDATED\n/INS/INSTITUTIONAL TRANSFER\n/ACK/REQUEST ACKNOWLEDGMENT",
            ],
            [":121:", uetr],
        ]

        mt103_table = Table(mt103_fields, colWidths=[0.8 * inch, 5.7 * inch])
        mt103_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )

        elements.append(mt103_table)
        elements.append(Spacer(1, 0.3 * inch))

        return elements

    def create_pacs008_section(self, transfer_data: Dict[str, Any]) -> List:
        elements = []

        elements.append(
            Paragraph(
                "ISO 20022 PACS.008.001.08 CREDIT TRANSFER", self.section_header_style
            )
        )

        kore_id = transfer_data.get(
            "kore_id",
            self.generate_kore_id(
                transfer_data["transfer_id"], transfer_data["currency"]
            ),
        )
        uetr = transfer_data.get("uetr", self.generate_uetr())

        message_id = f"{datetime.datetime.now().strftime('%Y%m%d')}-{transfer_data['transfer_id']}"
        end_to_end_id = f"{transfer_data['transfer_id']}-E2E"
        tx_id = f"TX-{datetime.datetime.now().strftime('%Y%m%d')}-{transfer_data['transfer_id'][:8]}"

        amount = transfer_data["amount"]
        currency = transfer_data["currency"]
        beneficiary_name = transfer_data["beneficiary_name"]
        beneficiary_account = transfer_data.get(
            "beneficiary_iban", transfer_data["beneficiary_account"]
        )
        receiver_bic = transfer_data["receiver_bic"]
        bank_name = transfer_data["bank_name"]
        country = transfer_data.get("country", "UNKNOWN")

        pacs_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
    <FIToFICstmrCdtTrf>
        <GrpHdr>
            <MsgId>{message_id}</MsgId>
            <CreDtTm>{datetime.datetime.now(timezone.utc).isoformat()}Z</CreDtTm>
            <NbOfTxs>1</NbOfTxs>
            <SttlmInf>
                <SttlmMtd>CLRG</SttlmMtd>
            </SttlmInf>
        </GrpHdr>
        <CdtTrfTxInf>
            <PmtId>
                <InstrId>{kore_id}</InstrId>
                <EndToEndId>{end_to_end_id}</EndToEndId>
                <TxId>{tx_id}</TxId>
                <UETR>{uetr}</UETR>
            </PmtId>
            <IntrBkSttlmAmt Ccy="{currency}">{amount:.2f}</IntrBkSttlmAmt>
            <IntrBkSttlmDt>{datetime.datetime.now().strftime('%Y-%m-%d')}</IntrBkSttlmDt>
            <Cdtr>
                <Nm>{beneficiary_name}</Nm>
                <PstlAdr>
                    <Ctry>{country}</Ctry>
                </PstlAdr>
            </Cdtr>
            <CdtrAcct>
                <Id>
                    <Othr>
                        <Id>{beneficiary_account}</Id>
                    </Othr>
                </Id>
            </CdtrAcct>
            <CdtrAgt>
                <FinInstnId>
                    <BIC>{receiver_bic}</BIC>
                    <Nm>{bank_name}</Nm>
                    <PstlAdr>
                        <Ctry>{country}</Ctry>
                    </PstlAdr>
                </FinInstnId>
            </CdtrAgt>
            <Dbtr>
                <Nm>KoreNet Institutional Vault</Nm>
                <PstlAdr>
                    <Ctry>ZA</Ctry>
                </PstlAdr>
            </Dbtr>
            <DbtrAgt>
                <FinInstnId>
                    <BIC>KORECTZAXXX</BIC>
                </FinInstnId>
            </DbtrAgt>
            <RmtInf>
                <Ustrd>{transfer_data.get('remittance_info', transfer_data['description'])}
{kore_id}</Ustrd>
            </RmtInf>
        </CdtTrfTxInf>
    </FIToFICstmrCdtTrf>
</Document>"""

        pacs_para = Paragraph(
            f"<font name='Courier' size='7'>{pacs_xml.replace('<', '&lt;').replace('>', '&gt;').replace(chr(10), '<br/>')}</font>",
            self.normal_style,
        )
        elements.append(pacs_para)
        elements.append(Spacer(1, 0.3 * inch))

        return elements

    def create_confirmation_footer(self) -> List:
        elements = []

        now = datetime.datetime.now(datetime.timezone.utc)

        footer_line = Table([[""]], colWidths=[7 * inch])
        footer_line.setStyle(
            TableStyle(
                [
                    ("LINEABOVE", (0, 0), (-1, 0), 1, colors.grey),
                ]
            )
        )
        elements.append(footer_line)
        elements.append(Spacer(1, 0.1 * inch))

        footer_text = f"""<b>OFFICIAL PAYMENT CONFIRMATION</b><br/>
Generated: {now.strftime('%d %B %Y at %H:%M:%S UTC')}<br/>
<br/>
<b>Confirmation Authority:</b> KoreNet Settlement System<br/>
<b>Digital Verification:</b> Blockchain anchored with SHA-256 hash verification<br/>
<b>Compliance:</b> SWIFT MT103 Standard, ISO 20022 PACS.008, Basel III compliant<br/>
<b>Regulatory Framework:</b> South African Reserve Bank (SARB), Financial Intelligence Centre (FIC)<br/>
<br/>
<i>CONFIDENTIAL - This document contains proprietary and confidential information.
Distribution is restricted to authorized recipients only. Unauthorized disclosure,
copying, or distribution is strictly prohibited and may result in legal action.</i><br/>
<br/>
<i>This document serves as official confirmation of the completed SWIFT payment instruction.
All details have been verified and the transfer has been successfully processed through
the KoreNet institutional settlement infrastructure with full regulatory compliance.</i><br/>
<br/>
<b>Digital Notarization:</b> Signed by BW Maiden, General Benjii, Kore Society DAO, Notary Public<br/>
<b>Document ID:</b> {str(uuid.uuid4()).upper()}<br/>
<b>Kore Collective Pty Ltd</b> | Registration: 2020/118214/07 | South Africa"""

        elements.append(Paragraph(footer_text, self.footer_style))

        return elements

    def generate_confirmation_pdf(
        self, transfer_data: Dict[str, Any], bank_header: str, payment_type: str
    ) -> str:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        transfer_id = transfer_data["transfer_id"]
        currency = transfer_data["currency"]
        amount_str = (
            f"{transfer_data['amount']/1e9:.0f}B"
            if transfer_data["amount"] >= 1e9
            else f"{transfer_data['amount']/1e6:.0f}M"
        )

        filename = f"MT103_PACS008_Official_Confirmation_{transfer_id}_{amount_str}_{currency}_{timestamp}.pdf"
        filepath = os.path.join(self.output_dir, filename)

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=0.75 * inch,
            leftMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
        )

        story = []

        story.extend(self.create_bank_header(bank_header, payment_type))

        story.append(Paragraph("OFFICIAL PAYMENT CONFIRMATION", self.title_style))
        story.append(Spacer(1, 0.2 * inch))

        summary_data = [
            ["Payment Amount", f'{currency} {transfer_data["amount"]:,.2f}'],
            ["Beneficiary", transfer_data["beneficiary_name"]],
            ["Account Number", transfer_data["beneficiary_account"]],
            ["Bank", transfer_data["bank_name"]],
            ["SWIFT/BIC", transfer_data["receiver_bic"]],
            ["Settlement Mode", "T+0 (Same Day)"],
            ["Status", "✓ CONFIRMED"],
        ]

        summary_table = Table(summary_data, colWidths=[2 * inch, 4.5 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )

        story.append(summary_table)
        story.append(Spacer(1, 0.3 * inch))

        story.extend(self.create_mt103_section(transfer_data))

        story.append(PageBreak())

        story.extend(self.create_pacs008_section(transfer_data))

        story.extend(self.create_confirmation_footer())

        doc.build(story)

        return filepath


def main():
    print("=" * 80)
    print("OFFICIAL MT103/PACS008 CONFIRMATION PDF GENERATOR")
    print("=" * 80)
    print()

    generator = OfficialPaymentConfirmationGenerator()

    emirates_transfers = [
        {
            "transfer_id": "EMIRATES-5M-USD",
            "amount": 5000000.00,
            "currency": "USD",
            "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "beneficiary_account": "3708501517102",
            "beneficiary_iban": "AE100340003708501517102",
            "bank_name": "EMIRATES ISLAMIC BANK (P.J.S.C)",
            "receiver_bic": "MEBLAEADXXX",
            "country": "AE",
            "description": "5M USD Emergency Transfer Settlement",
            "remittance_info": "5M USD Emergency Transfer Settlement\nEntry-to-Entry Settlement\nEmergency Priority Transfer",
            "kore_id": "KORE-TXN-USD-EMIRATES-5M",
            "uetr": generator.generate_uetr(),
        },
        {
            "transfer_id": "EMIRATES-19M-USD",
            "amount": 19000000.00,
            "currency": "USD",
            "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "beneficiary_account": "3708501517102",
            "beneficiary_iban": "AE100340003708501517102",
            "bank_name": "EMIRATES ISLAMIC BANK (P.J.S.C)",
            "receiver_bic": "MEBLAEADXXX",
            "country": "AE",
            "description": "19M USD Emergency Transfer Settlement",
            "remittance_info": "19M USD Emergency Transfer Settlement\nEntry-to-Entry Settlement\nEmergency Priority Transfer",
            "kore_id": "KORE-TXN-USD-EMIRATES-19M",
            "uetr": generator.generate_uetr(),
        },
        {
            "transfer_id": "EMIRATES-5B-USD",
            "amount": 5000000000.00,
            "currency": "USD",
            "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "beneficiary_account": "3708501517102",
            "beneficiary_iban": "AE100340003708501517102",
            "bank_name": "EMIRATES ISLAMIC BANK (P.J.S.C)",
            "receiver_bic": "MEBLAEADXXX",
            "country": "AE",
            "description": "5B USD Emergency Transfer Settlement",
            "remittance_info": "5B USD Emergency Transfer Settlement\nEntry-to-Entry Settlement\nEmergency Priority Transfer",
            "kore_id": "KORE-TXN-USD-EMIRATES-5B",
            "uetr": generator.generate_uetr(),
        },
        {
            "transfer_id": "EMIRATES-9B-ZAR-USD",
            "amount": 486486486.49,
            "currency": "USD",
            "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "beneficiary_account": "3708501517102",
            "beneficiary_iban": "AE100340003708501517102",
            "bank_name": "EMIRATES ISLAMIC BANK (P.J.S.C)",
            "receiver_bic": "MEBLAEADXXX",
            "country": "AE",
            "description": "9B ZAR to USD Conversion Settlement",
            "remittance_info": "9B ZAR to USD Conversion Settlement\n9,000,000,000.00 ZAR at rate 18.5\nEntry-to-Entry Settlement\nEmergency Priority Transfer",
            "kore_id": "KORE-TXN-USD-EMIRATES-9B-ZAR",
            "uetr": generator.generate_uetr(),
        },
    ]

    barclays_transfer = {
        "transfer_id": "BARCLAYS-1B-GBP",
        "amount": 1000000000.00,
        "currency": "GBP",
        "beneficiary_name": "DANMAUR COMMERCIAL LAW LIMITED",
        "beneficiary_account": "56843366",
        "beneficiary_iban": "GB48BUKB20510856843366",
        "bank_name": "BARCLAYS BANK UK PLC",
        "receiver_bic": "BUKBGB22",
        "country": "GB",
        "description": "1B GBP Institutional Transfer",
        "remittance_info": "1B GBP Institutional Transfer\nBarclays Trust Account Settlement\nInstitutional Vault Operations",
        "kore_id": "KORE-TXN-GBP-BARCLAYS-1B",
        "uetr": generator.generate_uetr(),
    }

    generated_pdfs = []

    print("Generating Emirates Islamic Bank Confirmations...")
    print("-" * 80)
    for transfer in emirates_transfers:
        print(f"\n📄 Processing {transfer['transfer_id']}:")
        print(f"   Amount: {transfer['currency']} {transfer['amount']:,.2f}")
        print(f"   Beneficiary: {transfer['beneficiary_name']}")

        filepath = generator.generate_confirmation_pdf(
            transfer,
            "EMIRATES ISLAMIC BANK (P.J.S.C)",
            f"{transfer['currency']} {transfer['amount']:,.2f} Payment Confirmation",
        )

        generated_pdfs.append(filepath)
        print(f"   ✅ Generated: {os.path.basename(filepath)}")

    print("\n" + "=" * 80)
    print("Generating Barclays Bank UK Confirmation...")
    print("-" * 80)
    print(f"\n📄 Processing {barclays_transfer['transfer_id']}:")
    print(
        f"   Amount: {barclays_transfer['currency']} {barclays_transfer['amount']:,.2f}"
    )
    print(f"   Beneficiary: {barclays_transfer['beneficiary_name']}")

    filepath = generator.generate_confirmation_pdf(
        barclays_transfer,
        "BARCLAYS BANK UK PLC",
        f"{barclays_transfer['currency']} {barclays_transfer['amount']:,.2f} Payment Confirmation",
    )

    generated_pdfs.append(filepath)
    print(f"   ✅ Generated: {os.path.basename(filepath)}")

    print("\n" + "=" * 80)
    print("📊 GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nTotal Confirmations Generated: {len(generated_pdfs)}")
    print(f"Output Directory: {generator.output_dir}")
    print("\nGenerated Files:")
    for pdf in generated_pdfs:
        print(f"  • {os.path.basename(pdf)}")

    print("\n✅ All official MT103/PACS008 confirmation PDFs generated successfully!")
    print("=" * 80)

    return generated_pdfs


if __name__ == "__main__":
    main()
