#!/usr/bin/env python3
"""
Generate Kore Branded Bonds & NCDs Whitepaper PDF
===================================================
Creates a comprehensive Bonds & NCDs - Bond Issuance, Custody & NCD Management whitepaper.
"""

import os
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
    ListFlowable, ListItem, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

TIMESTAMP = datetime.now(timezone.utc)
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet")

KORE_NAVY = colors.HexColor('#003366')
KORE_BLUE = colors.HexColor('#1a365d')
KORE_LIGHT_BLUE = colors.HexColor('#2c5282')
KORE_GOLD = colors.HexColor('#d69e2e')
KORE_GRAY = colors.HexColor('#4a5568')
KORE_BOND_TEAL = colors.HexColor('#0f766e')
KORE_BOND_DARK = colors.HexColor('#042f2e')


def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='KoreTitle', parent=styles['Heading1'], fontSize=28, textColor=KORE_NAVY, spaceAfter=20, spaceBefore=30, alignment=TA_CENTER, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreSubtitle', parent=styles['Heading2'], fontSize=16, textColor=KORE_LIGHT_BLUE, spaceAfter=15, spaceBefore=10, alignment=TA_CENTER, fontName='Helvetica-Oblique'))
    styles.add(ParagraphStyle(name='SectionHeader', parent=styles['Heading2'], fontSize=16, textColor=KORE_NAVY, spaceAfter=12, spaceBefore=20, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='SubSectionHeader', parent=styles['Heading3'], fontSize=13, textColor=KORE_BLUE, spaceAfter=8, spaceBefore=15, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='KoreBody', parent=styles['Normal'], fontSize=11, textColor=colors.black, spaceAfter=10, spaceBefore=5, alignment=TA_JUSTIFY, leading=16))
    styles.add(ParagraphStyle(name='BulletText', parent=styles['Normal'], fontSize=10, textColor=colors.black, spaceAfter=5, leftIndent=20, leading=14))
    styles.add(ParagraphStyle(name='KoreFooter', parent=styles['Normal'], fontSize=8, textColor=KORE_GRAY, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='Quote', parent=styles['Normal'], fontSize=11, textColor=KORE_GRAY, fontName='Helvetica-Oblique', leftIndent=30, rightIndent=30, spaceAfter=15, spaceBefore=15))
    styles.add(ParagraphStyle(name='CellText', parent=styles['Normal'], fontSize=9, leading=12, wordWrap='CJK'))
    return styles


def wrap_cells(data, styles):
    cell_style = styles['CellText']
    result = [data[0]]
    for row in data[1:]:
        wrapped = []
        for cell in row:
            text = str(cell).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            wrapped.append(Paragraph(text, cell_style))
        result.append(wrapped)
    return result


def create_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_NAVY), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def create_teal_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), KORE_BOND_TEAL), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 8), ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fdfa')), ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#5eead4')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 1), (-1, -1), 6), ('BOTTOMPADDING', (0, 1), (-1, -1), 6), ('WORDWRAP', (0, 0), (-1, -1), True),
    ])


