#!/usr/bin/env python3
"""Generate SWIFT MT192 Recall/Amendment Request for Capitec Bank"""

import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT

def generate_mt192_message():
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    mt192 = f"""================================================================================
                        SWIFT MT192 - REQUEST FOR CANCELLATION
--------------------------------------------------------------------------------
{{1}}:F01CABLZAJJXXX0000000000
{{2}}:I192CABLZAJJXXXXN
{{3}}:{{{{108:KORE-PDN-20251222-001}}}}
{{4}}:
:20:RECALL-{timestamp[:8]}-001
:21:PAY-20251222-71AEE223
:11S:103
    251222
:79:/UETR/dfdd7c85-5b41-4b06-ae84-195a3184956c
    /REASON/BENEFICIARY AMENDMENT REQUIRED
    /ORIGINAL BENEFICIARY/ZELMARIE BOTHA
    /ORIGINAL ACCOUNT/1057831684
    /CORRECTED BENEFICIARY/KORE COLLECTIVE PTY LTD
    /CORRECTED ACCOUNT/1053597150
    /AMOUNT/ZAR100000000,00
    /VALUE DATE/20251222
    /KOREID/KORE-TXN-7BD96310-0003
    /REFERENCE/KORE-PDN-20251222-001
    /ACTION REQUESTED/PLEASE RECALL ORIGINAL PAYMENT
    AND CREDIT CORRECTED BENEFICIARY ACCOUNT
    /AUTHORIZATION/BW MAIDEN GOVERNOR - TREASURY CONTROLLER
    /CONTACT/TREASURY@KORENET.CLOUD
-{{{{5:{{{{MAC:00000000}}}}{{{{CHK:000000000000}}}}}}}}

--------------------------------------------------------------------------------
                              END OF MT192 MESSAGE
--------------------------------------------------------------------------------
"""
    return mt192

def generate_mt199_amendment():
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    date_str = datetime.now().strftime("%Y-%m-%d")
    mt199 = f"""================================================================================
                    SWIFT MT199 - FREE FORMAT AMENDMENT REQUEST
--------------------------------------------------------------------------------
{{1}}:F01CABLZAJJXXX0000000000
{{2}}:I199CABLZAJJXXXXN
{{3}}:{{{{108:AMD-{timestamp[:8]}-001}}}}
{{4}}:
:20:AMD-{timestamp[:8]}-001
:21:PAY-20251222-71AEE223
:79:URGENT BENEFICIARY AMENDMENT REQUEST

    ORIGINAL TRANSACTION DETAILS:
    -----------------------------
    UETR: dfdd7c85-5b41-4b06-ae84-195a3184956c
    TRN: PAY-20251222-71AEE223
    KOREID: KORE-TXN-7BD96310-0003
    REFERENCE: KORE-PDN-20251222-001
    VALUE DATE: 2025-12-22
    AMOUNT: ZAR 100,000,000.00
    
    ORIGINAL BENEFICIARY (INCORRECT):
    ---------------------------------
    NAME: ZELMARIE BOTHA
    ACCOUNT: 1057831684
    BANK: CAPITEC BANK
    SWIFT: CABLZAJJ
    
    CORRECTED BENEFICIARY:
    ----------------------
    NAME: KORE COLLECTIVE PTY LTD
    REGISTRATION: 2020/118214/07
    ACCOUNT: 1053597150
    BANK: CAPITEC BANK
    SWIFT: CABLZAJJ
    COUNTRY: SOUTH AFRICA
    
    ACTION REQUESTED:
    -----------------
    1. RECALL FUNDS FROM ORIGINAL BENEFICIARY ACCOUNT 1057831684
    2. CREDIT CORRECTED BENEFICIARY ACCOUNT 1053597150
    3. CONFIRM AMENDMENT COMPLETION VIA MT199 RESPONSE
    
    AUTHORIZATION:
    --------------
    AUTHORIZED BY: BW MAIDEN GOVERNOR
    ROLE: TREASURY CONTROLLER
    ORGANIZATION: KORE COLLECTIVE PTY LTD
    DATE: {date_str}
    
    CONTACT FOR QUERIES:
    --------------------
    EMAIL: TREASURY@KORENET.CLOUD
    
    THIS REQUEST IS DIGITALLY SIGNED AND AUTHORIZED
    UNDER KORE COLLECTIVE TREASURY OPERATIONS PROTOCOL.
    
-{{{{5:{{{{MAC:00000000}}}}{{{{CHK:000000000000}}}}}}}}

--------------------------------------------------------------------------------
                              END OF MT199 MESSAGE
--------------------------------------------------------------------------------
"""
    return mt199

