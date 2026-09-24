"""
KoreNet v7.7.7 — Batch Finality Certs: CBNA, Centenary, Groth, Leprus, E.Pappas
All cells use Paragraph() — zero overflow. KoreNation branding.
"""
import os, sys
# Reuse the cert engine from the ABSA generator
sys.path.insert(0, os.path.dirname(__file__))
from _generate_absa_finality_certs import make_cert, OUT_DIR as ABSA_OUT, TS, DATE_STR, TIME_STR
import hashlib, uuid, zipfile
from reportlab.lib import colors

BASE    = r"C:\Code\KoreNetFinal\KoreNet"
OUT_DIR = os.path.join(BASE, "payment_certificates")
os.makedirs(OUT_DIR, exist_ok=True)

CITI_BLUE  = colors.HexColor("#003B70")
CENT_BLUE  = colors.HexColor("#005B99")
FNB_GREEN  = colors.HexColor("#006633")

# KoreNation Bible exact palette
KN_NAVY     = colors.HexColor("#003366")   # KORE_NAVY
KN_GOLD     = colors.HexColor("#d69e2e")   # KORE_GOLD
KN_SOVEREIGN= colors.HexColor("#553c9a")   # KORE_SOVEREIGN
KN_BLUE     = colors.HexColor("#1a365d")   # KORE_BLUE
KN_PURPLE   = colors.HexColor("#4A0E8F")
ABSA_RED    = colors.HexColor("#E31837")

