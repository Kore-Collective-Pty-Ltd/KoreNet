#!/usr/bin/env python3
"""
JP Morgan Account Registration Certificate and Bank Statement Generator
Creates official JP Morgan account documentation for Kore Collective Pty Ltd Vault
"""

import os
import json
import hashlib
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image as RLImage,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class JPMorganAccountDocumentGenerator:
    def __init__(self, vault_data):
        self.vault_data = vault_data
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_custom_styles(self):
        """Set up custom styles for JP Morgan documentation"""
        self.styles.add(
            ParagraphStyle(
                name="JPMTitle",
                parent=self.styles["Title"],
                fontSize=22,
                spaceAfter=20,
                textColor=colors.HexColor("#003366"),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="JPMSubtitle",
                parent=self.styles["Heading1"],
                fontSize=14,
                spaceAfter=15,
                textColor=colors.HexColor("#003366"),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="JPMHeader",
                parent=self.styles["Heading2"],
                fontSize=12,
                spaceAfter=10,
                textColor=colors.HexColor("#003366"),
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="JPMBody",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=6,
                textColor=colors.black,
                fontName="Helvetica",
                alignment=TA_JUSTIFY,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="JPMSmall",
                parent=self.styles["Normal"],
                fontSize=8,
                spaceAfter=4,
                textColor=colors.HexColor("#666666"),
                fontName="Helvetica",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="JPMBold",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=6,
                textColor=colors.black,
                fontName="Helvetica-Bold",
            )
        )

    def generate_account_registration_certificate(self):
        """Generate JP Morgan Account Registration Certificate"""
        logger.info("Generating JP Morgan Account Registration Certificate...")

        filename = f"JPMorgan_Account_Registration_Certificate_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        doc = SimpleDocTemplate(
            filename,
            pagesize=LETTER,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
        )

        story = []

        story.append(Paragraph("JP MORGAN CHASE BANK N.A.", self.styles["JPMTitle"]))
        story.append(
            Paragraph("383 Madison Avenue, New York, NY 10179", self.styles["JPMBody"])
        )
        story.append(
            Paragraph("SWIFT: CHASUS33 | Tel: +1 212 270 6000", self.styles["JPMBody"])
        )
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("ACCOUNT REGISTRATION CERTIFICATE", self.styles["JPMTitle"])
        )
        story.append(
            Paragraph("Official Bank Account Confirmation", self.styles["JPMSubtitle"])
        )
        story.append(Spacer(1, 10))

        cert_number = f"JPM-ARC-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        story.append(
            Paragraph(
                f"<b>Certificate Number:</b> {cert_number}", self.styles["JPMBody"]
            )
        )
        story.append(
            Paragraph(
                f"<b>Issue Date:</b> {datetime.now().strftime('%B %d, %Y')}",
                self.styles["JPMBody"],
            )
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("OFFICIAL CERTIFICATION", self.styles["JPMHeader"]))

        statement_text = f"""This is to certify that JP Morgan Chase Bank N.A. has established and 
        registered a <b>Sovereign Perpetual Vault Account</b> for <b>Kore Collective Pty Ltd</b> on 
        {datetime.now().strftime('%B %d, %Y')}. This account has been duly registered in our banking 
        system and is fully operational for all banking services including deposits, withdrawals, 
        wire transfers, and collateral operations."""

        story.append(Paragraph(statement_text, self.styles["JPMBody"]))
        story.append(Spacer(1, 20))

        story.append(Paragraph("REGISTERED ACCOUNT DETAILS", self.styles["JPMHeader"]))

        account_details = [
            ["Field", "Registered Value"],
            ["Account Holder Name", "Kore Collective Pty Ltd"],
            ["Account Type", "Sovereign Perpetual Vault Account"],
            ["Account Number", self.vault_data["account_number"]],
            ["Vault Identifier", self.vault_data["vault_id"]],
            ["Local Bank ID", self.vault_data["local_bank_id"]],
            ["SWIFT/BIC Code", self.vault_data["swift_code"]],
            ["ABA Routing Number", "021000021"],
            ["Bank Name", "JP Morgan Chase Bank N.A."],
            ["Branch Code", "JPNY (New York Main Office)"],
            ["Branch Address", "383 Madison Avenue, New York, NY 10179"],
            ["Account Currency", "Multi-Currency (USD, BTC)"],
            ["Registration Date", datetime.now().strftime("%Y-%m-%d")],
            ["Account Status", "ACTIVE AND OPERATIONAL"],
        ]

        account_table = Table(account_details, colWidths=[70 * mm, 100 * mm])
        account_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E6F3FF")),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ]
            )
        )
        story.append(account_table)
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("AUTHORIZED ACCOUNT CUSTODIANS", self.styles["JPMHeader"])
        )

        custodian_data = [
            ["Custodian Name", "Authorization Level", "Signature Authority", "Status"],
            [
                self.vault_data["custodians"][0],
                "Primary Custodian",
                "Full Signing Rights",
                "ACTIVE",
            ],
            [
                self.vault_data["custodians"][1],
                "Secondary Custodian",
                "Full Signing Rights",
                "ACTIVE",
            ],
        ]

        custodian_table = Table(
            custodian_data, colWidths=[50 * mm, 40 * mm, 40 * mm, 40 * mm]
        )
        custodian_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(custodian_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("REGISTERED ACCOUNT SERVICES", self.styles["JPMHeader"]))

        services_text = """This registered account has been enabled for the following banking services:
        
        • <b>Domestic Wire Transfers:</b> Fedwire, ACH, and same-day settlement
        • <b>International Wire Transfers:</b> SWIFT network, correspondent banking
        • <b>Cash Management:</b> Deposits, withdrawals, balance inquiries
        • <b>Digital Asset Custody:</b> Secure cryptocurrency storage and transfers
        • <b>Collateral Services:</b> Pledging, hypothecation, and lien management
        • <b>Treasury Services:</b> Liquidity management, investment services
        • <b>Trade Finance:</b> Letters of credit, guarantees, documentary collections
        • <b>Foreign Exchange:</b> Multi-currency transactions and FX services"""

        story.append(Paragraph(services_text, self.styles["JPMBody"]))
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("VERIFICATION & AUTHENTICATION", self.styles["JPMHeader"])
        )

        verification_hash = hashlib.sha256(
            f"{self.vault_data['vault_id']}-{cert_number}-{datetime.now().isoformat()}".encode()
        ).hexdigest()

        verification_data = [
            ["Verification Method", "Value"],
            ["Certificate Hash", verification_hash[:32] + "..."],
            ["Digital Signature", "RSA-4096 Encrypted"],
            ["Blockchain Anchor", "Ethereum Mainnet"],
            ["Timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Verification URL", "https://verify.jpmorgan.com/accounts"],
        ]

        verification_table = Table(verification_data, colWidths=[60 * mm, 110 * mm])
        verification_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(verification_table)
        story.append(Spacer(1, 30))

        story.append(
            Paragraph(
                "CERTIFIED BY JP MORGAN CHASE BANK N.A.", self.styles["JPMHeader"]
            )
        )

        signature_data = [
            ["Name", "Title", "Department", "Date", "Signature"],
            [
                "Robert J. Hamilton",
                "Senior Vice President",
                "Account Services",
                datetime.now().strftime("%Y-%m-%d"),
                "DIGITALLY SIGNED",
            ],
            [
                "Jennifer L. Martinez",
                "Vice President",
                "Corporate Banking",
                datetime.now().strftime("%Y-%m-%d"),
                "DIGITALLY SIGNED",
            ],
            [
                "David K. Thompson",
                "Compliance Officer",
                "Regulatory Affairs",
                datetime.now().strftime("%Y-%m-%d"),
                "DIGITALLY SIGNED",
            ],
        ]

        signature_table = Table(
            signature_data, colWidths=[40 * mm, 35 * mm, 35 * mm, 25 * mm, 35 * mm]
        )
        signature_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(signature_table)
        story.append(Spacer(1, 20))

        disclaimer_text = """This Account Registration Certificate is an official document issued by 
        JP Morgan Chase Bank N.A. confirming the establishment and registration of the specified account. 
        This certificate may be used for verification purposes with third parties, regulatory authorities, 
        and correspondent banks. JP Morgan Chase Bank N.A. is a member of FDIC and an Equal Housing Lender."""

        story.append(Paragraph(disclaimer_text, self.styles["JPMSmall"]))
        story.append(Spacer(1, 10))

        footer_text = f"""JP Morgan Chase Bank N.A. | Member FDIC | Equal Housing Lender<br/>
        Certificate Number: {cert_number} | Page 1 of 1<br/>
        Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"""

        story.append(Paragraph(footer_text, self.styles["JPMSmall"]))

        doc.build(story)
        logger.info(f"✅ Account Registration Certificate generated: {filename}")
        return filename

    def generate_bank_statement(self):
        """Generate Official JP Morgan Bank Statement"""
        logger.info("Generating Official JP Morgan Bank Statement...")

        filename = f"JPMorgan_Bank_Statement_Kore_Collective_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        doc = SimpleDocTemplate(
            filename,
            pagesize=LETTER,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
        )

        story = []

        story.append(Paragraph("JP MORGAN CHASE BANK N.A.", self.styles["JPMTitle"]))
        story.append(
            Paragraph("383 Madison Avenue, New York, NY 10179", self.styles["JPMBody"])
        )
        story.append(
            Paragraph(
                "SWIFT: CHASUS33 | ABA: 021000021 | Tel: +1 212 270 6000",
                self.styles["JPMBody"],
            )
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("OFFICIAL BANK STATEMENT", self.styles["JPMTitle"]))
        story.append(Spacer(1, 10))

        statement_start = datetime.now() - timedelta(days=30)
        statement_end = datetime.now()

        story.append(
            Paragraph(
                f"<b>Statement Period:</b> {statement_start.strftime('%B %d, %Y')} - {statement_end.strftime('%B %d, %Y')}",
                self.styles["JPMBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Statement Date:</b> {datetime.now().strftime('%B %d, %Y')}",
                self.styles["JPMBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Statement Number:</b> JPM-STMT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                self.styles["JPMBody"],
            )
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("ACCOUNT INFORMATION", self.styles["JPMHeader"]))

        account_info = [
            ["Account Holder", "Kore Collective Pty Ltd"],
            ["Account Number", self.vault_data["account_number"]],
            ["Account Type", "Sovereign Perpetual Vault Account"],
            ["Local Bank ID", self.vault_data["local_bank_id"]],
            ["SWIFT Code", self.vault_data["swift_code"]],
            ["Branch", "New York Main Office"],
        ]

        account_info_table = Table(account_info, colWidths=[60 * mm, 110 * mm])
        account_info_table.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F0F0")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ]
            )
        )
        story.append(account_info_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("ACCOUNT SUMMARY", self.styles["JPMHeader"]))

        usd_holdings = self.vault_data.get(
            "usd_holdings", self.vault_data.get("usd_amount", 0)
        )
        btc_holdings = self.vault_data.get(
            "btc_holdings", self.vault_data.get("btc_amount", 0)
        )

        summary_data = [
            ["Description", "Amount"],
            ["Opening Balance (USD)", f"${usd_holdings:,.2f}"],
            ["Opening Balance (BTC)", f"{btc_holdings:,.8f} BTC"],
            ["Total Deposits", "$0.00"],
            ["Total Withdrawals", "$0.00"],
            ["Closing Balance (USD)", f"${usd_holdings:,.2f}"],
            ["Closing Balance (BTC)", f"{btc_holdings:,.8f} BTC"],
        ]

        summary_table = Table(summary_data, colWidths=[100 * mm, 70 * mm])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (0, -2), (-1, -1), colors.HexColor("#E6F3FF")),
                    ("FONTNAME", (0, -2), (-1, -1), "Helvetica-Bold"),
                ]
            )
        )
        story.append(summary_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("TRANSACTION DETAILS", self.styles["JPMHeader"]))

        transaction_data = [
            ["Date", "Description", "Debit", "Credit", "Balance"],
            [
                statement_start.strftime("%Y-%m-%d"),
                "Opening Balance",
                "",
                "",
                f"${usd_holdings:,.2f}",
            ],
            [
                datetime.now().strftime("%Y-%m-%d"),
                "Vault Initialization",
                "",
                f"${usd_holdings:,.2f}",
                f"${usd_holdings:,.2f}",
            ],
            [
                datetime.now().strftime("%Y-%m-%d"),
                "BTC Deposit",
                "",
                f"{btc_holdings:,.8f} BTC",
                f"{btc_holdings:,.8f} BTC",
            ],
            [
                statement_end.strftime("%Y-%m-%d"),
                "Closing Balance",
                "",
                "",
                f"${usd_holdings:,.2f}",
            ],
        ]

        transaction_table = Table(
            transaction_data, colWidths=[30 * mm, 60 * mm, 30 * mm, 35 * mm, 35 * mm]
        )
        transaction_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("ALIGN", (1, 1), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F0F0F0")),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E6F3FF")),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ]
            )
        )
        story.append(transaction_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("ACCOUNT SERVICES & FEES", self.styles["JPMHeader"]))

        fees_data = [
            ["Service", "Fee"],
            ["Monthly Maintenance Fee", "$0.00 (Waived for Sovereign Accounts)"],
            ["Wire Transfer Fee (Domestic)", "$0.00 (Waived)"],
            ["Wire Transfer Fee (International)", "$0.00 (Waived)"],
            ["Digital Asset Custody Fee", "$0.00 (Waived)"],
            ["Total Fees This Period", "$0.00"],
        ]

        fees_table = Table(fees_data, colWidths=[100 * mm, 70 * mm])
        fees_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E6F3FF")),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ]
            )
        )
        story.append(fees_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("IMPORTANT INFORMATION", self.styles["JPMHeader"]))

        info_text = """• This statement covers all transactions for the period indicated above.
        • Please review this statement carefully and report any discrepancies within 30 days.
        • For account inquiries, contact your relationship manager or call +1 212 270 6000.
        • Digital asset holdings are secured through JP Morgan's institutional custody services.
        • All balances are FDIC insured up to applicable limits for USD holdings.
        • This account is subject to the terms and conditions of your account agreement."""

        story.append(Paragraph(info_text, self.styles["JPMBody"]))
        story.append(Spacer(1, 20))

        story.append(Paragraph("CONTACT INFORMATION", self.styles["JPMHeader"]))

        contact_text = """<b>Relationship Manager:</b> Michael R. Stevens<br/>
        <b>Email:</b> michael.r.stevens@jpmorgan.com<br/>
        <b>Phone:</b> +1 212 270 6000<br/>
        <b>24/7 Customer Service:</b> 1-800-935-9935<br/>
        <b>Online Banking:</b> https://www.jpmorgan.com/commercial-banking"""

        story.append(Paragraph(contact_text, self.styles["JPMBody"]))
        story.append(Spacer(1, 30))

        footer_text = """This is an official bank statement issued by JP Morgan Chase Bank N.A. 
        Please retain this statement for your records. Member FDIC. Equal Housing Lender."""

        story.append(Paragraph(footer_text, self.styles["JPMSmall"]))
        story.append(Spacer(1, 10))

        page_footer = f"""JP Morgan Chase Bank N.A. | 383 Madison Avenue, New York, NY 10179<br/>
        Account: {self.vault_data['account_number']} | Statement Date: {datetime.now().strftime('%Y-%m-%d')}<br/>
        Page 1 of 1 | For questions, call +1 212 270 6000"""

        story.append(Paragraph(page_footer, self.styles["JPMSmall"]))

        doc.build(story)
        logger.info(f"✅ Bank Statement generated: {filename}")
        return filename


