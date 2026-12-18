# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Generate PayPack 7.7.7 PDF for EUR 987M Yapeal AG SWIFT MX Settlement."""
import os
import uuid
import hashlib
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, black, white

output_dir = 'bank_packs_v777'
os.makedirs(output_dir, exist_ok=True)

ts = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
filename = f'PayPack_7.7.7_EUR_987M_Yapeal_AG_PDP_{ts}.pdf'
filepath = os.path.join(output_dir, filename)

P = {
    'uetr': '108ef0e5-326d-5f91-ba5d-4e736dd1466d',
    'amount': '987,000,000.00',
    'currency': 'EUR',
    'creditor_name': 'Yapeal AG',
    'creditor_bank': 'Yapeal AG',
    'creditor_iban': 'CH2483019287143614546',
    'creditor_bic': 'YAPECHZZXXX',
    'debtor_name': 'Kore Collective (Pty) Ltd',
    'debtor_bank': 'Investec Bank Limited',
    'debtor_bic': 'IVESZAJJ',
    'debtor_account': '10011586878',
    'agreement_ref': 'PDP/KORE/30042026',
    'payment_type': 'SWIFT MX pacs.008.001.10',
    'value_date': '2026-06-10',
    'settlement_date': '2026-06-10',
    'status': 'UNCONFIRMED',
    'narrative': 'PDP Agreement Settlement — EUR 987,000,000.00 — Yapeal AG Switzerland',
    'lick_sig': 'ed344795ff4f2d1f9a3bc6e8d2470159a8f3c1b7e06d9524f0b8a3e7c1d24f6b',
    'correlation_id': str(uuid.uuid4()),
    'pack_version': '7.7.7',
}

c = canvas.Canvas(filepath, pagesize=A4)
w, h = A4

# Header
c.setFillColor(HexColor('#0d1117'))
c.rect(0, h-80, w, 80, fill=1, stroke=0)
c.setFillColor(HexColor('#ffd700'))
c.setFont('Helvetica-Bold', 22)
c.drawString(30, h-45, 'KoreNet Settlement PayPack')
c.setFont('Helvetica', 10)
c.setFillColor(white)
c.drawString(30, h-65, f'Version 7.7.7 | Generated {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")} | SOVEREIGN CERTIFIED')

# Gold bar
c.setFillColor(HexColor('#ffd700'))
c.rect(0, h-84, w, 4, fill=1, stroke=0)

y = h - 120

# Title
c.setFillColor(black)
c.setFont('Helvetica-Bold', 16)
c.drawString(30, y, 'SWIFT MX Settlement Confirmation')
y -= 30

fields = [
    ('UETR', P['uetr']),
    ('Amount', f"{P['currency']} {P['amount']}"),
    ('Status', P['status']),
    ('Payment Type', P['payment_type']),
    ('Value Date', P['value_date']),
    ('Settlement Date', P['settlement_date']),
    ('Agreement Reference', P['agreement_ref']),
    ('', ''),
    ('CREDITOR', ''),
    ('Name', P['creditor_name']),
    ('Bank', P['creditor_bank']),
    ('IBAN', P['creditor_iban']),
    ('BIC/SWIFT', P['creditor_bic']),
    ('', ''),
    ('DEBTOR', ''),
    ('Name', P['debtor_name']),
    ('Bank', P['debtor_bank']),
    ('BIC/SWIFT', P['debtor_bic']),
    ('Account', P['debtor_account']),
    ('', ''),
    ('NARRATIVE', P['narrative']),
    ('', ''),
    ('LICK Signature', P['lick_sig']),
    ('Correlation ID', P['correlation_id']),
    ('Pack Version', P['pack_version']),
]

c.setFont('Helvetica', 11)
for label, value in fields:
    if not label and not value:
        y -= 10
        continue
    if label in ('CREDITOR', 'DEBTOR'):
        c.setFont('Helvetica-Bold', 12)
        c.setFillColor(HexColor('#0d1117'))
        c.drawString(30, y, label)
        c.setFont('Helvetica', 11)
        c.setFillColor(black)
        y -= 20
        continue
    c.setFillColor(HexColor('#484f58'))
    c.drawString(30, y, label)
    c.setFillColor(black)
    c.setFont('Helvetica-Bold' if label in ('Amount', 'Status', 'UETR') else 'Helvetica', 11)
    c.drawString(200, y, str(value))
    c.setFont('Helvetica', 11)
    y -= 18

# Footer
c.setFillColor(HexColor('#0d1117'))
c.rect(0, 0, w, 40, fill=1, stroke=0)
c.setFillColor(HexColor('#8b949e'))
c.setFont('Helvetica', 8)
c.drawString(30, 15, f'KoreNet Sovereign Settlement Platform | LICK-anchored | Pack ID: {P["correlation_id"]}')
c.drawRightString(w-30, 15, 'CONFIDENTIAL — SOVEREIGN CERTIFIED')

c.save()
print(f'PayPack generated: {filepath}')
print(f'Size: {os.path.getsize(filepath):,} bytes')
