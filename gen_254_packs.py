import json, os
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

os.makedirs('pay_pack_v777_output', exist_ok=True)
rows = json.load(open(r'C:\Users\BRYANM~1\AppData\Local\Temp\instructions.json'))
ss = getSampleStyleSheet()
now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

for r in rows:
    u = r['u']; fn = f'pay_pack_v777_output/PAY_PACK_V777_{u}_{r["c"]}.pdf'
    doc = SimpleDocTemplate(fn, pagesize=A4)
    data = [
        ['Payment Reference', u], ['Amount', f'{r["a"]:,.2f} {r["c"]}'],
        ['Debtor BIC', 'LISAZAJJ'], ['Creditor BIC', r['b']],
        ['Creditor Account', r['acct']], ['Settlement', 'Universal Settlement — orchestration routed'],
        ['Status', 'INSTRUCTION_RECORDED / POSITION_POSTED'], ['Issued', now],
        ['Protocol', 'KUSDv2 ceremony — KoreChain 7777 | LISAZAJJ SWIFT'],
    ]
    t = Table(data, colWidths=[2*inch, 4.5*inch])
    t.setStyle(TableStyle([
        ('FONTSIZE',(0,0),(-1,-1),9),('GRID',(0,0),(-1,-1),0.5,colors.grey),
        ('BACKGROUND',(0,0),(0,-1),colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR',(0,0),(0,-1),colors.white),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),8),
    ]))
    doc.build([Paragraph('<b>KORENET — PAY PACK V7.7.7 / PROOF OF PAYMENT</b>', ss['Title']),
               Spacer(1,12), Paragraph('<i>Sovereign settlement instruction — immutable record</i>', ss['Italic']),
               Spacer(1,10), t])
print(len(rows), 'packs written')
