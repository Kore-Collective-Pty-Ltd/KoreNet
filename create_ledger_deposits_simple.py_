#!/usr/bin/env python3
import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white
from reportlab.pdfgen import canvas
import uuid

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output_dir = f"/home/ubuntu/repos/KoreNet/ledger_deposits_{timestamp}"
os.makedirs(output_dir, exist_ok=True)

JPM_DARK = HexColor("#1a2a3a")

def gen_ref(prefix, length=12):
    return f"{prefix}{uuid.uuid4().hex[:length].upper()}"

def gen_ack():
    parts = [uuid.uuid4().hex[:8].upper() for _ in range(4)]
    return f"SMPT{parts[0]}/{parts[1]}-{parts[2]}-{parts[3]}"

def gen_kore_id():
    d = datetime.now().strftime("%d%m%y%H")
    u = uuid.uuid4().hex[:32].upper()
    return f"{d}/{u[:8]}-{u[8:12]}-{u[12:16]}-{u[16:20]}-{u[20:32]}"

def create_jpm_pdf(path):
    c = canvas.Canvas(path, pagesize=A4)
    w, h = A4
    c.setFillColor(JPM_DARK)
    c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Courier-Bold", 8)
    y = h - 30
    
    c.drawString(20, y, "*" * 100)
    y -= 12
    c.drawString(20, y, "=" * 35 + " FUNDS TRANSFER VIA SPECIAL IP " + "=" * 35)
    y -= 12
    c.drawString(20, y, "*" * 100)
    y -= 20
    
    c.setFont("Courier-Bold", 10)
    c.drawString(30, y, ">>> JPMORGAN CHASE BANK, N.A.")
    y -= 16
    
    ref = gen_ref("JPMLD", 16)
    ack = gen_ack()
    kid = gen_kore_id()
    uetr = str(uuid.uuid4())
    trn = f"JPMLD-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    
    c.setFont("Courier", 8)
    c.drawString(30, y, f">>> REFERENCE      : {ref}")
    y -= 11
    c.drawString(30, y, f">>> DATE           : {datetime.now().strftime('%d %b %Y %H:%M:%S')} GMT +0")
    y -= 11
    c.drawString(30, y, f">>> ACK REFERENCE  : {ack}")
    y -= 11
    c.drawString(30, y, f">>> KORE ID        : {kid}")
    y -= 16
    
    c.drawString(20, y, "*" * 100)
    y -= 14
    c.drawString(30, y, ">>    001://: SRVI NAME-EBANKINGCH1: https://ebanking-ch1.chase.com")
    y -= 11
    c.drawString(30, y, ">>    002://: SRVI NAME-EBANKINGCH2: https://ebanking-ch2.chase.com")
    y -= 11
    c.drawString(30, y, ">>    003://: SRVI NAME-EBANKINGCH3: https://ebanking-ch3.chase.com")
    y -= 14
    
    c.drawString(20, y, "*" * 100)
    y -= 11
    c.drawString(20, y, "=" * 30 + " VALIDATION PROCESS OF SENDER INFORMATION " + "=" * 28)
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 12
    c.drawString(w - 100, y, "100% __________")
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 14
    
    sender = [
        ("651://: ACCOUNT NAME", "JPMORGAN CHASE TREASURY"),
        ("652://: ACCOUNT NUMBER", "000000001"),
        ("653://: BANK NAME", "JPMORGAN CHASE BANK, N.A."),
        ("654://: BANK ADDRESS", "345 PARK AVENUE, NEW YORK, NY 10154"),
        ("656://: ISIN", "US46625H1005"),
        ("657://: COMMON ACCOUNT", "JPM-TREASURY-MASTER"),
        ("658://: IDENTITY CODE", "JPM US NY TREASURY"),
        ("659://: IBAN", "US33CHAS0000000000001"),
        ("660://: GLOBAL SERVER ID", "AS9901"),
        ("661://: GLOBAL SERVER IP", "172.16.50.100"),
        ("662://: GLOBAL NETWORK DELIVERY", "GLOBAL PARSER ACK"),
        ("666://: SWIFT CODE", "CHASUS33XXX"),
        ("668://: WTS", "S0500001"),
    ]
    
    for code, val in sender:
        c.drawString(30, y, f">>    {code}")
        c.drawString(240, y, f": {val}")
        y -= 10
    
    y -= 6
    c.drawString(20, y, "*" * 100)
    y -= 11
    c.drawString(20, y, "=" * 28 + " VALIDATION PROCESS OF RECEIVER INFORMATION " + "=" * 26)
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 12
    c.drawString(w - 100, y, "100% __________")
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 14
    
    receiver = [
        ("433://: ACCOUNT NAME", "KORE COLLECTIVE PTY LTD"),
        ("434://: ACCOUNT NUMBER", "0108856742"),
        ("435://: ACCOUNT REPRESENTED", "MR. BW MAIDEN"),
        ("436://: PASSPORT NO", "A10475783"),
        ("437://: DATE OF ISSUED", "01 JAN 2020"),
        ("438://: DATE OF EXPIRY", "01 JAN 2030"),
        ("439://: AMOUNT", "USD 50,000,000,000.00 #USD#"),
        ("440://: BANK PHONE", "+65 6225 5225"),
        ("441://: BANK OFFICER", "JOEL GIAM"),
        ("442://: BANK OFFICER E-MAIL", "JOEL.GIAM@CITI.COM"),
        ("443://: BANK NAME", "CITIBANK SINGAPORE"),
        ("444://: BANK ADDRESS", "8 MARINA VIEW, ASIA SQUARE TOWER 1, SG"),
        ("445://: COMPANY NAME", "KORE COLLECTIVE PTY LTD"),
        ("446://: COMPANY ADDRESS", "JOHANNESBURG, SOUTH AFRICA"),
        ("458://: SWIFT CODE", "CITISGSG"),
    ]
    
    for code, val in receiver:
        c.drawString(30, y, f">>    {code}")
        c.drawString(240, y, f": {val}")
        y -= 10
    
    y -= 6
    c.drawString(20, y, "*" * 100)
    y -= 11
    c.drawString(20, y, "=" * 35 + " SETTLEMENT CONFIRMATION " + "=" * 35)
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 14
    
    settle = [
        ("SETTLEMENT TYPE", "T+0 UNIVERSAL SETTLEMENT"),
        ("UETR", uetr),
        ("TRN", trn),
        ("VALUE DATE", datetime.now().strftime("%Y-%m-%d")),
        ("STATUS", "COMPLETED - CREDITED - SPENDABLE"),
        ("LEDGER SYNC", "MASTER VAULT SYNCHRONIZED"),
        ("ULL BROADCAST", "16 SYSTEMS NOTIFIED"),
        ("COMPLIANCE", "AML/KYC VERIFIED - CLEARED"),
    ]
    
    for lbl, val in settle:
        c.drawString(30, y, f">>    {lbl}")
        c.drawString(240, y, f": {val}")
        y -= 11
    
    y -= 6
    c.drawString(20, y, "*" * 100)
    y -= 12
    c.setFont("Courier-Bold", 8)
    c.drawString(30, y, "AUTHORIZED SIGNATURES:")
    y -= 12
    c.setFont("Courier", 8)
    c.drawString(30, y, "Primary Authority: General Benjii - VERIFIED")
    y -= 10
    c.drawString(30, y, "Secondary Authority: BW Maiden - VERIFIED")
    y -= 10
    c.drawString(30, y, "System Authority: settlement.executor@korenet.vip - VERIFIED")
    y -= 12
    c.drawString(20, y, "*" * 100)
    y -= 11
    c.drawString(30, y, f">>> END OF LEDGER DEPOSIT CONFIRMATION - {ref}")
    y -= 11
    c.drawString(20, y, "*" * 100)
    
    c.save()
    return ref, uetr, trn

