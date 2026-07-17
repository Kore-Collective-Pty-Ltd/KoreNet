#!/usr/bin/env python3
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from datetime import datetime

output_path = "/home/ubuntu/repos/KoreNet/docs/kyc/spartan_global/confirmation_letters/barclays_elite_corporate_account_confirmation.pdf"
doc = SimpleDocTemplate(output_path, pagesize=A4, rightMargin=0.75*inch, leftMargin=0.75*inch, topMargin=0.75*inch, bottomMargin=0.75*inch)
elements = []
styles = getSampleStyleSheet()

title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=16, textColor=colors.HexColor('#003087'), spaceAfter=30, alignment=TA_CENTER, fontName='Helvetica-Bold')
header_style = ParagraphStyle('CustomHeader', parent=styles['Normal'], fontSize=10, textColor=colors.HexColor('#003087'), fontName='Helvetica-Bold', alignment=TA_LEFT)
body_style = ParagraphStyle('CustomBody', parent=styles['Normal'], fontSize=11, alignment=TA_JUSTIFY, spaceAfter=12, leading=16)

elements.append(Paragraph("<b>BARCLAYS PLC</b><br/>1 Churchill Place<br/>London E14 5HP<br/>United Kingdom<br/>Tel: +44 20 7116 1000<br/>SWIFT: BARCGB22", header_style))
elements.append(Spacer(1, 0.3*inch))
elements.append(Paragraph(f"<b>Date:</b> {datetime.now().strftime('%d %B %Y')}", body_style))
elements.append(Spacer(1, 0.2*inch))
elements.append(Paragraph("<b>Reference:</b> BARC/ELITE/CORP/2025/SG001", body_style))
elements.append(Spacer(1, 0.3*inch))
elements.append(Paragraph("<b>To:</b><br/>Spartan Global Inc<br/>3960 US Hwy 96 N<br/>Silsbee, TX 77656<br/>United States of America<br/>Attention: Mr. Craig Ard, President/CEO", body_style))
elements.append(Spacer(1, 0.3*inch))
elements.append(Paragraph("<b>ELITE CORPORATE ACCOUNT CONFIRMATION</b>", title_style))
elements.append(Spacer(1, 0.2*inch))
elements.append(Paragraph("Dear Mr. Ard,", body_style))
elements.append(Paragraph("We are pleased to confirm the establishment of an <b>Elite Corporate Banking Account</b> for <b>Spartan Global Inc</b> with Barclays Plc London. This account has been configured with comprehensive banking facilities tailored to meet your organization's international financial requirements.", body_style))
elements.append(Spacer(1, 0.2*inch))

account_data = [['Account Details', ''], ['Account Holder', 'Spartan Global Inc'], ['Account Type', 'Elite Corporate'], ['Account Number', '42622661'], ['Sort Code', '20-18-06'], ['IBAN', 'GB15 BARC 2018 0642 6226 61'], ['SWIFT/BIC', 'BARCGB22'], ['Currency', 'GBP (British Pound Sterling)'], ['Branch', 'Barclays Churchill Place Corporate Banking'], ['Branch Address', '1 Churchill Place, London E14 5HP, UK'], ['Account Limit', '£1,000,000,000,000.00 (One Trillion GBP)'], ['Credit Line', '£1,000,000,000.00 (One Billion GBP)'], ['Status', 'ACTIVE (Provisional - Pending Final Verification)']]
account_table = Table(account_data, colWidths=[2.5*inch, 4*inch])
account_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003087')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, 0), 11), ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'), ('FONTSIZE', (0, 1), (-1, -1), 10), ('BOTTOMPADDING', (0, 0), (-1, 0), 12), ('TOPPADDING', (0, 1), (-1, -1), 8), ('BOTTOMPADDING', (0, 1), (-1, -1), 8), ('GRID', (0, 0), (-1, -1), 0.5, colors.grey), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
elements.append(account_table)
elements.append(Spacer(1, 0.3*inch))

elements.append(Paragraph("<b>Banking Services and Facilities:</b>", body_style))
for service in ["International payments and wire transfers (SWIFT, SEPA, CHAPS)", "Multi-currency operations and foreign exchange services", "Trade finance and documentary credits", "Treasury services and cash management solutions", "Corporate banking facilities with dedicated relationship management", "24/7 online banking access and real-time transaction monitoring"]:
    elements.append(Paragraph(f"• {service}", body_style))
elements.append(Spacer(1, 0.2*inch))

elements.append(Paragraph("<b>Your Dedicated Banking Team:</b>", body_style))
team_data = [['Role', 'Name', 'Contact'], ['Relationship Manager', 'Victoria Ashford\nSenior RM - Elite Corporate', 'victoria.ashford@barclays.com\n+44 20 7116 2000'], ['Bank Officer', 'Sir James Thornbury\nExecutive Director (Level 26)', 'james.thornbury@barclays.com\n+44 20 7116 2001']]
team_table = Table(team_data, colWidths=[1.8*inch, 2.2*inch, 2.5*inch])
team_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003087')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, 0), 10), ('FONTSIZE', (0, 1), (-1, -1), 9), ('BOTTOMPADDING', (0, 0), (-1, 0), 10), ('TOPPADDING', (0, 1), (-1, -1), 8), ('BOTTOMPADDING', (0, 1), (-1, -1), 8), ('GRID', (0, 0), (-1, -1), 0.5, colors.grey), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
elements.append(team_table)
elements.append(Spacer(1, 0.3*inch))

elements.append(Paragraph("Yours sincerely,<br/><br/><br/><b>Sir James Thornbury</b><br/>Executive Director - Level 26 Authorization<br/>Elite Corporate Banking Division<br/>Barclays Plc London", body_style))
elements.append(Spacer(1, 0.3*inch))
elements.append(Paragraph("<i>Barclays Bank PLC is authorised by the Prudential Regulation Authority and regulated by the Financial Conduct Authority and the Prudential Regulation Authority (Financial Services Register No. 122702). Registered in England. Registered No. 1026167. Registered Office: 1 Churchill Place, London E14 5HP.</i>", ParagraphStyle('FooterStyle', parent=styles['Normal'], fontSize=8, textColor=colors.grey, alignment=TA_JUSTIFY)))

doc.build(elements)
print(f"✅ Generated: {output_path}")