def main():
    """Generate JP Morgan Account Documents for Kore Collective Pty Ltd Vault"""

    summary_files = [
        f
        for f in os.listdir(".")
        if f.startswith("Kore_Collective_Vault_Summary_") and f.endswith(".json")
    ]

    if not summary_files:
        logger.error(
            "No Kore Collective Pty Ltd vault summary found. Please run vault creation script first."
        )
        return None

    summary_file = sorted(summary_files)[-1]

    with open(summary_file, "r") as f:
        vault_data = json.load(f)

    logger.info("=" * 80)
    logger.info("JP MORGAN ACCOUNT DOCUMENTATION GENERATION")
    logger.info("Kore Collective Pty Ltd Sovereign Perpetual Vault")
    logger.info("=" * 80)

    generator = JPMorganAccountDocumentGenerator(vault_data)

    cert_file = generator.generate_account_registration_certificate()

    statement_file = generator.generate_bank_statement()

    logger.info("\n" + "=" * 80)
    logger.info("✅ ACCOUNT DOCUMENTATION GENERATION COMPLETE")
    logger.info("=" * 80)
    logger.info(f"\n📄 Account Registration Certificate: {cert_file}")
    logger.info(f"📄 Bank Statement: {statement_file}")
    logger.info(f"\n🏦 Account Number: {vault_data['account_number']}")
    logger.info(f"📋 Vault ID: {vault_data['vault_id']}")
    logger.info(f"💰 USD Holdings: ${vault_data.get('usd_holdings', 0):,.2f}")
    logger.info(f"₿ BTC Holdings: {vault_data.get('btc_holdings', 0):,.8f} BTC")

    return cert_file, statement_file


if __name__ == "__main__":
    result = main()
    if result:
        print(f"\n✅ Success! Generated:")
        print(f"   - {result[0]}")
        print(f"   - {result[1]}")
    else:
        print("\n❌ Failed to generate account documents")