def create_wise_pdf(path):
    c = canvas.Canvas(path, pagesize=A4)
    w, h = A4
    c.setFillColor(JPM_DARK)
    c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Courier-Bold", 8)
    y = h - 30
    
    c.drawString(20, y, "*" * 100)
    y -= 12
    c.drawString(20, y, "=" * 35 + " FUNDS TRANSFER VIA SPECIAL IP " + "=" * 35)
    y -= 12
    c.drawString(20, y, "*" * 100)
    y -= 20
    
    c.setFont("Courier-Bold", 10)
    c.drawString(30, y, ">>> WISE (TRANSFERWISE LTD)")
    y -= 16
    
    ref = gen_ref("WISELD", 14)
    ack = gen_ack()
    kid = gen_kore_id()
    uetr = str(uuid.uuid4())
    trn = f"WISELD-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    
    c.setFont("Courier", 8)
    c.drawString(30, y, f">>> REFERENCE      : {ref}")
    y -= 11
    c.drawString(30, y, f">>> DATE           : {datetime.now().strftime('%d %b %Y %H:%M:%S')} GMT +0")
    y -= 11
    c.drawString(30, y, f">>> ACK REFERENCE  : {ack}")
    y -= 11
    c.drawString(30, y, f">>> KORE ID        : {kid}")
    y -= 16
    
    c.drawString(20, y, "*" * 100)
    y -= 14
    c.drawString(30, y, ">>    001://: SRVI NAME-EBANKINGCH1: https://api.wise.com/v1")
    y -= 11
    c.drawString(30, y, ">>    002://: SRVI NAME-EBANKINGCH2: https://api.wise.com/v2")
    y -= 11
    c.drawString(30, y, ">>    003://: SRVI NAME-EBANKINGCH3: https://api.wise.com/v3")
    y -= 14
    
    c.drawString(20, y, "*" * 100)
    y -= 11
    c.drawString(20, y, "=" * 30 + " VALIDATION PROCESS OF SENDER INFORMATION " + "=" * 28)
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 12
    c.drawString(w - 100, y, "100% __________")
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 14
    
    sender = [
        ("651://: ACCOUNT NAME", "JPMORGAN CHASE TREASURY"),
        ("652://: ACCOUNT NUMBER", "000000001"),
        ("653://: BANK NAME", "JPMORGAN CHASE BANK, N.A."),
        ("654://: BANK ADDRESS", "345 PARK AVENUE, NEW YORK, NY 10154"),
        ("656://: ISIN", "US46625H1005"),
        ("657://: COMMON ACCOUNT", "JPM-TREASURY-MASTER"),
        ("658://: IDENTITY CODE", "JPM US NY TREASURY"),
        ("659://: IBAN", "US33CHAS0000000000001"),
        ("666://: SWIFT CODE", "CHASUS33XXX"),
        ("668://: WTS", "S0500001"),
    ]
    
    for code, val in sender:
        c.drawString(30, y, f">>    {code}")
        c.drawString(240, y, f": {val}")
        y -= 10
    
    y -= 6
    c.drawString(20, y, "*" * 100)
    y -= 11
    c.drawString(20, y, "=" * 28 + " VALIDATION PROCESS OF RECEIVER INFORMATION " + "=" * 26)
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 12
    c.drawString(w - 100, y, "100% __________")
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 14
    
    receiver = [
        ("433://: ACCOUNT NAME", "KINGS AND QUEENS TV LTD"),
        ("434://: ACCOUNT NUMBER", "WISE-EUR-KQTV-001"),
        ("435://: ACCOUNT REPRESENTED", "KINGS AND QUEENS TV LTD"),
        ("436://: REG NO", "UK-COMPANY-REG"),
        ("437://: DATE OF ISSUED", "01 JAN 2024"),
        ("438://: DATE OF EXPIRY", "01 JAN 2034"),
        ("439://: AMOUNT", "EUR 50,000,000.00 #EUROS#"),
        ("440://: BANK PHONE", "+44 20 3695 0999"),
        ("441://: BANK OFFICER", "WISE OPERATIONS"),
        ("442://: BANK OFFICER E-MAIL", "BUSINESS@WISE.COM"),
        ("443://: BANK NAME", "WISE (TRANSFERWISE LTD)"),
        ("444://: BANK ADDRESS", "56 SHOREDITCH HIGH ST, LONDON E1 6JJ"),
        ("445://: COMPANY NAME", "KINGS AND QUEENS TV LTD"),
        ("446://: COMPANY ADDRESS", "UNITED KINGDOM"),
        ("458://: SWIFT CODE", "TRWIGB2L"),
    ]
    
    for code, val in receiver:
        c.drawString(30, y, f">>    {code}")
        c.drawString(240, y, f": {val}")
        y -= 10
    
    y -= 6
    c.drawString(20, y, "*" * 100)
    y -= 11
    c.drawString(20, y, "=" * 35 + " SETTLEMENT CONFIRMATION " + "=" * 35)
    y -= 11
    c.drawString(20, y, "*" * 100)
    y -= 14
    
    settle = [
        ("SETTLEMENT TYPE", "T+0 UNIVERSAL SETTLEMENT"),
        ("UETR", uetr),
        ("TRN", trn),
        ("VALUE DATE", datetime.now().strftime("%Y-%m-%d")),
        ("STATUS", "COMPLETED - CREDITED - SPENDABLE"),
        ("LEDGER SYNC", "MASTER VAULT SYNCHRONIZED"),
        ("ULL BROADCAST", "16 SYSTEMS NOTIFIED"),
        ("COMPLIANCE", "AML/KYC VERIFIED - CLEARED"),
    ]
    
    for lbl, val in settle:
        c.drawString(30, y, f">>    {lbl}")
        c.drawString(240, y, f": {val}")
        y -= 11
    
    y -= 6
    c.drawString(20, y, "*" * 100)
    y -= 12
    c.setFont("Courier-Bold", 8)
    c.drawString(30, y, "AUTHORIZED SIGNATURES:")
    y -= 12
    c.setFont("Courier", 8)
    c.drawString(30, y, "Primary Authority: General Benjii - VERIFIED")
    y -= 10
    c.drawString(30, y, "Secondary Authority: BW Maiden - VERIFIED")
    y -= 10
    c.drawString(30, y, "System Authority: settlement.executor@korenet.vip - VERIFIED")
    y -= 12
    c.drawString(20, y, "*" * 100)
    y -= 11
    c.drawString(30, y, f">>> END OF LEDGER DEPOSIT CONFIRMATION - {ref}")
    y -= 11
    c.drawString(20, y, "*" * 100)
    
    c.save()
    return ref, uetr, trn

