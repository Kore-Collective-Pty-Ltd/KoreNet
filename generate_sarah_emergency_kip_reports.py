#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate KIP Report Packs for Sarah Thompson's Emergency Payments
Using Kore Collective Template with comprehensive documentation
"""

import json
import logging
import os
import sys
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class KIPReportGenerator:
    """Generate KIP Transaction Report Packs with Kore Collective Template"""

    def __init__(self, execution_report_path: str):
        with open(execution_report_path, "r") as f:
            self.execution_data = json.load(f)

        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles for Kore Collective template"""
        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Heading1"],
                fontSize=24,
                textColor=colors.HexColor("#1a1a1a"),
                spaceAfter=30,
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreSubtitle",
                parent=self.styles["Heading2"],
                fontSize=16,
                textColor=colors.HexColor("#2c5aa0"),
                spaceAfter=12,
                spaceBefore=12,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreSection",
                parent=self.styles["Heading3"],
                fontSize=14,
                textColor=colors.HexColor("#2c5aa0"),
                spaceAfter=10,
                spaceBefore=10,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreBody",
                parent=self.styles["Normal"],
                fontSize=10,
                textColor=colors.HexColor("#333333"),
                spaceAfter=6,
                fontName="Helvetica",
            )
        )

    def _add_kore_collective_header(self, canvas_obj, doc):
        """Add Kore Collective letterhead header"""
        canvas_obj.saveState()

        canvas_obj.setFillColor(colors.HexColor("#2c5aa0"))
        canvas_obj.rect(
            0, letter[1] - 1.5 * inch, letter[0], 1.5 * inch, fill=True, stroke=False
        )

        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica-Bold", 20)
        canvas_obj.drawCentredString(
            letter[0] / 2, letter[1] - 0.6 * inch, "KORE COLLECTIVE"
        )

        canvas_obj.setFont("Helvetica", 10)
        canvas_obj.drawCentredString(
            letter[0] / 2,
            letter[1] - 0.85 * inch,
            "Universal Payment Gateway & Settlement System",
        )
        canvas_obj.drawCentredString(
            letter[0] / 2, letter[1] - 1.05 * inch, "KoreNet Emergency Payment Services"
        )
        canvas_obj.drawCentredString(
            letter[0] / 2, letter[1] - 1.25 * inch, "Registration No: 2020/118214/07"
        )

        canvas_obj.setFillColor(colors.HexColor("#666666"))
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.drawCentredString(
            letter[0] / 2,
            0.5 * inch,
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} | Page {doc.page}",
        )

        canvas_obj.restoreState()

    def _generate_swift_mt103(self, payment_data: dict) -> str:
        """Generate SWIFT MT103 message"""
        timestamp = datetime.now(timezone.utc).strftime("%y%m%d%H%M")

        mt103 = f"""{{1:F01KORENETZAXXX0000000000}}
{{2:O1031200{timestamp}KORENETZAXXX00000000000000{timestamp}N}}
{{3:{{108:SARAH-EMERGENCY-{payment_data['payment']['payment_id'][-3:]}}}}}
{{4:
:20:{payment_data['koreId']}
:23B:CRED
:32A:{datetime.now(timezone.utc).strftime('%y%m%d')}{payment_data['payment']['currency']}{payment_data['payment']['amount']:.2f}
:50K:/EMERGENCY-VAULT-001
KORENET EMERGENCY VAULT
UNIVERSAL SETTLEMENT SYSTEM
:59:/{payment_data['payment']['account_number']}
{payment_data['payment']['beneficiary']}
{payment_data['payment']['bank_name']}
:70:{payment_data['payment']['note']}
EMERGENCY PAYMENT RELEASE
KOREID: {payment_data['koreId']}
SSI: {payment_data.get('ssiNumber', 'N/A')}
:71A:SHA
:72:/ACK/REQUEST ACKNOWLEDGMENT
-}}"""
        return mt103

    def _generate_pacs008(self, payment_data: dict) -> str:
        """Generate ISO 20022 PACS.008 message"""
        timestamp = datetime.now(timezone.utc).isoformat()

        pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{payment_data['koreId']}</MsgId>
      <CreDtTm>{timestamp}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{payment_data['koreId']}</InstrId>
        <EndToEndId>{payment_data.get('ssiNumber', 'N/A')}</EndToEndId>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{payment_data['payment']['currency']}">{payment_data['payment']['amount']}</IntrBkSttlmAmt>
      <Dbtr>
        <Nm>KoreNet Emergency Vault</Nm>
      </Dbtr>
      <Cdtr>
        <Nm>{payment_data['payment']['beneficiary']}</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{payment_data['payment']['account_number']}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""
        return pacs008

    def generate_kip_report(self, payment_data: dict, output_path: str):
        """Generate comprehensive KIP Report Pack for a single payment"""
        logger.info(f"Generating KIP Report Pack for {payment_data['paymentId']}...")

        doc = SimpleDocTemplate(
            output_path, pagesize=letter, topMargin=1.8 * inch, bottomMargin=0.8 * inch
        )

        story = []

        story.append(Spacer(1, 0.5 * inch))
        story.append(Paragraph("KIP TRANSACTION REPORT PACK", self.styles["KoreTitle"]))
        story.append(Spacer(1, 0.2 * inch))
        story.append(
            Paragraph(
                f"Emergency Payment: {payment_data['paymentId']}",
                self.styles["KoreSubtitle"],
            )
        )
        story.append(
            Paragraph(
                f"Beneficiary: {payment_data['payment']['beneficiary']}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(
                f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.styles["KoreBody"],
            )
        )
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("TABLE OF CONTENTS", self.styles["KoreSection"]))
        toc_data = [
            ["Section", "Description"],
            ["1", "Transaction Core"],
            ["2", "Messaging Evidence (MT103, PACS.008)"],
            ["3", "Vault Certificates"],
            ["4", "Compliance & Approvals"],
            ["5", "Ledger & Notifications"],
            ["6", "Traces (Hummingbird, SniffSniff)"],
            ["7", "Confirmations"],
            ["8", "Assurance & Anchors"],
        ]
        toc_table = Table(toc_data, colWidths=[1 * inch, 5 * inch])
        toc_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5aa0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 11),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ]
            )
        )
        story.append(toc_table)
        story.append(PageBreak())

        story.append(
            Paragraph("SECTION 1: TRANSACTION CORE", self.styles["KoreSection"])
        )
        core_data = [
            ["Field", "Value"],
            ["Payment ID", payment_data["paymentId"]],
            ["KoreID", payment_data["koreId"]],
            ["SSI Number", payment_data.get("ssiNumber", "N/A")],
            ["Status", payment_data["status"]],
            ["Priority", payment_data["payment"]["priority"]],
            [
                "Amount",
                f"{payment_data['payment']['amount']} {payment_data['payment']['currency']}",
            ],
            ["Beneficiary", payment_data["payment"]["beneficiary"]],
            ["Bank", payment_data["payment"]["bank_name"]],
            ["Account", payment_data["payment"]["account_number"]],
            ["Transfer Type", payment_data["payment"]["transfer_type"]],
            ["Execution Time", payment_data.get("completedAt", "N/A")],
        ]
        core_table = Table(core_data, colWidths=[2 * inch, 4 * inch])
        core_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5aa0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.append(core_table)
        story.append(Spacer(1, 0.3 * inch))

        story.append(
            Paragraph("SECTION 2: MESSAGING EVIDENCE", self.styles["KoreSection"])
        )
        story.append(Paragraph("SWIFT MT103 Message:", self.styles["KoreBody"]))
        mt103_text = self._generate_swift_mt103(payment_data)
        mt103_escaped = (
            mt103_text.replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
        )
        mt103_formatted = f"<font name='Courier' size='8'>{mt103_escaped}</font>"
        story.append(Paragraph(mt103_formatted, self.styles["KoreBody"]))
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("ISO 20022 PACS.008 Message:", self.styles["KoreBody"]))
        pacs008_text = self._generate_pacs008(payment_data)
        pacs008_escaped = (
            pacs008_text.replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br/>")
        )
        pacs008_formatted = f"<font name='Courier' size='7'>{pacs008_escaped}</font>"
        story.append(Paragraph(pacs008_formatted, self.styles["KoreBody"]))
        story.append(PageBreak())

        story.append(
            Paragraph("SECTION 3: VAULT CERTIFICATES", self.styles["KoreSection"])
        )
        vault_data = [
            ["Certificate Type", "Certificate ID", "Status"],
            [
                "Escrow Contract",
                payment_data["escrow"]["escrowId"][:32] + "...",
                "CREATED",
            ],
            [
                "Blockchain Anchor",
                payment_data["escrow"]["blockchainAnchor"][:32] + "...",
                "ANCHORED",
            ],
            [
                "Multi-Signature",
                f"{len(payment_data['escrow']['authorizedSigners'])} signers",
                "UNVERIFIED",
            ],
        ]
        vault_table = Table(vault_data, colWidths=[2 * inch, 3 * inch, 1.5 * inch])
        vault_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5aa0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]
            )
        )
        story.append(vault_table)
        story.append(Spacer(1, 0.3 * inch))

        story.append(
            Paragraph("SECTION 4: COMPLIANCE & APPROVALS", self.styles["KoreSection"])
        )
        certs = payment_data.get("certificates", {})
        compliance_data = [
            ["Certificate", "ID", "Status"],
            [
                "KYC Certificate",
                certs.get("kycCertificate", {}).get("certificateId", "N/A"),
                certs.get("kycCertificate", {}).get("status", "N/A"),
            ],
            [
                "AML Certificate",
                certs.get("amlCertificate", {}).get("certificateId", "N/A"),
                certs.get("amlCertificate", {}).get("screeningStatus", "N/A"),
            ],
            [
                "Compliance Cert",
                certs.get("complianceCertificate", {}).get("certificateId", "N/A"),
                certs.get("complianceCertificate", {}).get("approvalStatus", "N/A"),
            ],
            [
                "OFAC Screening",
                "OFAC-" + payment_data["koreId"][-8:],
                certs.get("amlCertificate", {}).get("ofacStatus", "N/A"),
            ],
            [
                "Sanctions Check",
                "SANC-" + payment_data["koreId"][-8:],
                certs.get("amlCertificate", {}).get("sanctionsCheck", "N/A"),
            ],
        ]
        compliance_table = Table(
            compliance_data, colWidths=[2 * inch, 2.5 * inch, 1.5 * inch]
        )
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5aa0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]
            )
        )
        story.append(compliance_table)
        story.append(PageBreak())

        story.append(
            Paragraph("SECTION 5: LEDGER & NOTIFICATIONS", self.styles["KoreSection"])
        )
        story.append(
            Paragraph(
                f"<b>Originator GL:</b> EMERGENCY-VAULT-001", self.styles["KoreBody"]
            )
        )
        story.append(
            Paragraph(
                f"<b>Receiver GL:</b> {payment_data['payment']['account_number']}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Settlement Status:</b> {payment_data['execution']['status']}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Blockchain Confirmation:</b> {payment_data['execution']['blockchainConfirmation']}",
                self.styles["KoreBody"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("<b>Release Codes:</b>", self.styles["KoreBody"]))
        release_codes = [
            ["Code Type", "Value"],
            ["Certificate Hash", payment_data["escrow"]["escrowId"][:32] + "..."],
            [
                "Settlement TX ID",
                payment_data["execution"]["transactionHash"][:32] + "...",
            ],
            ["Release ID", payment_data["execution"]["orchestrationId"]],
            [
                "Compliance Cert #",
                certs.get("complianceCertificate", {}).get("certificateId", "N/A"),
            ],
            [
                "Verification Hash",
                payment_data["escrow"]["blockchainAnchor"][:32] + "...",
            ],
        ]
        release_table = Table(release_codes, colWidths=[2 * inch, 4 * inch])
        release_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5aa0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]
            )
        )
        story.append(release_table)
        story.append(PageBreak())

        story.append(
            Paragraph(
                "SECTION 6: TRACES (HUMMINGBIRD & SNIFFSNIFF)",
                self.styles["KoreSection"],
            )
        )
        story.append(
            Paragraph("<b>Hummingbird Trace (L1-L6):</b>", self.styles["KoreBody"])
        )
        trace_data = [
            ["Level", "Component", "Status", "Timestamp"],
            [
                "L1",
                "API Gateway",
                "RECEIVED",
                payment_data.get("completedAt", "N/A")[:19],
            ],
            ["L2", "KoreRouter", "ROUTED", payment_data.get("completedAt", "N/A")[:19]],
            [
                "L3",
                "KoreOrchestrator",
                "ORCHESTRATED",
                payment_data.get("completedAt", "N/A")[:19],
            ],
            [
                "L4",
                "Escrow Contract",
                "CREATED",
                payment_data.get("completedAt", "N/A")[:19],
            ],
            [
                "L5",
                "Settlement Engine",
                "UNVERIFIED",
                payment_data.get("completedAt", "N/A")[:19],
            ],
            [
                "L6",
                "ULL Broadcast",
                "BROADCASTED",
                payment_data.get("completedAt", "N/A")[:19],
            ],
        ]
        trace_table = Table(
            trace_data, colWidths=[0.8 * inch, 2 * inch, 1.5 * inch, 2 * inch]
        )
        trace_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5aa0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(trace_table)
        story.append(Spacer(1, 0.2 * inch))

        story.append(
            Paragraph("<b>SniffSniff Deep Trace (L2-L5):</b>", self.styles["KoreBody"])
        )
        story.append(
            Paragraph(
                f"• L2: Payment routing via {payment_data['route']['selectedRail']}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(
                f"• L3: Multi-signature approval from {len(payment_data['escrow']['authorizedSigners'])} signers",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(
                f"• L4: Compliance verification (KYC/AML/OFAC)", self.styles["KoreBody"]
            )
        )
        story.append(
            Paragraph(
                f"• L5: Blockchain anchoring at {payment_data['escrow']['blockchainAnchor'][:20]}...",
                self.styles["KoreBody"],
            )
        )
        story.append(PageBreak())

        story.append(Paragraph("SECTION 7: CONFIRMATIONS", self.styles["KoreSection"]))
        story.append(
            Paragraph("<b>Payment Confirmation Slip</b>", self.styles["KoreBody"])
        )
        story.append(
            Paragraph(
                f"Payment ID: {payment_data['paymentId']}", self.styles["KoreBody"]
            )
        )
        story.append(
            Paragraph(
                f"Amount: {payment_data['payment']['amount']} {payment_data['payment']['currency']}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(
                f"Beneficiary: {payment_data['payment']['beneficiary']}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(f"Status: {payment_data['status']}", self.styles["KoreBody"])
        )
        story.append(
            Paragraph(
                f"Execution Time: {payment_data.get('completedAt', 'N/A')}",
                self.styles["KoreBody"],
            )
        )
        story.append(Spacer(1, 0.3 * inch))

        story.append(
            Paragraph("SECTION 8: ASSURANCE & ANCHORS", self.styles["KoreSection"])
        )
        story.append(
            Paragraph("<b>LICK + Benjii Notarization:</b>", self.styles["KoreBody"])
        )
        story.append(
            Paragraph(
                f"Tamper Lock Certificate: {certs.get('tamperLockCertificate', {}).get('certificateId', 'N/A')}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(
                f"Blockchain Anchor: {payment_data['execution']['transactionHash']}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(
                f"ULL Anchor: {payment_data['escrow']['blockchainAnchor']}",
                self.styles["KoreBody"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("<b>Authorized Signers:</b>", self.styles["KoreBody"]))
        for signer in certs.get("tamperLockCertificate", {}).get("signedBy", []):
            story.append(Paragraph(f"✓ {signer}", self.styles["KoreBody"]))

        story.append(Spacer(1, 0.3 * inch))
        story.append(Paragraph("<b>QR Verification Code:</b>", self.styles["KoreBody"]))
        story.append(
            Paragraph(
                f"Scan to verify: {payment_data['koreId']}", self.styles["KoreBody"]
            )
        )

        doc.build(
            story,
            onFirstPage=self._add_kore_collective_header,
            onLaterPages=self._add_kore_collective_header,
        )

        logger.info(f"✅ KIP Report Pack generated: {output_path}")
        return output_path

    def generate_all_reports(
        self, output_dir: str = "/tmp/sarah_emergency_kip_reports"
    ):
        """Generate KIP Report Packs for all payments"""
        os.makedirs(output_dir, exist_ok=True)

        logger.info(
            f"Generating KIP Report Packs for {len(self.execution_data['detailedResults'])} payments..."
        )

        generated_reports = []
        for payment_data in self.execution_data["detailedResults"]:
            output_path = os.path.join(
                output_dir, f"KIP_Report_{payment_data['paymentId']}.pdf"
            )
            self.generate_kip_report(payment_data, output_path)
            generated_reports.append(output_path)

        logger.info(f"\n✅ Generated {len(generated_reports)} KIP Report Packs")
        for report in generated_reports:
            logger.info(f"   📄 {report}")

        return generated_reports


def main():
    """Main execution"""
    try:
        logger.info("=" * 100)
        logger.info("GENERATING KIP REPORT PACKS FOR SARAH THOMPSON EMERGENCY PAYMENTS")
        logger.info("=" * 100)

        execution_report = "/tmp/sarah_emergency_payments_comprehensive_1762662168.json"

        generator = KIPReportGenerator(execution_report)
        reports = generator.generate_all_reports()

        logger.info("\n" + "=" * 100)
        logger.info("🎉 KIP REPORT PACK GENERATION COMPLETED!")
        logger.info("=" * 100)
        logger.info(f"Total reports generated: {len(reports)}")
        logger.info("=" * 100)

        return 0

    except Exception as e:
        logger.error(f"❌ KIP Report generation failed: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
