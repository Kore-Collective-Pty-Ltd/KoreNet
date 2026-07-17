#!/usr/bin/env python3
"""
Generate Comprehensive PDF for Universal Settlement Confirmation
Emirates Islamic Bank - Force Credit and Universal Settlement

This script generates a professional PDF document for the universal settlement
operation with Universal and Sovereign LICK authentication.
"""

import json
import logging
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class UniversalSettlementPDFGenerator:
    """Generate comprehensive PDF for universal settlement confirmation"""

    def __init__(self, json_file: str):
        self.json_file = json_file
        with open(json_file, 'r') as f:
            self.data = json.load(f)
        
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles"""
        self.styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=colors.white,
            backColor=colors.HexColor("#1a237e"),
            spaceAfter=12,
            spaceBefore=12,
            alignment=TA_LEFT,
            fontName='Helvetica-Bold',
            leftIndent=10,
            rightIndent=10
        ))
        
        self.styles.add(ParagraphStyle(
            name='SubHeader',
            parent=self.styles['Heading3'],
            fontSize=12,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=8,
            spaceBefore=8,
            alignment=TA_LEFT,
            fontName='Helvetica-Bold'
        ))

    def draw_header_footer(self, canvas, doc):
        """Draw header and footer on each page"""
        canvas.saveState()
        
        # Header
        canvas.setFillColor(colors.HexColor("#1a237e"))
        canvas.rect(0, letter[1] - 0.75*inch, letter[0], 0.75*inch, fill=True, stroke=False)
        
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 16)
        canvas.drawString(0.5*inch, letter[1] - 0.4*inch, "KoreNet Universal Settlement")
        
        canvas.setFont("Helvetica", 10)
        canvas.drawString(0.5*inch, letter[1] - 0.6*inch, "Force Credit & Universal Settlement Confirmation")
        
        # Footer
        canvas.setFillColor(colors.HexColor("#1a237e"))
        canvas.rect(0, 0, letter[0], 0.5*inch, fill=True, stroke=False)
        
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.5*inch, 0.25*inch, "Kore Collective Pty Ltd (Reg: 2020/118214/07)")
        canvas.drawRightString(letter[0] - 0.5*inch, 0.25*inch, f"Page {doc.page}")
        
        canvas.restoreState()

    def generate_pdf(self) -> str:
        """Generate the comprehensive settlement PDF"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"Universal_Settlement_Confirmation_{timestamp}.pdf"
        
        doc = SimpleDocTemplate(
            filename,
            pagesize=letter,
            topMargin=1*inch,
            bottomMargin=0.75*inch,
            leftMargin=0.5*inch,
            rightMargin=0.5*inch
        )
        
        story = []
        
        # Title
        story.append(Paragraph("UNIVERSAL SETTLEMENT CONFIRMATION", self.styles['CustomTitle']))
        story.append(Paragraph("Force Credit and Universal Settlement", self.styles['Heading2']))
        story.append(Paragraph("Emirates Islamic Bank", self.styles['Heading3']))
        story.append(Spacer(1, 0.3*inch))
        
        # Document Metadata
        story.append(Paragraph("DOCUMENT INFORMATION", self.styles['SectionHeader']))
        metadata = self.data['document_metadata']
        metadata_data = [
            ['Document Type', metadata['document_type']],
            ['Reference Number', metadata['reference_number']],
            ['Generation Date', metadata['generation_timestamp']],
            ['Classification', 'CONFIDENTIAL']
        ]
        metadata_table = Table(metadata_data, colWidths=[2*inch, 4.5*inch])
        metadata_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(metadata_table)
        story.append(Spacer(1, 0.3*inch))
        
        # Transaction Details
        story.append(Paragraph("TRANSACTION DETAILS", self.styles['SectionHeader']))
        txn = self.data['transaction_details']
        txn_data = [
            ['UETR', txn['uetr']],
            ['Transaction Reference', txn['trn']],
            ['Amount', f"{txn['currency']} {txn['amount']:,.2f}"],
            ['Beneficiary', txn['beneficiary_name']],
            ['Account Number', txn['beneficiary_account']],
            ['IBAN', txn['beneficiary_iban']],
            ['Bank', txn['beneficiary_bank']],
            ['SWIFT Code', txn['beneficiary_swift']],
            ['Source Vault', txn['source_vault']],
            ['Escrow Address', txn['escrow_address']],
        ]
        txn_table = Table(txn_data, colWidths=[2*inch, 4.5*inch])
        txn_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(txn_table)
        story.append(Spacer(1, 0.3*inch))
        
        # Force Credit Execution
        story.append(Paragraph("FORCE CREDIT EXECUTION", self.styles['SectionHeader']))
        credit = self.data['force_credit_execution']
        credit_data = [
            ['Credit ID', credit['credit_id']],
            ['Status', credit['status']],
            ['Posting Status', credit['posting_status']],
            ['Posting Timestamp', credit['posting_timestamp']],
            ['Funds Available', str(credit['funds_available'])],
            ['Funds Spendable', str(credit['funds_spendable'])],
            ['Override Applied', str(credit['override_applied'])],
            ['Authorization Level', credit['authentication']['authorization_level']],
            ['Universal LICK', credit['authentication']['universal_lick']],
            ['Sovereign LICK', credit['authentication']['sovereign_lick']],
        ]
        credit_table = Table(credit_data, colWidths=[2*inch, 4.5*inch])
        credit_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e8f5e9")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(credit_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Ledger Entries
        story.append(Paragraph("Ledger Entries", self.styles['SubHeader']))
        ledger = credit['ledger_entries']
        ledger_data = [
            ['Type', 'Account', 'Amount', 'Currency', 'Entry ID'],
            ['DEBIT', ledger['debit']['account'], f"{ledger['debit']['amount']:,.2f}", 
             ledger['debit']['currency'], ledger['debit']['entry_id']],
            ['CREDIT', ledger['credit']['account'], f"{ledger['credit']['amount']:,.2f}", 
             ledger['credit']['currency'], ledger['credit']['entry_id']],
        ]
        ledger_table = Table(ledger_data, colWidths=[0.8*inch, 2.2*inch, 1.3*inch, 0.8*inch, 1.4*inch])
        ledger_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        story.append(ledger_table)
        story.append(PageBreak())
        
        # Universal Settlement
        story.append(Paragraph("UNIVERSAL SETTLEMENT", self.styles['SectionHeader']))
        settlement = self.data['universal_settlement']
        settlement_data = [
            ['Settlement ID', settlement['settlement_id']],
            ['Settlement Type', settlement['settlement_type']],
            ['Settlement Timestamp', settlement['settlement_timestamp']],
            ['Status', settlement['status']],
            ['Finality', settlement['finality']],
            ['Authorization Level', settlement['authentication']['authorization_level']],
            ['Universal LICK', settlement['authentication']['universal_lick']],
            ['Sovereign LICK', settlement['authentication']['sovereign_lick']],
        ]
        settlement_table = Table(settlement_data, colWidths=[2*inch, 4.5*inch])
        settlement_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#fff3e0")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(settlement_table)
        story.append(Spacer(1, 0.3*inch))
        
        # Settlement Confirmations
        story.append(Paragraph("SETTLEMENT CONFIRMATIONS", self.styles['SectionHeader']))
        confirmations = settlement['settlement_confirmations']
        
        # KoreNet Settlement
        story.append(Paragraph("1. KoreNet Settlement", self.styles['SubHeader']))
        kn_data = [
            ['Status', confirmations['korenet_settlement']['status']],
            ['Confirmation ID', confirmations['korenet_settlement']['confirmation_id']],
            ['Timestamp', confirmations['korenet_settlement']['timestamp']],
        ]
        kn_table = Table(kn_data, colWidths=[2*inch, 4.5*inch])
        kn_table.setStyle(self._get_confirmation_table_style())
        story.append(kn_table)
        story.append(Spacer(1, 0.15*inch))
        
        # Bank Settlement
        story.append(Paragraph("2. Bank Settlement", self.styles['SubHeader']))
        bank_data = [
            ['Status', confirmations['bank_settlement']['status']],
            ['Bank', confirmations['bank_settlement']['bank']],
            ['Confirmation ID', confirmations['bank_settlement']['confirmation_id']],
            ['Timestamp', confirmations['bank_settlement']['timestamp']],
        ]
        bank_table = Table(bank_data, colWidths=[2*inch, 4.5*inch])
        bank_table.setStyle(self._get_confirmation_table_style())
        story.append(bank_table)
        story.append(Spacer(1, 0.15*inch))
        
        # ULL Broadcast
        story.append(Paragraph("3. ULL Broadcast", self.styles['SubHeader']))
        ull_data = [
            ['Status', confirmations['ull_broadcast']['status']],
            ['Systems', ', '.join(confirmations['ull_broadcast']['systems'])],
            ['Broadcast ID', confirmations['ull_broadcast']['broadcast_id']],
            ['Timestamp', confirmations['ull_broadcast']['timestamp']],
        ]
        ull_table = Table(ull_data, colWidths=[2*inch, 4.5*inch])
        ull_table.setStyle(self._get_confirmation_table_style())
        story.append(ull_table)
        story.append(Spacer(1, 0.15*inch))
        
        # BALKC Ledger
        story.append(Paragraph("4. BALKC Ledger", self.styles['SubHeader']))
        balkc_data = [
            ['Status', confirmations['balkc_ledger']['status']],
            ['Ledger Entry ID', confirmations['balkc_ledger']['ledger_entry_id']],
            ['Blockchain Anchor', confirmations['balkc_ledger']['blockchain_anchor'][:32] + '...'],
            ['Timestamp', confirmations['balkc_ledger']['timestamp']],
        ]
        balkc_table = Table(balkc_data, colWidths=[2*inch, 4.5*inch])
        balkc_table.setStyle(self._get_confirmation_table_style())
        story.append(balkc_table)
        story.append(Spacer(1, 0.15*inch))
        
        # Master Vault Sync
        story.append(Paragraph("5. Master Vault Sync", self.styles['SubHeader']))
        vault_data = [
            ['Status', confirmations['master_vault_sync']['status']],
            ['Vault ID', confirmations['master_vault_sync']['vault_id']],
            ['Sync ID', confirmations['master_vault_sync']['sync_id']],
            ['Timestamp', confirmations['master_vault_sync']['timestamp']],
        ]
        vault_table = Table(vault_data, colWidths=[2*inch, 4.5*inch])
        vault_table.setStyle(self._get_confirmation_table_style())
        story.append(vault_table)
        story.append(Spacer(1, 0.15*inch))
        
        # Escrow Conclusion
        story.append(Paragraph("6. Escrow Conclusion", self.styles['SubHeader']))
        escrow_data = [
            ['Status', confirmations['escrow_conclusion']['status']],
            ['Escrow Address', confirmations['escrow_conclusion']['escrow_address']],
            ['Release ID', confirmations['escrow_conclusion']['release_id']],
            ['Conclusion ID', confirmations['escrow_conclusion']['conclusion_id']],
            ['Timestamp', confirmations['escrow_conclusion']['timestamp']],
        ]
        escrow_table = Table(escrow_data, colWidths=[2*inch, 4.5*inch])
        escrow_table.setStyle(self._get_confirmation_table_style())
        story.append(escrow_table)
        story.append(PageBreak())
        
        # Authentication Details
        story.append(Paragraph("AUTHENTICATION DETAILS", self.styles['SectionHeader']))
        auth = self.data['authentication']
        auth_data = [
            ['Authentication Level', 'Algorithm', 'Status'],
            ['UNIVERSAL LICK', auth['universal_lick']['algorithm'], auth['universal_lick']['status']],
            ['SOVEREIGN LICK', auth['sovereign_lick']['algorithm'], auth['sovereign_lick']['status']],
        ]
        auth_table = Table(auth_data, colWidths=[2.2*inch, 2.2*inch, 2.1*inch])
        auth_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(auth_table)
        story.append(Spacer(1, 0.3*inch))
        
        # Final Confirmation
        story.append(Paragraph("FINAL CONFIRMATION", self.styles['SectionHeader']))
        final = self.data['final_confirmation']
        final_data = [
            ['Transaction UETR', final['transaction_uetr']],
            ['Transaction TRN', final['transaction_trn']],
            ['Amount', final['amount']],
            ['Beneficiary', final['beneficiary']],
            ['Beneficiary Account', final['beneficiary_account']],
            ['Bank', final['bank']],
            ['Credit Status', final['credit_status']],
            ['Settlement Status', final['settlement_status']],
            ['Funds Status', final['funds_status']],
            ['Settlement Finality', final['settlement_finality']],
            ['All Systems Confirmed', str(final['all_systems_confirmed'])],
        ]
        final_table = Table(final_data, colWidths=[2*inch, 4.5*inch])
        final_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#c8e6c9")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(final_table)
        story.append(Spacer(1, 0.3*inch))
        
        # Authorized Signatories
        story.append(Paragraph("AUTHORIZED SIGNATORIES", self.styles['SectionHeader']))
        sig_data = [
            ['', 'Name', 'Title', 'Date'],
            ['Primary Authority', 'General Benjii', 'Treasury Authority', datetime.now().strftime('%Y-%m-%d')],
            ['Secondary Authority', 'BW Maiden', 'Governor', datetime.now().strftime('%Y-%m-%d')],
            ['System Authority', 'settlement.executor@korenet.vip', 'Settlement Executor', datetime.now().strftime('%Y-%m-%d')],
        ]
        sig_table = Table(sig_data, colWidths=[1.5*inch, 2*inch, 1.8*inch, 1.2*inch])
        sig_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(sig_table)
        
        # Build PDF
        doc.build(story, onFirstPage=self.draw_header_footer, onLaterPages=self.draw_header_footer)
        
        logger.info(f"✓ Generated PDF: {filename}")
        return filename

    def _get_confirmation_table_style(self):
        """Get standard table style for confirmation tables"""
        return TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#f5f5f5")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ])


def main():
    """Main execution function"""
    try:
        logger.info("=" * 100)
        logger.info("GENERATING UNIVERSAL SETTLEMENT CONFIRMATION PDF")
        logger.info("=" * 100)
        
        json_file = "UNIVERSAL_SETTLEMENT_EMIRATES_20251124_112952.json"
        generator = UniversalSettlementPDFGenerator(json_file)
        pdf_file = generator.generate_pdf()
        
        logger.info("\n" + "=" * 100)
        logger.info("✓ PDF GENERATION COMPLETED SUCCESSFULLY")
        logger.info("=" * 100)
        logger.info(f"Generated File: {pdf_file}")
        logger.info("=" * 100)
        
        print(f"\n{'=' * 100}")
        print("SUCCESS: Universal Settlement Confirmation PDF generated")
        print(f"{'=' * 100}")
        print(f"File: {pdf_file}")
        print(f"{'=' * 100}")
        
        return 0
        
    except Exception as e:
        logger.error(f"❌ Error generating PDF: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