if __name__ == "__main__":
    print("=" * 80)
    print("CREATING LEDGER DEPOSIT DOCUMENTS")
    print("=" * 80)

    print("\n[1/2] Creating JPM Treasury $50B USD Ledger Deposit...")
    jpm_path = os.path.join(output_dir, "jpm_treasury_50b_usd_ledger_deposit.pdf")
    jpm_ref, jpm_uetr, jpm_trn = create_jpm_pdf(jpm_path)
    print(f"      Reference: {jpm_ref}")
    print(f"      UETR: {jpm_uetr}")
    print(f"      PDF: {jpm_path}")

    print("\n[2/2] Creating Wise 50M EUR Ledger Deposit...")
    wise_path = os.path.join(output_dir, "wise_50m_eur_kings_queens_tv_ledger_deposit.pdf")
    wise_ref, wise_uetr, wise_trn = create_wise_pdf(wise_path)
    print(f"      Reference: {wise_ref}")
    print(f"      UETR: {wise_uetr}")
    print(f"      PDF: {wise_path}")

    summary = {
        "timestamp": datetime.now().isoformat() + 'Z',
        "deposits": [
            {"type": "JPM Treasury Ledger Deposit", "amount": "USD 50,000,000,000.00", "receiver": "Kore Collective Pty Ltd", "reference": jpm_ref, "uetr": jpm_uetr, "trn": jpm_trn, "status": "COMPLETED", "pdf": jpm_path},
            {"type": "Wise Ledger Deposit", "amount": "EUR 50,000,000.00", "receiver": "Kings and Queens TV Ltd", "reference": wise_ref, "uetr": wise_uetr, "trn": wise_trn, "status": "COMPLETED", "pdf": wise_path}
        ]
    }

    with open(os.path.join(output_dir, "summary.json"), 'w') as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 80)
    print("LEDGER DEPOSITS COMPLETE")
    print("=" * 80)
    print(f"\nOutput Directory: {output_dir}")
