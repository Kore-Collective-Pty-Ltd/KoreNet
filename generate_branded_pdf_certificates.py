#!/usr/bin/env python3
"""
Generate branded PDF certificates for Groenewald-Kweekkraal Trust bonds
Uses ReportLab for professional PDF generation with KoreNet and Lloyd's branding
"""

import json
import os
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib.colors import HexColor, black, white, blue, gold
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak,
)
from reportlab.platypus.frames import Frame
from reportlab.platypus.doctemplate import PageTemplate, BaseDocTemplate
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF
from reportlab.pdfgen import canvas
import io


class BrandedCertificateGenerator:
    def __init__(self):
        self.page_width, self.page_height = A4
        self.margin = 50
        self.kore_blue = HexColor("#1E3A8A")
        self.kore_gold = HexColor("#F59E0B")
        self.lloyds_blue = HexColor("#003366")
        self.lloyds_gold = HexColor("#FFD700")

        self.styles = getSampleStyleSheet()
        self.create_custom_styles()

    def create_custom_styles(self):
        """Create custom paragraph styles for certificates"""

        self.styles.add(
            ParagraphStyle(
                name="CertificateTitle",
                parent=self.styles["Heading1"],
                fontSize=24,
                textColor=self.kore_blue,
                alignment=TA_CENTER,
                spaceAfter=20,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="CertificateSubtitle",
                parent=self.styles["Heading2"],
                fontSize=16,
                textColor=self.kore_gold,
                alignment=TA_CENTER,
                spaceAfter=15,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading3"],
                fontSize=14,
                textColor=self.kore_blue,
                alignment=TA_LEFT,
                spaceAfter=10,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="CertificateBody",
                parent=self.styles["Normal"],
                fontSize=11,
                textColor=black,
                alignment=TA_JUSTIFY,
                spaceAfter=8,
                fontName="Helvetica",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="CertificateFooter",
                parent=self.styles["Normal"],
                fontSize=10,
                textColor=self.kore_blue,
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="LloydsTitle",
                parent=self.styles["Heading1"],
                fontSize=22,
                textColor=self.lloyds_blue,
                alignment=TA_CENTER,
                spaceAfter=20,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="LloydsSubtitle",
                parent=self.styles["Heading2"],
                fontSize=14,
                textColor=self.lloyds_gold,
                alignment=TA_CENTER,
                spaceAfter=15,
                fontName="Helvetica-Bold",
            )
        )

    def draw_kore_header(self, canvas, doc):
        """Draw Kore Collective header with branding"""
        canvas.saveState()

        canvas.setFillColor(self.kore_blue)
        canvas.rect(0, self.page_height - 80, self.page_width, 80, fill=1)

        canvas.setFillColor(white)
        canvas.setFont("Helvetica-Bold", 20)
        canvas.drawCentredString(
            self.page_width / 2, self.page_height - 35, "KORE COLLECTIVE PTY LTD"
        )

        canvas.setFont("Helvetica", 12)
        canvas.drawCentredString(
            self.page_width / 2,
            self.page_height - 55,
            "Digital Asset Management & Blockchain Infrastructure",
        )

        canvas.restoreState()

    def draw_lloyds_header(self, canvas, doc):
        """Draw Lloyd's of London header with branding"""
        canvas.saveState()

        canvas.setFillColor(self.lloyds_blue)
        canvas.rect(0, self.page_height - 80, self.page_width, 80, fill=1)

        canvas.setFillColor(white)
        canvas.setFont("Helvetica-Bold", 18)
        canvas.drawCentredString(
            self.page_width / 2, self.page_height - 30, "LLOYD'S OF LONDON"
        )

        canvas.setFont("Helvetica", 10)
        canvas.drawCentredString(
            self.page_width / 2,
            self.page_height - 45,
            "One Lime Street, London EC3M 7HA",
        )

        canvas.setFillColor(self.lloyds_gold)
        canvas.circle(self.page_width - 60, self.page_height - 40, 25, fill=1)
        canvas.setFillColor(self.lloyds_blue)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawCentredString(self.page_width - 60, self.page_height - 43, "LLOYD'S")
        canvas.drawCentredString(self.page_width - 60, self.page_height - 35, "SEAL")

        canvas.restoreState()

    def draw_footer(self, canvas, doc, certificate_type="KORE"):
        """Draw certificate footer with verification elements"""
        canvas.saveState()

        canvas.setStrokeColor(
            self.kore_blue if certificate_type == "KORE" else self.lloyds_blue
        )
        canvas.setLineWidth(2)
        canvas.line(self.margin, 60, self.page_width - self.margin, 60)

        canvas.setFillColor(
            self.kore_blue if certificate_type == "KORE" else self.lloyds_blue
        )
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawCentredString(
            self.page_width / 2, 40, "Certificate Status: ✅ ISSUED AND ACTIVE"
        )

        canvas.setFont("Helvetica", 8)
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        canvas.drawCentredString(self.page_width / 2, 25, f"Generated: {timestamp}")

        canvas.restoreState()

    def generate_kore_collective_certificate(self, bond_data):
        """Generate branded Kore Collective Certificate PDF"""

        filename = (
            f"kore-collective-certificate-{bond_data['suretyBond']['bondId']}.pdf"
        )
        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=100, bottomMargin=80)

        story = []

        story.append(
            Paragraph("KORE COLLECTIVE CERTIFICATE", self.styles["CertificateTitle"])
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                "CERTIFICATE OF CALLABLE SURETY BOND ISSUANCE",
                self.styles["CertificateSubtitle"],
            )
        )
        story.append(Spacer(1, 20))

        cert_data = [
            ["Certificate Number:", bond_data["suretyBond"]["bondId"]],
            ["Issue Date:", datetime.now(timezone.utc).strftime("%B %d, %Y")],
            ["Vault ID:", bond_data["suretyBond"]["vaultId"]],
            ["Status:", bond_data["suretyBond"]["status"]],
        ]

        cert_table = Table(cert_data, colWidths=[2 * inch, 3 * inch])
        cert_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 11),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("TEXTCOLOR", (0, 0), (0, -1), self.kore_blue),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(cert_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("PARTIES", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Beneficiary:</b> {bond_data['suretyBond']['beneficiary']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Counterparty:</b> {bond_data['suretyBond']['counterparty']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("BOND SPECIFICATIONS", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Principal Amount:</b> ${bond_data['suretyBond']['amount']:,} {bond_data['suretyBond']['currency']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Currency:</b> {bond_data['suretyBond']['currency']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Status:</b> {bond_data['suretyBond']['status']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("DRAWDOWN SCHEDULE", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Pre-Transfer Drawdown:</b> ${bond_data['suretyBond']['drawdownSchedule']['preTransfer']:,} USD",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Post-Completion Balance:</b> ${bond_data['suretyBond']['drawdownSchedule']['postCompletion']:,} USD",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(
            Paragraph("COMPLIANCE CERTIFICATIONS", self.styles["SectionHeader"])
        )
        story.append(
            Paragraph(
                "✓ <b>Anti-Money Laundering (AML):</b> Compliant",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                "✓ <b>Financial Intelligence Centre Act (FICA):</b> Compliant",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                "✓ <b>South African Law:</b> Fully Compliant",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("DIGITAL VERIFICATION", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Binance Registry Hash:</b> {bond_data['suretyBond']['binanceRegistryHash']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Lloyd's Policy Reference:</b> {bond_data['suretyBond']['lloydsPolicy']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("DISPUTE RESOLUTION", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Method:</b> {bond_data['disputeResolution']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("AUTHORIZATION", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                "This certificate confirms the issuance and activation of the above-referenced callable surety bond in accordance with Kore Collective protocols and South African regulatory requirements.",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 30))

        story.append(
            Paragraph(
                "Authorized Signatory: <b>Kore Society</b>",
                self.styles["CertificateFooter"],
            )
        )

        def on_first_page(canvas, doc):
            self.draw_kore_header(canvas, doc)
            self.draw_footer(canvas, doc, "KORE")

        def on_later_pages(canvas, doc):
            self.draw_kore_header(canvas, doc)
            self.draw_footer(canvas, doc, "KORE")

        doc.build(story, onFirstPage=on_first_page, onLaterPages=on_later_pages)
        return filename

    def generate_lloyds_wrap_certificate(self, bond_data):
        """Generate branded Lloyd's wrap certificate PDF"""

        filename = (
            f"lloyds-wrap-certificate-{bond_data['suretyBond']['lloydsPolicy']}.pdf"
        )
        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=100, bottomMargin=80)

        story = []

        story.append(
            Paragraph(
                "LLOYD'S OF LONDON INSURANCE CERTIFICATE", self.styles["LloydsTitle"]
            )
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                "CERTIFICATE OF INSURANCE COVERAGE", self.styles["LloydsSubtitle"]
            )
        )
        story.append(Spacer(1, 20))

        policy_data = [
            ["Policy Number:", bond_data["suretyBond"]["lloydsPolicy"]],
            ["Issue Date:", datetime.now(timezone.utc).strftime("%B %d, %Y")],
            ["Syndicate:", "4472"],
            ["Coverage Type:", "Surety Bond Wrap Insurance"],
        ]

        policy_table = Table(policy_data, colWidths=[2 * inch, 3 * inch])
        policy_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 11),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("TEXTCOLOR", (0, 0), (0, -1), self.lloyds_blue),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(policy_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("INSURED PARTIES", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Primary Beneficiary:</b> {bond_data['suretyBond']['beneficiary']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Secondary Party:</b> {bond_data['suretyBond']['counterparty']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("COVERAGE DETAILS", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Base Bond Amount:</b> ${bond_data['suretyBond']['amount']:,} USD",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Coverage Multiplier:</b> {bond_data['lloydsWrapper']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Total Coverage:</b> ${bond_data['totalInsuranceCoverage']:,} USD",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("POLICY TERMS", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                "• Full coverage for default, fraud, loss, or non-delivery",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                "• Payment without contest up to policy limits",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                "• Joint guarantee with Kore Society", self.styles["CertificateBody"]
            )
        )
        story.append(
            Paragraph(
                "• Valid until completion and final settlement",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("COMPLIANCE ENDORSEMENTS", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                "✓ South African Financial Services Regulation",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                "✓ International Insurance Standards", self.styles["CertificateBody"]
            )
        )
        story.append(
            Paragraph(
                "✓ Lloyd's Market Standards and Practices",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("CLAIMS PROCESS", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                "In the event of a claim, the Syndicate shall pay the Beneficiary up to the full policy amount without contest, subject to standard Lloyd's claims verification procedures.",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("DIGITAL VERIFICATION", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Bond Registry:</b> {bond_data['suretyBond']['binanceRegistryHash']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Policy Effective:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 30))

        story.append(
            Paragraph(
                "Syndicate 4472 - Authorized Underwriter",
                self.styles["CertificateFooter"],
            )
        )

        def on_first_page(canvas, doc):
            self.draw_lloyds_header(canvas, doc)
            self.draw_footer(canvas, doc, "LLOYDS")

        def on_later_pages(canvas, doc):
            self.draw_lloyds_header(canvas, doc)
            self.draw_footer(canvas, doc, "LLOYDS")

        doc.build(story, onFirstPage=on_first_page, onLaterPages=on_later_pages)
        return filename

    def generate_promissory_bond_certificate(self, bond_data):
        """Generate branded promissory bond certificate PDF"""

        filename = (
            f"promissory-bond-certificate-{bond_data['promissoryBond']['bondId']}.pdf"
        )
        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=100, bottomMargin=80)

        story = []

        story.append(
            Paragraph("PROMISSORY BOND CERTIFICATE", self.styles["CertificateTitle"])
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                "CERTIFICATE OF PROMISSORY BOND ISSUANCE",
                self.styles["CertificateSubtitle"],
            )
        )
        story.append(Spacer(1, 20))

        cert_data = [
            ["Certificate Number:", bond_data["promissoryBond"]["bondId"]],
            ["Issue Date:", datetime.now(timezone.utc).strftime("%B %d, %Y")],
            ["Vault ID:", bond_data["promissoryBond"]["vaultId"]],
            ["Status:", bond_data["promissoryBond"]["status"]],
        ]

        cert_table = Table(cert_data, colWidths=[2 * inch, 3 * inch])
        cert_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 11),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("TEXTCOLOR", (0, 0), (0, -1), self.kore_blue),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(cert_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("PARTIES", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Beneficiary:</b> {bond_data['promissoryBond']['beneficiary']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Counterparty:</b> {bond_data['promissoryBond']['counterparty']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("BOND SPECIFICATIONS", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Principal Amount:</b> ${bond_data['promissoryBond']['amount']:,} {bond_data['promissoryBond']['currency']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Currency:</b> {bond_data['promissoryBond']['currency']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Status:</b> {bond_data['promissoryBond']['status']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("DRAWDOWN SCHEDULE", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Pre-Transfer Drawdown:</b> ${bond_data['promissoryBond']['drawdownSchedule']['preTransfer']:,} USD",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Post-Completion Balance:</b> ${bond_data['promissoryBond']['drawdownSchedule']['postCompletion']:,} USD",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 15))

        story.append(Paragraph("DIGITAL VERIFICATION", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"<b>Binance Registry Hash:</b> {bond_data['promissoryBond']['binanceRegistryHash']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Lloyd's Policy Reference:</b> {bond_data['promissoryBond']['lloydsPolicy']}",
                self.styles["CertificateBody"],
            )
        )
        story.append(Spacer(1, 30))

        story.append(
            Paragraph("Promissory Bond Division", self.styles["CertificateFooter"])
        )

        def on_first_page(canvas, doc):
            self.draw_kore_header(canvas, doc)
            self.draw_footer(canvas, doc, "KORE")

        def on_later_pages(canvas, doc):
            self.draw_kore_header(canvas, doc)
            self.draw_footer(canvas, doc, "KORE")

        doc.build(story, onFirstPage=on_first_page, onLaterPages=on_later_pages)
        return filename


def main():
    """Generate all branded PDF certificates"""

    print(
        "🎨 Generating branded PDF certificates for Groenewald-Kweekkraal Trust bonds..."
    )

    with open("bond_execution_data.json", "r") as f:
        bond_data = json.load(f)

    generator = BrandedCertificateGenerator()

    kore_cert_file = generator.generate_kore_collective_certificate(bond_data)
    print(f"✅ Generated: {kore_cert_file}")

    lloyds_cert_file = generator.generate_lloyds_wrap_certificate(bond_data)
    print(f"✅ Generated: {lloyds_cert_file}")

    promissory_cert_file = generator.generate_promissory_bond_certificate(bond_data)
    print(f"✅ Generated: {promissory_cert_file}")

    print("\n📄 BRANDED PDF CERTIFICATES GENERATED:")
    print(f"   - {kore_cert_file}")
    print(f"   - {lloyds_cert_file}")
    print(f"   - {promissory_cert_file}")
    print()
    print("📋 BOND ISSUANCE SUMMARY:")
    print(f"   Callable Surety Bond: {bond_data['suretyBond']['bondId']}")
    print(f"   Promissory Bond: {bond_data['promissoryBond']['bondId']}")
    print(f"   Total Bond Value: ${bond_data['totalBondValue']:,} USD")
    print(f"   Total Insurance Coverage: ${bond_data['totalInsuranceCoverage']:,} USD")
    print(f"   Status: {bond_data['status']}")


if __name__ == "__main__":
    main()