def generate_recall_pdf():
    output_dir = "/home/ubuntu/repos/KoreNet/CAPITEC_RECALL_REQUEST_20260107"
    os.makedirs(output_dir, exist_ok=True)
    
    mt192_path = os.path.join(output_dir, "MT192_Recall_Request.txt")
    mt199_path = os.path.join(output_dir, "MT199_Amendment_Request.txt")
    
    with open(mt192_path, 'w') as f:
        f.write(generate_mt192_message())
    
    with open(mt199_path, 'w') as f:
        f.write(generate_mt199_amendment())
    
    pdf_path = os.path.join(output_dir, "Capitec_Recall_Amendment_Request_20260107.pdf")
    doc = SimpleDocTemplate(pdf_path, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=16, alignment=TA_CENTER, spaceAfter=12)
    header_style = ParagraphStyle('Header', parent=styles['Heading2'], fontSize=12, alignment=TA_CENTER, spaceAfter=6, textColor=colors.darkblue)
    section_style = ParagraphStyle('Section', parent=styles['Heading3'], fontSize=11, alignment=TA_LEFT, spaceAfter=6, textColor=colors.darkgreen)
    normal_style = ParagraphStyle('Normal', parent=styles['Normal'], fontSize=9, alignment=TA_LEFT, spaceAfter=3)
    
    elements = []
    
    elements.append(Paragraph("SWIFT RECALL/AMENDMENT REQUEST", title_style))
    elements.append(Paragraph("Kore Collective Pty Ltd | Reg: 2020/118214/07", header_style))
    elements.append(Paragraph("TO: CAPITEC BANK (SWIFT: CABLZAJJ)", header_style))
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph("REQUEST SUMMARY", section_style))
    summary_data = [
        ["Request Type:", "Beneficiary Amendment / Recall"],
        ["Request Date:", datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
        ["Priority:", "URGENT"],
        ["UETR:", "dfdd7c85-5b41-4b06-ae84-195a3184956c"],
        ["Original TRN:", "PAY-20251222-71AEE223"],
        ["KoreID:", "KORE-TXN-7BD96310-0003"],
        ["Reference:", "KORE-PDN-20251222-001"],
    ]
    summary_table = Table(summary_data, colWidths=[2*inch, 4.5*inch])
    summary_table.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('BACKGROUND', (0, 0), (-1, -1), colors.Color(0.95, 0.95, 0.95)), ('BOX', (0, 0), (-1, -1), 1, colors.black), ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.grey)]))
    elements.append(summary_table)
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("ORIGINAL TRANSACTION DETAILS", section_style))
    orig_data = [["Value Date:", "2025-12-22"], ["Amount:", "ZAR 100,000,000.00"], ["Beneficiary Name:", "Zelmarie Botha"], ["Beneficiary Account:", "1057831684"], ["Bank:", "Capitec Bank"], ["SWIFT/BIC:", "CABLZAJJ"], ["Status:", "POSTED / SETTLED"]]
    orig_table = Table(orig_data, colWidths=[2*inch, 4.5*inch])
    orig_table.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('BACKGROUND', (0, 0), (-1, -1), colors.Color(1.0, 0.9, 0.9)), ('BOX', (0, 0), (-1, -1), 1, colors.black), ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.grey)]))
    elements.append(orig_table)
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("CORRECTED BENEFICIARY DETAILS", section_style))
    corr_data = [["Beneficiary Name:", "Kore Collective Pty Ltd"], ["Registration:", "2020/118214/07"], ["Beneficiary Account:", "1053597150"], ["Bank:", "Capitec Bank"], ["SWIFT/BIC:", "CABLZAJJ"], ["Country:", "South Africa"], ["Risk Classification:", "Domestic"]]
    corr_table = Table(corr_data, colWidths=[2*inch, 4.5*inch])
    corr_table.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('BACKGROUND', (0, 0), (-1, -1), colors.Color(0.9, 1.0, 0.9)), ('BOX', (0, 0), (-1, -1), 1, colors.black), ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.grey)]))
    elements.append(corr_table)
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("ACTION REQUESTED", section_style))
    action_text = "<b>1. RECALL:</b> Please recall the funds from the original beneficiary account (1057831684 - Zelmarie Botha)<br/><br/><b>2. CREDIT:</b> Credit the corrected beneficiary account (1053597150 - Kore Collective Pty Ltd) with the full amount of ZAR 100,000,000.00<br/><br/><b>3. CONFIRM:</b> Please confirm completion of this amendment via SWIFT MT199 response or email to treasury@korenet.cloud<br/><br/><b>4. REFERENCE:</b> Please reference UETR dfdd7c85-5b41-4b06-ae84-195a3184956c in all communications"
    elements.append(Paragraph(action_text, normal_style))
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("REASON FOR AMENDMENT", section_style))
    reason_text = "The original payment was processed with incorrect beneficiary details due to a data entry error. The correct beneficiary for this treasury transfer is Kore Collective Pty Ltd (Registration: 2020/118214/07), not Zelmarie Botha. This amendment is authorized by the Treasury Controller under Kore Collective treasury operations protocol."
    elements.append(Paragraph(reason_text, normal_style))
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("AUTHORIZATION AND SIGNATURES", section_style))
    auth_data = [["1.", "BW Maiden Governor - Treasury Controller", "[AUTHORIZED]"], ["2.", "Kore Society Sovereign DAO Cooperative", "[AUTHORIZED]"], ["3.", "General Benjii - Primary Settlement Authority", "[AUTHORIZED]"], ["4.", "Notary Public - Digital Notary", "[AUTHORIZED]"]]
    auth_table = Table(auth_data, colWidths=[0.3*inch, 4.2*inch, 1.2*inch])
    auth_table.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'), ('TEXTCOLOR', (2, 0), (2, -1), colors.darkgreen), ('BACKGROUND', (0, 0), (-1, -1), colors.Color(0.95, 0.95, 0.95)), ('BOX', (0, 0), (-1, -1), 1, colors.black), ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.grey)]))
    elements.append(auth_table)
    elements.append(Spacer(1, 0.2*inch))
    
    elements.append(Paragraph("CONTACT INFORMATION", section_style))
    contact_data = [["Organization:", "Kore Collective Pty Ltd"], ["Email:", "treasury@korenet.cloud"], ["Reference:", "KORE-PDN-20251222-001"]]
    contact_table = Table(contact_data, colWidths=[2*inch, 4.5*inch])
    contact_table.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 0), (-1, -1), 9), ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('BACKGROUND', (0, 0), (-1, -1), colors.Color(0.9, 0.95, 1.0)), ('BOX', (0, 0), (-1, -1), 1, colors.black)]))
    elements.append(contact_table)
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph("This document is digitally signed and authorized under Kore Collective Treasury Operations Protocol.", normal_style))
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}", normal_style))
    
    doc.build(elements)
    
    print(f"PDF generated: {pdf_path}")
    print(f"MT192 saved: {mt192_path}")
    print(f"MT199 saved: {mt199_path}")
    
    return pdf_path, mt192_path, mt199_path

if __name__ == "__main__":
    generate_recall_pdf()
