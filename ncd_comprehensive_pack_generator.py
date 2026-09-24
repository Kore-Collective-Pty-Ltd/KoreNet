#!/usr/bin/env python3
"""
NCD Comprehensive Documentation Pack Generator - Evidence-Driven
Standard Practice for NCDs - Only includes sections for provided evidence

Usage:
    python ncd_comprehensive_pack_generator.py --manifest manifest.json --mt540 mt540.txt --output pack.pdf
"""
import argparse, json, os
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER

def generate_ncd_pack(manifest_path, output_path, mt540_path=None, intrabank_path=None, clearstream_path=None, euroclear_path=None):
    with open(manifest_path, 'r') as f: manifest = json.load(f)
    has_swift = mt540_path and os.path.exists(mt540_path)
    has_intrabank = intrabank_path and os.path.exists(intrabank_path)
    has_clearstream = clearstream_path and os.path.exists(clearstream_path)
    has_euroclear = euroclear_path and os.path.exists(euroclear_path)
    mt540_raw = open(mt540_path).read() if has_swift else None
    
    doc = SimpleDocTemplate(output_path, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    title = ParagraphStyle('T', fontSize=16, alignment=TA_CENTER, spaceAfter=12, textColor=colors.darkblue)
    section = ParagraphStyle('S', fontSize=11, spaceBefore=12, spaceAfter=6, textColor=colors.darkblue)
    normal = ParagraphStyle('N', fontSize=9, leading=11)
    mono = ParagraphStyle('M', fontSize=7, leading=8, fontName='Courier')
    center = ParagraphStyle('C', fontSize=9, alignment=TA_CENTER)
    bold = ParagraphStyle('B', fontSize=9, fontName='Helvetica-Bold')
    
    ncd = manifest.get('ncd_number','N/A'); isin = manifest.get('isin','N/A')
    principal = float(manifest.get('principal',0)); uetr = manifest.get('uetr','N/A'); trn = manifest.get('trn','N/A')
    holder = manifest.get('holder',{}); issuer = manifest.get('issuer',{}); receiver = manifest.get('receiver_bank',{})
    officer = receiver.get('officer',{})
    methods = []
    if has_swift: methods.append("SWIFT MT540")
    if has_intrabank: methods.append("Intrabank")
    if has_clearstream: methods.append("Clearstream")
    if has_euroclear: methods.append("Euroclear")
    
    story = [Spacer(1, 0.8*inch), Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", title), Paragraph("COMPREHENSIVE DOCUMENTATION PACK", title), Spacer(1, 0.3*inch)]
    data = [["NCD Number:", ncd], ["ISIN:", isin], ["Principal:", f"EUR {principal:,.2f}"], ["Holder:", holder.get('name','N/A')],
            ["Issuer:", issuer.get('bank_name','N/A')], ["Receiver:", receiver.get('bank_name','N/A')], ["Transfer:", ", ".join(methods)], ["UETR:", uetr], ["TRN:", trn]]
    t = Table(data, colWidths=[1.8*inch, 4*inch])
    t.setStyle(TableStyle([('FONTSIZE',(0,0),(-1,-1),9), ('FONTNAME',(0,0),(0,-1),'Helvetica-Bold')]))
    story.extend([t, Spacer(1,0.3*inch), Paragraph("Kore Collective (Pty) Ltd | Reg: 2020/118214/07", center), PageBreak()])
    
    # Evidence Matrix
    story.append(Paragraph("EVIDENCE MATRIX", section))
    mx = [["Evidence","Status","Included"], ["SWIFT MT540","Provided" if has_swift else "N/A","Yes" if has_swift else "No"],
          ["Intrabank","Provided" if has_intrabank else "N/A","Yes" if has_intrabank else "No"],
          ["Clearstream","Provided" if has_clearstream else "N/A","Yes" if has_clearstream else "No"],
          ["Euroclear","Provided" if has_euroclear else "N/A","Yes" if has_euroclear else "No"]]
    t = Table(mx, colWidths=[2*inch,2*inch,1.5*inch])
    t.setStyle(TableStyle([('FONTSIZE',(0,0),(-1,-1),9), ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'), ('BACKGROUND',(0,0),(-1,0),colors.lightgrey), ('GRID',(0,0),(-1,-1),0.5,colors.grey)]))
    story.extend([t, PageBreak()])
    
    # Term Sheet & Certificate
    story.append(Paragraph("SECTION A: TERM SHEET", section))
    story.append(Paragraph(f"<b>NCD:</b> {ncd} | <b>ISIN:</b> {isin} | <b>Principal:</b> EUR {principal:,.2f}", normal))
    story.append(Paragraph(f"<b>Issuer:</b> {issuer.get('bank_name','N/A')} ({issuer.get('swift_code','N/A')})", normal))
    story.append(Paragraph(f"<b>Holder:</b> {holder.get('name','N/A')} | Account: EUR:{holder.get('account_number','N/A')}", normal))
    story.append(Paragraph(f"<b>Maturity:</b> {manifest.get('maturity_date','N/A')[:10]} | <b>Interest:</b> {manifest.get('interest_rate','0')}%", normal))
    story.extend([Spacer(1,0.2*inch), Paragraph("SECTION B: NCD CERTIFICATE", section)])
    story.append(Paragraph("For Value Received, we issue this NCD Payable to BEARER or Holder.", normal))
    story.append(Paragraph("<b>1.</b> Holder may demand immediate repayment. <b>2.</b> Freely transferable. <b>3.</b> Governed by England and Wales law.", normal))
    story.append(PageBreak())
    
    # SWIFT section only if provided
    if has_swift:
        story.append(Paragraph("SECTION C: SWIFT MT540 MESSAGE", section))
        story.append(Paragraph("SWIFT MT540 (Receive Free - Securities Transfer)", bold))
        for line in mt540_raw.strip().split('\n'): story.append(Paragraph(line.replace('<','&lt;').replace('>','&gt;'), mono))
        story.extend([Spacer(1,0.2*inch), Paragraph("SWIFT TRACKING:", bold)])
        story.append(Paragraph(f"1. SWIFT Alliance: Search UETR: {uetr}", normal))
        story.append(Paragraph(f"2. Search TRN: {trn}", normal))
        if officer: story.append(Paragraph(f"3. Contact: {officer.get('name','N/A')} ({officer.get('email','N/A')})", normal))
        story.append(PageBreak())
    
    story.extend([Paragraph("="*60, mono), Paragraph("END OF NCD DOCUMENTATION PACK", center), Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%d %B %Y %H:%M:%S UTC')}", center)])
    doc.build(story)
    return output_path

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", required=True); p.add_argument("--output", required=True)
    p.add_argument("--mt540"); p.add_argument("--intrabank-receipt"); p.add_argument("--clearstream-screenshot"); p.add_argument("--euroclear-screenshot")
    a = p.parse_args()
    print(f"Generated: {generate_ncd_pack(a.manifest, a.output, a.mt540, a.intrabank_receipt, a.clearstream_screenshot, a.euroclear_screenshot)}")