def generate_bonds_ncds_whitepaper():
    filename = str(OUTPUT_DIR / f"KORE_BONDS_NCDS_WHITEPAPER_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    styles = get_styles()
    story = []

    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("KORE COLLECTIVE", styles['KoreTitle']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph("=" * 50, styles['KoreFooter']))
    story.append(Spacer(1, 0.4*inch))
    story.append(Paragraph("Bonds &amp; NCDs", styles['KoreTitle']))
    story.append(Paragraph("Bond Issuance, Custody, Redemption &amp; NCD Management Platform", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Technical Whitepaper", styles['KoreSubtitle']))
    story.append(Spacer(1, 0.8*inch))
    story.append(Paragraph("Version 77.7.7", styles['KoreBody']))
    story.append(Paragraph(f"Publication Date: {TIMESTAMP.strftime('%B %d, %Y')}", styles['KoreBody']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph("CONFIDENTIAL - FOR AUTHORIZED USE ONLY", styles['KoreFooter']))

    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
    story.append(Spacer(1, 0.3*inch))
    toc_items = [
        ("1. Executive Summary", "3"), ("2. Bond &amp; NCD Market Overview", "5"),
        ("3. Platform Architecture", "7"), ("4. Bond Issuance Engine", "9"),
        ("5. Bond Types &amp; Structures", "11"), ("6. Callable Bond Framework", "13"),
        ("7. NCD Issuance &amp; Management", "15"), ("8. Custody &amp; Safekeeping", "17"),
        ("9. Coupon Processing &amp; Distribution", "19"), ("10. Maturity &amp; Redemption Engine", "21"),
        ("11. Secondary Market &amp; Trading", "23"), ("12. Certificate Generation", "25"),
        ("13. API Reference &amp; Endpoints", "27"), ("14. Compliance &amp; Regulatory", "29"),
        ("15. Conclusion &amp; Roadmap", "31"),
    ]
    toc_data = [["Section", "Page"]]
    for item, page in toc_items:
        toc_data.append([item, page])
    toc_table = Table(toc_data, colWidths=[5*inch, 1*inch])
    toc_table.setStyle(create_table_style())
    story.append(toc_table)

    sections = [
        ("1. EXECUTIVE SUMMARY",
         "The Kore Collective Bonds and NCDs platform provides end-to-end bond lifecycle management and "
         "negotiable certificate of deposit operations within the KoreNet ecosystem. From issuance through "
         "custody, coupon payments, and maturity redemption\u2014the platform handles sovereign bonds, "
         "corporate bonds, callable bonds, and NCDs with full regulatory compliance and Lloyd's wrap "
         "certificate generation.",
         [["Metric", "Value"],
          ["Bond Types", "Sovereign, Corporate, Municipal, Callable, Convertible, Green"],
          ["NCD Terms", "30-day to 5-year negotiable certificates of deposit"],
          ["Custody", "Digital custody with KoreVault integration"],
          ["Certificate Format", "Lloyd's format with digital seal and LICK signature"],
          ["Settlement", "T+0 to T+2 via KoreSettlement multi-rail"],
          ["Coupon Processing", "Automated coupon calculation and distribution"],
          ["Regulatory", "SEC, FCA, FSCA, JSE, LSE listing compliance"],
          ["Release Codes", "Certificate Hash, Settlement TxID, Compliance Cert"]], "teal"),
        ("2. BOND &amp; NCD MARKET OVERVIEW",
         "The global bond market exceeds $130 trillion in outstanding issuance, with NCDs adding another "
         "$2+ trillion in negotiable instruments. KoreNet brings digital efficiency to this market through "
         "tokenized issuance, automated lifecycle management, and blockchain-anchored custody.",
         [["Market Segment", "Size (Est.)", "KoreNet Coverage"],
          ["Sovereign Bonds", "$60+ trillion", "US Treasuries, UK Gilts, SA Bonds, EU Bonds"],
          ["Corporate Bonds", "$45+ trillion", "Investment grade and high yield"],
          ["Municipal Bonds", "$4+ trillion", "US municipal, EU regional"],
          ["Green/ESG Bonds", "$2+ trillion", "Green bonds with ESG attestation"],
          ["NCDs", "$2+ trillion", "Bank-issued negotiable CDs"],
          ["Tokenized Bonds", "$500B+ projected by 2030", "On-chain issuance and trading"]], "table"),
        ("3. PLATFORM ARCHITECTURE",
         "The Bonds and NCDs platform integrates with KoreLedger for lifecycle tracking, KoreVault for "
         "custody, KoreSettlement for payment processing, and KoreOracle for pricing and yield data.",
         [["Component", "Function", "Integration"],
          ["Issuance Engine", "Bond/NCD creation and initial distribution", "KoreLedger, KoreSettlement"],
          ["Custody Service", "Digital safekeeping and ownership registry", "KoreVault, KoreSafe"],
          ["Coupon Processor", "Interest calculation and payment distribution", "KoreSettlement, KoreTreasury"],
          ["Redemption Engine", "Maturity and early redemption processing", "KoreSettlement, KoreVault"],
          ["Certificate Service", "Lloyd's format certificate generation", "CallableBondCertificateService"],
          ["Trading Module", "Secondary market OTC and exchange trading", "KoreTradeX, KoreBridge"]], "teal"),
        ("4. BOND ISSUANCE ENGINE",
         "The bond issuance engine manages the complete issuance lifecycle from term sheet creation through "
         "pricing, allocation, settlement, and listing. It supports both traditional and tokenized issuance.",
         [["Issuance Phase", "Activity", "Output"],
          ["Structuring", "Define bond terms, covenants, pricing", "Term sheet PDF"],
          ["Compliance Review", "Regulatory approval and prospectus filing", "Compliance certificate CC-{date}-{uuid}"],
          ["Pricing", "Book building and final pricing via KoreOracle", "Final pricing memorandum"],
          ["Allocation", "Investor allocation based on orders", "Allocation confirmations"],
          ["Settlement", "DVP settlement via KoreSettlement", "Settlement TxID KESF-{date}-{guid}"],
          ["Listing", "Exchange listing and secondary market activation", "Listing confirmation"]], "table"),
        ("5. BOND TYPES &amp; STRUCTURES",
         "The platform supports comprehensive bond structures from simple fixed-rate to complex callable, "
         "convertible, and inflation-linked instruments.",
         [["Bond Type", "Structure", "Features"],
          ["Fixed Rate", "Constant coupon rate for entire term", "Simple, predictable cash flows"],
          ["Floating Rate", "Coupon linked to reference rate + spread", "SOFR, EURIBOR, JIBAR linked"],
          ["Zero Coupon", "Issued at discount, redeemed at par", "No periodic payments"],
          ["Callable", "Issuer can redeem before maturity", "Call schedule with make-whole"],
          ["Convertible", "Can convert to equity at holder option", "Conversion ratio and trigger"],
          ["Inflation-Linked", "Principal/coupon adjusted for inflation", "CPI-linked real returns"]], "teal"),
        ("6. CALLABLE BOND FRAMEWORK",
         "The callable bond framework provides comprehensive callable bond management with the "
         "CallableBondCertificateService generating Lloyd's format certificates with digital seals, "
         "LICK signatures, and complete call schedule documentation.",
         [["Call Feature", "Description", "Certificate Element"],
          ["Call Schedule", "Defined dates and prices for early redemption", "Schedule table in certificate"],
          ["Make-Whole Provision", "Premium payment on early call to compensate holders", "Make-whole calculation"],
          ["Call Notice Period", "Minimum notice before call execution", "Notice date in certificate"],
          ["Call Protection", "Non-call period protecting bondholders", "Protection dates documented"],
          ["Partial Call", "Call only a portion of outstanding bonds", "Pro-rata or lottery selection"],
          ["Certificate Generation", "Lloyd's wrap certificate with seal", "Certificate hash + verification"]], "table"),
        ("7. NCD ISSUANCE &amp; MANAGEMENT",
         "Negotiable Certificates of Deposit (NCDs) are bank-issued instruments managed through the NCD "
         "subsystem. NCDs support terms from 30 days to 5 years with fixed or floating rates.",
         [["NCD Feature", "Description", "Settlement"],
          ["Issuance", "Bank-initiated NCD creation with defined terms", "T+0 settlement"],
          ["Terms", "30-day to 5-year maturities", "Term-specific pricing"],
          ["Rate Types", "Fixed rate, floating rate (JIBAR/SOFR linked)", "Rate per NCD terms"],
          ["Denomination", "Minimum denomination typically $100K+", "Large denomination"],
          ["Transferability", "Fully negotiable, transferable on secondary market", "DVP settlement"],
          ["Redemption", "Automatic redemption at maturity", "T+0 to account"]], "teal"),
        ("8. CUSTODY &amp; SAFEKEEPING",
         "Bond and NCD custody is provided through KoreVault integration with digital safekeeping, "
         "ownership registry, and corporate action processing.",
         [["Custody Feature", "Description", "Security"],
          ["Digital Custody", "Dematerialized bond holding in KoreVault", "HSM-protected keys"],
          ["Ownership Registry", "Immutable ownership ledger with transfer history", "LICK-signed records"],
          ["Corporate Actions", "Automated processing of calls, conversions, splits", "Workflow-driven"],
          ["Income Collection", "Automated coupon and dividend collection", "Direct to custodian account"],
          ["Proxy Voting", "Bondholder voting for covenant changes", "Secure digital voting"],
          ["Safekeeping Receipt", "Digital safekeeping certificate for each holding", "Certificate hash"]], "table"),
        ("9. COUPON PROCESSING &amp; DISTRIBUTION",
         "The coupon processor handles automated interest calculations using appropriate day count "
         "conventions and distributes payments to bondholders via KoreSettlement.",
         [["Day Count", "Convention", "Markets"],
          ["30/360", "30 days per month, 360 days per year", "US corporate bonds"],
          ["ACT/360", "Actual days, 360 year basis", "Money market, NCDs"],
          ["ACT/365", "Actual days, 365 year basis", "UK gilts, SA bonds"],
          ["ACT/ACT", "Actual days in period and year", "US Treasuries, EU sovereign"],
          ["30E/360", "European 30/360 convention", "Eurobonds"],
          ["BUS/252", "Business days, 252-day year", "Brazilian fixed income"]], "teal"),
        ("10. MATURITY &amp; REDEMPTION ENGINE",
         "The redemption engine handles bond maturity, early redemption (calls), and NCD maturity "
         "processing with automated payment calculations and settlement.",
         [["Redemption Type", "Trigger", "Processing"],
          ["Maturity", "Bond reaches stated maturity date", "Automatic principal + final coupon"],
          ["Call Redemption", "Issuer exercises call option", "Call price + accrued interest"],
          ["Put Redemption", "Holder exercises put option", "Put price + accrued interest"],
          ["Conversion", "Holder converts to equity", "Share delivery per conversion ratio"],
          ["NCD Maturity", "NCD reaches term end", "Principal + interest per NCD terms"],
          ["Early Settlement", "Mutual agreement for early settlement", "Negotiated terms"]], "table"),
        ("11. SECONDARY MARKET &amp; TRADING",
         "The secondary market module enables OTC and exchange trading of bonds and NCDs with "
         "real-time pricing from KoreOracle and settlement via KoreSettlement.",
         [["Trading Feature", "Description", "Settlement"],
          ["OTC Trading", "Bilateral bond/NCD trading with price negotiation", "T+1 or T+2 DVP"],
          ["Exchange Listing", "Listing on JSE, LSE, or tokenized exchanges", "Exchange settlement rules"],
          ["Price Discovery", "KoreOracle yield curve and spread pricing", "Real-time pricing"],
          ["RFQ System", "Request for quote from multiple dealers", "Best execution"],
          ["Repo Trading", "Bond repurchase agreement facility", "Overnight to term"],
          ["Tokenized Trading", "On-chain bond token trading", "T+0 atomic settlement"]], "teal"),
        ("12. CERTIFICATE GENERATION",
         "The platform generates professional certificates including Lloyd's wrap certificates using "
         "the CallableBondCertificateService and PdfConfirmationService with digital seals and LICK signatures.",
         [["Certificate Type", "Content", "Format"],
          ["Bond Certificate", "Full bond terms, ownership, ISIN, certificate hash", "Lloyd's format PDF"],
          ["NCD Certificate", "NCD terms, rate, maturity, denomination", "Standard format PDF"],
          ["Callable Certificate", "Call schedule, make-whole, protection periods", "Lloyd's wrap with seal"],
          ["Custody Receipt", "Safekeeping confirmation with holding details", "Digital receipt PDF"],
          ["Coupon Schedule", "Complete coupon payment schedule", "Schedule PDF"],
          ["Redemption Notice", "Call/maturity redemption notification", "Notice PDF"]], "table"),
        ("13. API REFERENCE &amp; ENDPOINTS",
         "The Bonds and NCDs platform exposes comprehensive APIs for lifecycle management.",
         [["Endpoint", "Method", "Description"],
          ["/api/bonds/issue", "POST", "Issue a new bond"],
          ["/api/bonds/{id}", "GET", "Get bond details and lifecycle status"],
          ["/api/bonds/{id}/call", "POST", "Exercise call option on callable bond"],
          ["/api/bonds/{id}/certificate", "GET", "Generate bond certificate PDF"],
          ["/api/ncds/issue", "POST", "Issue a new NCD"],
          ["/api/ncds/{id}/redeem", "POST", "Redeem NCD at maturity"],
          ["/api/bonds/coupon/process", "POST", "Process coupon payments for bonds"],
          ["/api/bonds/trading/rfq", "POST", "Submit request for quote"]], "teal"),
        ("14. COMPLIANCE &amp; REGULATORY",
         "Bond and NCD operations comply with securities regulations, exchange listing requirements, "
         "and custody rules across all supported jurisdictions.",
         [["Regulation", "Scope", "Compliance"],
          ["SEC Rules", "US bond issuance and trading", "Full SEC compliance"],
          ["FCA/FSCA", "UK/SA bond market regulation", "Regulatory reporting"],
          ["JSE Requirements", "Johannesburg Stock Exchange listing rules", "Listing compliance"],
          ["IFRS 9", "Financial instrument accounting", "Amortized cost/fair value"],
          ["Basel III", "Capital treatment of bond holdings", "Risk weight calculation"],
          ["Custody Rules", "Client asset segregation and protection", "CASS/FSCA custody rules"]], "table"),
    ]

    for title, body, table_data, style_type in sections:
        story.append(PageBreak())
        story.append(KeepTogether([
            Paragraph(title, styles['SectionHeader']),
            Spacer(1, 0.2*inch),
            Paragraph(body, styles['KoreBody']),
        ]))
        ncols = len(table_data[0])
        if ncols == 2:
            cw = [2.5*inch, 3.5*inch]
        else:
            cw = [2*inch, 2*inch, 2*inch]
        ts = create_teal_table_style() if style_type == "teal" else create_table_style()
        t = Table(wrap_cells(table_data, styles), colWidths=cw)
        t.setStyle(ts)
        story.append(t)

    # Section 15
    story.append(PageBreak())
    story.append(KeepTogether([
        Paragraph("15. CONCLUSION &amp; ROADMAP", styles['SectionHeader']),
        Spacer(1, 0.2*inch),
        Paragraph(
            "The Kore Collective Bonds and NCDs platform delivers comprehensive fixed-income lifecycle "
            "management with digital efficiency. From tokenized issuance to Lloyd's wrap certificates, "
            "automated coupon processing, and multi-rail settlement\u2014the platform modernizes bond "
            "markets while maintaining full regulatory compliance.", styles['KoreBody']),
    ]))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable"],
        ["Phase 1", "Q1 2026", "Tokenized sovereign bond issuance on Ethereum and Polygon"],
        ["Phase 2", "Q2 2026", "DeFi bond pool integration for on-chain yield"],
        ["Phase 3", "Q3 2026", "AI-powered bond pricing and credit analysis engine"],
        ["Phase 4", "Q4 2026", "CBDC-settled bond redemption channels"],
        ["Phase 5", "Q1 2027", "Cross-border bond listing harmonization"],
    ]
    roadmap_table = Table(wrap_cells(roadmap_data, styles), colWidths=[1*inch, 1.2*inch, 3.8*inch])
    roadmap_table.setStyle(create_table_style())
    story.append(roadmap_table)

    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph("Kore Collective (Pty) Ltd", styles['KoreFooter']))
    story.append(Paragraph("Registration: 2020/118214/07", styles['KoreFooter']))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles['KoreFooter']))

    doc.build(story)
    print(f"Generated: {filename}")
    return filename


if __name__ == "__main__":
    generate_bonds_ncds_whitepaper()