CERTS = [
    dict(
        tag="CBNA_2_7M_USD",
        accent=KN_NAVY,
        amt_fmt="USD 2,700,000.00",
        amt_words="TWO MILLION SEVEN HUNDRED THOUSAND UNITED STATES DOLLARS ONLY",
        value_date="10 June 2026",
        rail="SWIFT FEDWIRE / OmniFinal-MX T+0",
        sender_name="Kore Collective Pty Ltd",
        sender_addr="70 Kruger St, Midrand, Gauteng, South Africa | Reg: 2020/118214/07",
        sender_bank="FNB / KoreNet Sovereign Vault",
        sender_bank_addr="First National Bank, Randburg, JHB | SWIFT: FIRNZAJJ",
        sender_acc="FNB Sovereign Vault — KC USD | Currency: USD",
        sender_swift="FIRNZAJJ",
        ben_name="CBNA — Citibank N.A.",
        ben_addr="New York, United States of America",
        ben_bank="Citibank N.A.",
        ben_bank_addr="388 Greenwich Street, New York, NY 10013, USA | SWIFT: CITIUS33XXX",
        ben_acc="Citibank N.A. Correspondent Account | SWIFT: CITIUS33XXX | Currency: USD",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-100626-CBNA-2.7M-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-20260610-CBNA-{uuid.uuid4().hex[:6].upper()}",
        instr_id=f"INSTR-FNB-CBNA-2.7M-20260610",
        samos_ref=f"SWIFT-FEDWIRE-20260610-CBNA-2.7M",
        remittance="TRADE SETTLEMENT — CBNA — USD 2,700,000 — KORENET SOVEREIGN STACK v7.7.7",
        extra_ref="CBNA Correspondent Banking Settlement",
        extra="Settlement via SWIFT FEDWIRE OmniFinal-MX T+0 | Compliance: AML CLEARED | OFAC CLEARED",
    ),
    dict(
        tag="CENTENARY_100M_USD",
        accent=KN_SOVEREIGN,
        amt_fmt="USD 100,000,000.00",
        amt_words="ONE HUNDRED MILLION UNITED STATES DOLLARS ONLY",
        value_date="10 June 2026",
        rail="SWIFT OmniFinal-MX T+0",
        sender_name="Kore Collective Pty Ltd",
        sender_addr="70 Kruger St, Midrand, Gauteng, South Africa | Reg: 2020/118214/07",
        sender_bank="ABSA Bank Ltd — USD Treasury",
        sender_bank_addr="ABSA Towers West, 15 Troye St, Johannesburg | SWIFT: ABSAZAJJXXX",
        sender_acc="ABSA Treasury — KC USD Nostro | Acc: ABSA-TREASURY-KC-USD-001 | Currency: USD",
        sender_swift="ABSAZAJJXXX",
        ben_name="Centenary Bank Limited",
        ben_addr="Plot 7-9 Entebbe Road, Kampala, Uganda | East Africa",
        ben_bank="Centenary Bank Limited",
        ben_bank_addr="Kampala, Uganda | SWIFT: CENBUGKA",
        ben_acc="Centenary Bank USD Correspondent Account | SWIFT: CENBUGKA | Currency: USD",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-100626-CENT-100M-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-20260610-CENT-100M-{uuid.uuid4().hex[:6].upper()}",
        instr_id=f"INSTR-ABSA-CENT-100M-20260610",
        samos_ref=f"SWIFT-OMNI-20260610-CENTENARY-100M",
        remittance="SETTLEMENT — CENTENARY BANK UGANDA — USD 100,000,000 — KORENET T+0 OmniFinal-MX",
        extra_ref="Centenary Bank Uganda Sovereign Settlement",
        extra="T+0 OmniFinal-MX | AML CLEARED | KYC VERIFIED | FATF CLEARED | 16-Op GFO",
    ),
    dict(
        tag="GROTH_600M_USD",
        accent=KN_BLUE,
        amt_fmt="USD 600,000,000.00",
        amt_words="SIX HUNDRED MILLION UNITED STATES DOLLARS ONLY",
        value_date="10 June 2026",
        rail="SWIFT OmniFinal-MX / FEDWIRE T+0",
        sender_name="Kore Collective Pty Ltd",
        sender_addr="70 Kruger St, Midrand, Gauteng, South Africa | Reg: 2020/118214/07",
        sender_bank="KoreNet Sovereign Treasury",
        sender_bank_addr="KoreNet Sovereign Settlement Stack | SWIFT: FIRNZAJJ",
        sender_acc="KoreNet USD Sovereign Vault | Type: Sovereign Treasury | Currency: USD",
        sender_swift="FIRNZAJJ",
        ben_name="Groth",
        ben_addr="International Settlement Beneficiary",
        ben_bank="Groth — Correspondent Bank (TBC)",
        ben_bank_addr="International Settlement | SWIFT: TBC",
        ben_acc="Groth USD Settlement Account | T+0 OmniFinal-MX | Currency: USD",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-100626-GROTH-600M-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-20260610-GROTH-600M-{uuid.uuid4().hex[:6].upper()}",
        instr_id=f"INSTR-KORE-GROTH-600M-20260610",
        samos_ref=f"SWIFT-FEDWIRE-20260610-GROTH-600M",
        remittance="SETTLEMENT — GROTH — USD 600,000,000 — KORENET SOVEREIGN STACK OmniFinal-MX",
        extra_ref="Groth Sovereign Settlement — USD 600M",
        extra="T+0 FEDWIRE OmniFinal-MX | AML CLEARED | OFAC CLEARED | 16-Op GFO PROTOCOL",
    ),
    dict(
        tag="LEPRUS_MINERALS_600K_ZAR",
        accent=FNB_GREEN,
        amt_fmt="ZAR 600,000.00",
        amt_words="SIX HUNDRED THOUSAND SOUTH AFRICAN RAND ONLY",
        value_date="10 June 2026",
        rail="FNB EFT / SARB SAMOS RTGS",
        sender_name="Kore Collective Pty Ltd",
        sender_addr="70 Kruger St, Midrand, Gauteng, South Africa | Reg: 2020/118214/07",
        sender_bank="First National Bank (FNB)",
        sender_bank_addr="Randburg, Johannesburg, South Africa | SWIFT: FIRNZAJJ",
        sender_acc="FNB Kore Collective ZAR | Acc: 62792142095 / 63115477241 | Currency: ZAR",
        sender_swift="FIRNZAJJ",
        ben_name="Leprus Minerals (Pty) Ltd",
        ben_addr="South Africa",
        ben_bank="First National Bank (FNB)",
        ben_bank_addr="South Africa | SWIFT: FIRNZAJJ",
        ben_acc="Leprus Minerals — FNB Business Current Account | Currency: ZAR",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-100626-LEPRUS-600K-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"FNB-EFT-20260610-LEPRUS-{uuid.uuid4().hex[:6].upper()}",
        instr_id=f"INSTR-FNB-LEPRUS-600K-20260610",
        samos_ref=f"FNB-EFT-20260610-LEPRUS-MINERALS-600K",
        remittance="TRADE SETTLEMENT — LEPRUS MINERALS PTY LTD — ZAR 600,000 — FNB EFT KORENET",
        extra_ref="Leprus Minerals FNB ZAR Settlement",
        extra="FNB EFT Rail | SARB FIC Cleared | AML Cleared | Same-Day Settlement",
    ),
    dict(
        tag="E_PAPPAS_250M_USD",
        accent=KN_NAVY,
        amt_fmt="USD 250,000,000.00",
        amt_words="TWO HUNDRED AND FIFTY MILLION UNITED STATES DOLLARS ONLY",
        value_date="31 May 2026",
        rail="SWIFT FEDWIRE / Citibank Direct / OmniFinal-MX T+0",
        sender_name="Kore Collective Pty Ltd",
        sender_addr="70 Kruger St, Midrand, Gauteng, South Africa | Reg: 2020/118214/07",
        sender_bank="KoreNet Sovereign Treasury",
        sender_bank_addr="KoreNet Sovereign Settlement Stack | SWIFT: FIRNZAJJ",
        sender_acc="KoreNet USD Sovereign Vault | Type: Sovereign Treasury | Currency: USD",
        sender_swift="FIRNZAJJ",
        ben_name="Elaine Pappas",
        ben_addr="Citibank N.A. Account Holder",
        ben_bank="Citibank N.A.",
        ben_bank_addr="388 Greenwich Street, New York, NY 10013, USA | SWIFT: CITIUS33XXX",
        ben_acc="Elaine Pappas — Citibank N.A. Account 6877035346 | Currency: USD",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-310526-EPAPPAS-250M-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-20260531-EPAPPAS-250M-{uuid.uuid4().hex[:6].upper()}",
        instr_id=f"INSTR-KORE-EPAPPAS-250M-20260531",
        samos_ref=f"SWIFT-FEDWIRE-20260531-EPAPPAS-250M",
        remittance="SETTLEMENT — ELAINE PAPPAS — CITIBANK N.A. ACCT 6877035346 — USD 250,000,000 — KORENET v7.7.7",
        extra_ref="Elaine Pappas Citibank 250M Settlement | Op ID: e231728d-7d80-465e-8b54-0669fc796763",
        extra="SWIFT FEDWIRE OmniFinal-MX | AML CLEARED | OFAC CLEARED | T+0 | GFO-36 Protocol",
    ),
    dict(
        tag="E_PAPPAS_1B_USD",
        accent=KN_SOVEREIGN,
        amt_fmt="USD 1,000,000,000.00",
        amt_words="ONE BILLION UNITED STATES DOLLARS ONLY",
        value_date="26 May 2026",
        rail="SWIFT FEDWIRE / Citibank Direct / OmniFinal-MX T+0 / GFO-36",
        sender_name="Kore Collective Pty Ltd",
        sender_addr="70 Kruger St, Midrand, Gauteng, South Africa | Reg: 2020/118214/07",
        sender_bank="KoreNet Sovereign Treasury",
        sender_bank_addr="KoreNet Sovereign Settlement Stack | SWIFT: FIRNZAJJ",
        sender_acc="KoreNet USD Sovereign Vault | Type: Sovereign Treasury | Currency: USD",
        sender_swift="FIRNZAJJ",
        ben_name="Elaine Pappas",
        ben_addr="Citibank N.A. Account Holder",
        ben_bank="Citibank N.A.",
        ben_bank_addr="388 Greenwich Street, New York, NY 10013, USA | SWIFT: CITIUS33XXX",
        ben_acc="Elaine Pappas — Citibank N.A. Account 6877035346 | Currency: USD",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-260526-EPAPPAS-1B-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-20260526-EPAPPAS-1B-{uuid.uuid4().hex[:6].upper()}",
        instr_id=f"INSTR-KORE-EPAPPAS-1B-GFO36-20260526",
        samos_ref=f"SWIFT-FEDWIRE-20260526-EPAPPAS-1B-GFO36",
        remittance="SETTLEMENT — ELAINE PAPPAS — CITIBANK N.A. ACCT 6877035346 — USD 1,000,000,000 — GFO-36 KORENET v7.7.7",
        extra_ref="Elaine Pappas Citibank 1B GFO-36 Settlement | Probe Job: pappas-gfo36",
        extra="SWIFT FEDWIRE OmniFinal-MX GFO-36 | AML CLEARED | OFAC CLEARED | T+0 | Full GFO 36-Operation Protocol",
    ),
]

# Override OUT_DIR so certs land in payment_certificates/
import _generate_absa_finality_certs as _eng
_eng_orig_out = _eng.OUT_DIR

if __name__ == "__main__":
    _eng.OUT_DIR = OUT_DIR  # redirect output folder
    generated = []
    print(f"Generating {len(CERTS)} batch payment certificates (KoreNation)...")
    for cfg in CERTS:
        fn = make_cert(cfg)
        generated.append(fn)
        print(f"  [{cfg['tag']}] -> {os.path.basename(fn)}")

    zip_fn = os.path.join(OUT_DIR, f"Batch_FI_Certs_KoreNation_v7.7.7_{TS}.zip")
    with zipfile.ZipFile(zip_fn, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in generated:
            zf.write(f, os.path.basename(f))

    total_kb = sum(os.path.getsize(f) for f in generated) / 1024
    print(f"\n{'='*55}")
    print(f"ZIP:    {os.path.basename(zip_fn)}")
    print(f"Certs:  {len(generated)}")
    print(f"Size:   {total_kb:.0f} KB")
    print(f"{'='*55}\nDONE")
