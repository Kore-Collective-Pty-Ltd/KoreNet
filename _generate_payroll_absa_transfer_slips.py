"""
Generate Emergency Payroll Transfer Slips for all ABSA employees.
Scans all payroll runs and generates one transfer slip per employee-run combo.
"""
import os, zipfile, json, re
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT

BASE     = r"C:\Code\KoreNetFinal\KoreNet"
EPR_BASE = os.path.join(BASE, "deployments", "sovereign_evidence", "emergency_payroll")
OUT_DIR  = os.path.join(BASE, "absa_payroll_transfer_slips")
os.makedirs(OUT_DIR, exist_ok=True)

NOW     = datetime.now()
TS      = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR = NOW.strftime("%d %B %Y")

# ── Brand ──────────────────────────────────────────────────────────────────────
ABSA_RED   = colors.HexColor("#E31837")
KORE_DARK  = colors.HexColor("#1A1A2E")
KORE_GOLD  = colors.HexColor("#D4AF37")
KORE_GREEN = colors.HexColor("#1A7A1A")
LIGHT      = colors.HexColor("#F5F5F5")
MID        = colors.HexColor("#CCCCCC")
W          = colors.white

def ps(name, **kw):
    return ParagraphStyle(name, **kw)

# ── Scan all EPR runs for ABSA employees ──────────────────────────────────────
print("Scanning payroll runs...")
absa_payments = []
seen = set()  # dedupe by (employee_id, run_id)

for run_dir in sorted(os.listdir(EPR_BASE)):
    run_path = os.path.join(EPR_BASE, run_dir)
    if not os.path.isdir(run_path):
        continue
    payments_path = os.path.join(run_path, "payments")
    if not os.path.isdir(payments_path):
        continue
    
    # Extract date from runbook ID: EPR-RB-YYYYMMDD...
    m = re.match(r'EPR-RB-(\d{4})(\d{2})(\d{2})', run_dir)
    run_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else "Unknown"

    for emp_dir in sorted(os.listdir(payments_path)):
        rec_path = os.path.join(payments_path, emp_dir, "payment_record.json")
        if not os.path.exists(rec_path):
            continue
        try:
            rec = json.loads(open(rec_path, encoding='utf-8', errors='ignore').read())
        except:
            continue
        
        crm = rec.get("crmSnapshot", {})
        bic  = crm.get("bic", "")
        acct = crm.get("account", "")
        
        # Only include ABSA accounts
        is_absa = ("ABSA" in bic.upper()) or bool(re.match(r'^4\d{9}$', str(acct)))
        if not is_absa:
            continue
        
        emp_id  = rec.get("beneficiaryId", "")
        key = (emp_id, run_dir)
        if key in seen:
            continue
        seen.add(key)
        
        absa_payments.append({
            "run_id":      run_dir,
            "run_date":    run_date,
            "emp_id":      emp_id,
            "name":        rec.get("beneficiaryName", emp_dir),
            "amount":      rec.get("amount", 0),
            "currency":    rec.get("currency", "ZAR"),
            "account":     acct,
            "bic":         bic,
            "email":       crm.get("email", ""),
            "status":      rec.get("status", ""),
            "rail":        rec.get("rail", "SAMOS_RTGS"),
            "anchor":      rec.get("korechainAnchor", ""),
            "kip_session": rec.get("kip_session_id", ""),
        })

print(f"Found {len(absa_payments)} ABSA payroll payments across {len(set(p['run_id'] for p in absa_payments))} runs")
for p in absa_payments[:5]:
    print(f"  {p['run_date']}  {p['name']:<35}  ABSA {p['account']}  ZAR {p['amount']:,.2f}")


def fmt_amount(a, ccy="ZAR"):
    try:
        v = float(a)
        return f"{ccy} {v:,.2f}"
    except:
        return str(a)


