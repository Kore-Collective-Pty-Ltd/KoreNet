"""One-off: render the Eswatini bank investment proposal MD to PDF via reportlab."""
import re
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, HRFlowable, Preformatted)

SRC = sys.argv[1]
DST = sys.argv[2]

ss = getSampleStyleSheet()
H1 = ParagraphStyle('H1', parent=ss['Heading1'], fontSize=17, spaceAfter=8, textColor=colors.HexColor('#1a2e4a'))
H2 = ParagraphStyle('H2', parent=ss['Heading2'], fontSize=13.5, spaceBefore=14, spaceAfter=6, textColor=colors.HexColor('#1a2e4a'))
H3 = ParagraphStyle('H3', parent=ss['Heading3'], fontSize=11.5, spaceBefore=10, spaceAfter=5, textColor=colors.HexColor('#2b4a6f'))
BODY = ParagraphStyle('Body', parent=ss['BodyText'], fontSize=9.5, leading=13.5, spaceAfter=6)
BULLET = ParagraphStyle('Bullet', parent=BODY, leftIndent=14, bulletIndent=4)
QUOTE = ParagraphStyle('Quote', parent=BODY, leftIndent=12, textColor=colors.HexColor('#444444'), fontName='Helvetica-Oblique')
CELL = ParagraphStyle('Cell', parent=BODY, fontSize=8.5, leading=11, spaceAfter=0)
CELLB = ParagraphStyle('CellB', parent=CELL, fontName='Helvetica-Bold', textColor=colors.white)
CODE = ParagraphStyle('Code', parent=ss['Code'], fontSize=8, leading=10)

def inline(t):
    t = t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    t = re.sub(r'`([^`]+)`', r'<font face="Courier" size="8.5">\1</font>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'\*([^*\n]+)\*', r'<i>\1</i>', t)
    t = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', t)
    return t

lines = open(SRC, encoding='utf-8').read().splitlines()
flow, i = [], 0
while i < len(lines):
    ln = lines[i]
    if not ln.strip():
        i += 1; continue
    if ln.startswith('```'):
        buf, i = [], i + 1
        while i < len(lines) and not lines[i].startswith('```'):
            buf.append(lines[i]); i += 1
        i += 1
        flow.append(Preformatted('\n'.join(buf), CODE)); flow.append(Spacer(1, 4)); continue
    if ln.startswith('|') and i + 1 < len(lines) and re.match(r'^\|[\s:|-]+\|', lines[i + 1]):
        rows = []
        while i < len(lines) and lines[i].startswith('|'):
            rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
            i += 1
        if len(rows) >= 2:
            data = [[Paragraph(inline(c), CELLB if ri == 0 else CELL) for c in row] for ri, row in enumerate(rows)]
            ncol = len(rows[0])
            tw = Table(data, colWidths=[(180 * mm - 20 * mm) / ncol] * ncol, repeatRows=1)
            tw.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a2e4a')),
                ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#9db2c8')),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f2f6fa')]),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ]))
            flow.append(tw); flow.append(Spacer(1, 7))
        continue
    if ln.startswith('# '):
        flow.append(Paragraph(inline(ln[2:]), H1)); flow.append(HRFlowable(width='100%', thickness=1.2, color=colors.HexColor('#1a2e4a'), spaceAfter=8))
    elif ln.startswith('## '):
        flow.append(Paragraph(inline(ln[3:]), H2))
    elif ln.startswith('### '):
        flow.append(Paragraph(inline(ln[4:]), H3))
    elif re.match(r'^[-*] ', ln):
        flow.append(Paragraph(inline(ln[2:]), BULLET, bulletText='\u2022'))
    elif re.match(r'^\d+\. ', ln):
        m = re.match(r'^(\d+)\. (.*)', ln)
        flow.append(Paragraph(inline(m.group(2)), BULLET, bulletText=m.group(1) + '.'))
    elif ln.startswith('> '):
        buf = []
        while i < len(lines) and lines[i].startswith('>'):
            buf.append(lines[i].lstrip('> ').strip()); i += 1
        flow.append(Paragraph(inline(' '.join(buf)), QUOTE)); continue
    elif ln.strip() == '---':
        flow.append(HRFlowable(width='100%', thickness=0.5, color=colors.HexColor('#9db2c8'), spaceBefore=4, spaceAfter=6))
    else:
        buf = [ln]
        while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r'^(#|>|\||```|[-*] |\d+\. |---)', lines[i + 1]):
            buf.append(lines[i + 1]); i += 1
        flow.append(Paragraph(inline(' '.join(x.strip() for x in buf)), BODY))
    i += 1

doc = SimpleDocTemplate(DST, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                        topMargin=16 * mm, bottomMargin=16 * mm,
                        title='Eswatini Bank Investment Proposal and KoreNet Stack Pack',
                        author='Kore Collective (Pty) Ltd')
doc.build(flow)
print('wrote', DST)