def make_transfer_slip(p, out_dir):
    safe_name = re.sub(r'[^\w\-]', '_', p['name'])[:30]
    run_short  = p['run_id'][-8:]
    fname = f"TransferSlip_{run_short}_{p['emp_id']}_{safe_name}_ABSA.pdf"
    path  = os.path.join(out_dir, fname)

    doc = SimpleDocTemplate(path, pagesize=A4,
                             topMargin=15*mm, bottomMargin=15*mm,
                             leftMargin=15*mm, rightMargin=15*mm)
    E = []

    # ── Header ──
    hdr = Table([[
        Paragraph("KORE COLLECTIVE PTY LTD", ps('CO', fontSize=13, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph("EMERGENCY PAYROLL", ps('EP', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ],[
        Paragraph("EMPLOYEE TRANSFER SLIP — ABSA BANK LIMITED", ps('TT', fontSize=10, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"KoreNet v7.7.7", ps('VV', fontSize=8, fontName='Helvetica-Bold', textColor=ABSA_RED, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 35*mm])
    hdr.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_DARK),
        ('BACKGROUND', (0,1), (-1,1), ABSA_RED),
        ('PADDING',    (0,0), (-1,-1), 7),
        ('LINEBELOW',  (0,1), (-1,1), 2, KORE_GOLD),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(hdr)
    E.append(Spacer(1, 5*mm))

    # ── Reference bar ──
    ref = f"SLIP-{p['run_id']}-{p['emp_id']}"
    E.append(Table([[
        Paragraph(f"Runbook: {p['run_id']}", ps('RB', fontSize=7, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
        Paragraph(f"Slip Ref: {ref}", ps('SR', fontSize=7, fontName='Helvetica', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"Date: {p['run_date']}", ps('DT', fontSize=7, fontName='Helvetica', textColor=W, alignment=TA_CENTER)),
    ]], colWidths=[65*mm, 70*mm, 48*mm]))
    E[-1].setStyle(TableStyle([('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#0A0A0A")), ('PADDING', (0,0), (-1,-1), 4)]))
    E.append(Spacer(1, 5*mm))

    # ── SENDING PARTY ──
    E.append(Paragraph("REMITTER DETAILS (SENDER)", ps('SH', fontSize=9, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1, color=KORE_DARK))
    E.append(Spacer(1, 2*mm))
    send = [
        ["Company:",       "Kore Collective Pty Ltd",              "Reg No:",     "2020/118214/07"],
        ["Address:",       "169 Trichardts Street, Parkrand, Boksburg 1495", "VAT No:", "4970293919"],
        ["Sending Bank:",  "First National Bank — FNB",            "Swift:",       "FIRNZAJJ"],
        ["Account:",       "62792142095 (Treasury)",               "Branch:",      "250655"],
        ["Authorised By:", "Bryan Wayne Maiden (Sole Signatory)",  "System:",      "KoreNet Sovereign Stack v7.7.7"],
    ]
    st = Table(send, colWidths=[35*mm, 70*mm, 25*mm, 53*mm])
    st.setStyle(TableStyle([
        ('FONTNAME',   (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME',   (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 8),
        ('BACKGROUND', (0,0), (0,-1), LIGHT),
        ('BACKGROUND', (2,0), (2,-1), LIGHT),
        ('GRID',       (0,0), (-1,-1), 0.3, MID),
        ('PADDING',    (0,0), (-1,-1), 5),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(st)
    E.append(Spacer(1, 5*mm))

    # ── BENEFICIARY ──
    E.append(Paragraph("BENEFICIARY DETAILS (ABSA ACCOUNT)", ps('BH', fontSize=9, fontName='Helvetica-Bold', textColor=ABSA_RED, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1, color=ABSA_RED))
    E.append(Spacer(1, 2*mm))
    ben = [
        ["Employee Name:",   p['name'],                 "Employee ID:", p['emp_id']],
        ["Bank:",            "ABSA Bank Limited",        "Swift BIC:",   p['bic'] or "ABSAZAJJXXX"],
        ["Account Number:",  str(p['account']),          "Branch Code:", "632005 (Corporate Banking)"],
        ["Email:",           p['email'] or "—",          "Rail:",        p['rail'].replace('_', ' ')],
    ]
    bt = Table(ben, colWidths=[35*mm, 70*mm, 30*mm, 48*mm])
    bt.setStyle(TableStyle([
        ('FONTNAME',   (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME',   (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 8),
        ('BACKGROUND', (0,0), (0,-1), LIGHT),
        ('BACKGROUND', (2,0), (2,-1), LIGHT),
        ('TEXTCOLOR',  (1,0), (1,0), colors.HexColor("#1A5C8F")),
        ('FONTNAME',   (1,0), (1,0), 'Helvetica-Bold'),
        ('TEXTCOLOR',  (1,2), (1,2), colors.HexColor("#1A5C8F")),
        ('FONTNAME',   (1,2), (1,2), 'Helvetica-Bold'),
        ('GRID',       (0,0), (-1,-1), 0.3, MID),
        ('PADDING',    (0,0), (-1,-1), 5),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(bt)
    E.append(Spacer(1, 5*mm))

    # ── PAYMENT ──
    E.append(Paragraph("PAYMENT DETAILS", ps('PH', fontSize=9, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1, color=KORE_DARK))
    E.append(Spacer(1, 2*mm))
    pay = [
        ["Amount:",         fmt_amount(p['amount'], p['currency']),  "Currency:", p['currency']],
        ["Value Date:",     p['run_date'],                           "Cycle:",    "T+0 — Same Day Settlement"],
        ["Payment Ref:",    f"EPR-{p['emp_id']}-{p['run_id'][-8:]}","Status:",   p['status'].replace('_', ' ')],
        ["Settlement:",     "SAMOS RTGS",                           "GFO:",      "GFO-777 PROTOCOL ACTIVE"],
        ["LICK Anchor:",    p['anchor'] or f"LICK-EPR-{p['run_id'][-8:]}-{p['emp_id']}", "PNR:", "ARMED / GO-LIVE"],
    ]
    pt = Table(pay, colWidths=[35*mm, 70*mm, 25*mm, 53*mm])
    pt.setStyle(TableStyle([
        ('FONTNAME',   (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME',   (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 8),
        ('BACKGROUND', (0,0), (0,-1), LIGHT),
        ('BACKGROUND', (2,0), (2,-1), LIGHT),
        ('TEXTCOLOR',  (1,0), (1,0), colors.HexColor("#006600")),
        ('FONTNAME',   (1,0), (1,0), 'Helvetica-Bold'),
        ('FONTSIZE',   (1,0), (1,0), 11),
        ('GRID',       (0,0), (-1,-1), 0.3, MID),
        ('PADDING',    (0,0), (-1,-1), 5),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(pt)
    E.append(Spacer(1, 6*mm))

    # ── Signature ──
    sig = Table([[
        Paragraph("____________________________\n<b>Bryan Wayne Maiden</b>\nSole Signatory\nKore Collective Pty Ltd\n+27738555959",
                  ps('Sg', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=11)),
        Paragraph("____________________________\n<b>ABSA Bank Limited</b>\nReceiving Bank\nABSAZAJJ — Branch 632005",
                  ps('Sg2', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=11)),
        Paragraph(f"____________________________\n<b>KoreNet v7.7.7</b>\nGFO-777 | PNR ARMED\n{p['run_date']}\nEmergency Payroll",
                  ps('Sg3', fontSize=7.5, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER, leading=11)),
    ]], colWidths=[59*mm, 62*mm, 62*mm])
    sig.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), KORE_DARK),
        ('ALIGN',      (0,0), (-1,-1), 'CENTER'),
        ('PADDING',    (0,0), (-1,-1), 8),
        ('BOX',        (0,0), (-1,-1), 1.5, KORE_GOLD),
    ]))
    E.append(sig)
    E.append(Spacer(1, 3*mm))
    E.append(HRFlowable(width="100%", thickness=1, color=ABSA_RED))
    E.append(Spacer(1, 1*mm))
    E.append(Paragraph(
        f"KoreNet Sovereign Stack v7.7.7 | Emergency Payroll Transfer Slip | "
        f"ABSA Bank Limited ABSAZAJJ | Runbook: {p['run_id']} | "
        f"Employee: {p['name']} | {DATE_STR} | LICK Anchored | PNR Armed | GFO-777",
        ps('FT', fontSize=5.5, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(E)
    return path


# ── Generate ──────────────────────────────────────────────────────────────────
print(f"\nGenerating transfer slips for {len(absa_payments)} ABSA payroll payments...")
paths = []
for i, p in enumerate(absa_payments, 1):
    path = make_transfer_slip(p, OUT_DIR)
    paths.append(path)
    print(f"  [{i:02d}/{len(absa_payments)}] {os.path.basename(path)}")

# ── Summary slip ──────────────────────────────────────────────────────────────
def make_summary_slip(payments, out_dir):
    out = os.path.join(out_dir, f"SUMMARY_All_ABSA_Payroll_Slips_{TS}.pdf")
    doc = SimpleDocTemplate(out, pagesize=A4,
                             topMargin=12*mm, bottomMargin=12*mm,
                             leftMargin=10*mm, rightMargin=10*mm)
    E = []
    b = Table([[
        Paragraph("KORE COLLECTIVE — EMERGENCY PAYROLL: ALL ABSA TRANSFER SLIPS SUMMARY", ps('T', fontSize=11, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"v7.7.7 | {DATE_STR}", ps('S', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[147*mm, 40*mm])
    b.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('PADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,-1),(-1,-1),2,KORE_GOLD)]))
    E.append(b); E.append(Spacer(1,4*mm))

    total = sum(float(p['amount']) for p in payments)
    st = Table([[
        "Total Slips:", str(len(payments)),
        "Total Amount:", f"ZAR {total:,.2f}",
        "Bank:", "ABSA Bank Limited ABSAZAJJ",
    ]], colWidths=[30*mm,20*mm,30*mm,50*mm,18*mm,40*mm])
    st.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),ABSA_RED),('TEXTCOLOR',(0,0),(-1,-1),W),('FONTNAME',(0,0),(-1,-1),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),('PADDING',(0,0),(-1,-1),5)]))
    E.append(st); E.append(Spacer(1,4*mm))

    hdr = [["#","Runbook Date","Employee Name","Emp ID","ABSA Account","Amount ZAR","Status"]]
    for i, p in enumerate(payments, 1):
        hdr.append([str(i), p['run_date'],
                    Paragraph(p['name'], ps('n', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, leading=9)),
                    p['emp_id'],
                    str(p['account']),
                    f"{float(p['amount']):,.2f}",
                    p['status'].replace('_',' ')])
    t = Table(hdr, colWidths=[8*mm,22*mm,52*mm,22*mm,30*mm,28*mm,26*mm], repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,0),7.5),
        ('FONTSIZE',(0,1),(-1,-1),7),('GRID',(0,0),(-1,-1),0.3,MID),
        ('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[W,LIGHT]),
        ('ALIGN',(5,1),(5,-1),'RIGHT'),
    ]))
    E.append(t)
    E.append(Spacer(1,4*mm))

    # Total row
    tot_row = Table([[
        Paragraph(f"TOTAL ABSA PAYROLL: ZAR {total:,.2f}", ps('TR', fontSize=10, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[188*mm])
    tot_row.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('PADDING',(0,0),(-1,-1),8),('BOX',(0,0),(-1,-1),1.5,KORE_GOLD)]))
    E.append(tot_row)
    E.append(Spacer(1,3*mm))
    E.append(Paragraph(
        f"Kore Collective Pty Ltd | Emergency Payroll | ABSA Bank Limited ABSAZAJJ | "
        f"Generated: {DATE_STR} | KoreNet v7.7.7 | Bryan Wayne Maiden — Sole Signatory | "
        f"LICK Anchored | PNR Armed | GFO-777",
        ps('ft', fontSize=5.5, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
    ))
    doc.build(E)
    return out

print("\nGenerating summary slip...")
summary = make_summary_slip(absa_payments, OUT_DIR)
paths.append(summary)
print(f"  {os.path.basename(summary)}")

# ── ZIP ────────────────────────────────────────────────────────────────────────
zname = os.path.join(BASE, f"ABSA_Payroll_Transfer_Slips_v7.7.7_{TS}.zip")
with zipfile.ZipFile(zname, 'w', zipfile.ZIP_DEFLATED) as zf:
    for f in paths:
        zf.write(f, os.path.basename(f))

sz = round(os.path.getsize(zname)/(1024*1024), 2)
total_zar = sum(float(p['amount']) for p in absa_payments)
print(f"\n{'='*60}")
print(f"ZIP:    {os.path.basename(zname)} ({sz} MB)")
print(f"Slips:  {len(absa_payments)} transfer slips + 1 summary")
print(f"Total:  ZAR {total_zar:,.2f}")
print("DONE")
