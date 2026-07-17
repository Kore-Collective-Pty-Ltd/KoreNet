"""
KoreNet v7.7.7 — All-Banks Finality Certificate Pack Generator
KoreNation Bible branding (Navy #003366 / Gold #d69e2e / Sovereign #553c9a)
Produces one ZIP per bank + one master ZIP containing all bank ZIPs.
Banks covered: ABSA, FNB, Capitec, Nedbank, Standard Bank, Investec,
               Bidvest, African Bank, Ithala, Stanbic Uganda, Bank of Uganda,
               CBNA/Citibank, Centenary, Groth, Leprus, Elaine Pappas
"""
import os, sys, hashlib, uuid, zipfile
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.graphics.shapes import Drawing, Circle, String

sys.path.insert(0, os.path.dirname(__file__))
from _generate_absa_finality_certs import make_cert, TS, DATE_STR, TIME_STR
import _generate_absa_finality_certs as _eng

BASE    = r"C:\Code\KoreNetFinal\KoreNet"
OUT_DIR = os.path.join(BASE, "all_bank_finality_certs")
os.makedirs(OUT_DIR, exist_ok=True)

_eng.OUT_DIR = OUT_DIR  # redirect all cert output

# Reuse colour aliases
KN_NAVY     = colors.HexColor("#003366")
KN_GOLD     = colors.HexColor("#d69e2e")
KN_SOVEREIGN= colors.HexColor("#553c9a")
KN_BLUE     = colors.HexColor("#1a365d")
KN_GREEN    = colors.HexColor("#276749")
ABSA_RED    = colors.HexColor("#E31837")
CAPITEC_RED = colors.HexColor("#B5121B")
FNB_GREEN   = colors.HexColor("#006633")
NEDBANK_GRN = colors.HexColor("#007A4D")
STDBANK_BLU = colors.HexColor("#003E7E")
INVESTEC    = colors.HexColor("#2C5F8A")
CITI_BLUE   = colors.HexColor("#003B70")
STANBIC_BLU = colors.HexColor("#00529B")
BOU_GREEN   = colors.HexColor("#007A4D")

NOW = datetime.now(timezone.utc)

def uid(): return str(uuid.uuid4())
def kid(tag): return f"KORE-TXN-{NOW.strftime('%d%m%y')}-{tag}-{uuid.uuid4().hex[:8].upper()}"
def mid(tag): return f"PACS008-{NOW.strftime('%Y%m%d%H%M%S')}-{tag}-{uuid.uuid4().hex[:6].upper()}"

# ─────────────────────────────────────────────────────────────────────────────
# BANK DEFINITIONS — one entry per payment or instrument, keyed by bank_key
# ─────────────────────────────────────────────────────────────────────────────

BANKS = {

"ABSA": dict(
    name="ABSA Bank Limited", swift="ABSAZAJJXXX", accent=ABSA_RED,
    portal="https://absa.korenet.cloud  |  https://absa.bank.korenet.cloud",
    certs=[
        # (tag, amt_fmt, amt_words, value_date, rail, ben_name, ben_bank, ben_acc, samos_ref, extra)
        ("ABSA-001","ZAR 2,500,000.00","TWO MILLION FIVE HUNDRED THOUSAND RAND","29 Sep 2025","SARB SAMOS RTGS","Dr Li Strydom","ABSA 4116542552","ABSA 4116542552","SAMOS-20250929-STRYDOM-001","Comprehensive Release"),
        ("ABSA-007","ZAR 133,000,000.00","ONE HUNDRED AND THIRTY-THREE MILLION RAND","08 Sep 2025","SARB SAMOS RTGS","Marjorie Bingham Attorneys","ABSA N1 City Trust","ABSA N1 City Trust Account","SAMOS-20250908-MBA-133M-007","Primary 133M RTGS"),
        ("ABSA-011","ZAR 2,000,000,000.00","TWO BILLION RAND","01 Nov 2025","ABSA Internal Treasury","Hireonevet","ABSA Corporate Account","ABSA Corporate","ABSA-TREAS-20251101-HIREONEVET","Treasury 2B Transfer"),
        ("ABSA-020","ZAR 4,100,000,000.00","FOUR BILLION ONE HUNDRED MILLION RAND","13 Jan 2026","ABSA T+0 Engine","Jukruti Logistics","ABSA Corporate","ABSA Corporate Account","ABSA-T0-20260113-JUKRUTI-4B","4B+100M Settlement"),
        ("ABSA-021","ZAR 4,100,000,000.00","FOUR BILLION ONE HUNDRED MILLION RAND","16 Feb 2026","ABSA OmniFinal MX","Jungjuruti","ABSA Corporate","ABSA Corporate Account","ABSA-OMNI-20260216-JUNGJURUTI-4B","OmniFinal 4B MX"),
        ("ABSA-023","ZAR 4,000,000,000.00","FOUR BILLION RAND","15 Dec 2025","ABSA Internal Treasury","ADV RM Loader","ABSA Corporate","ABSA Corporate Account","ABSA-TREAS-20251215-LOADER-4B","4B Treasury Transfer"),
        ("ABSA-024","USD 50,000,000.00","FIFTY MILLION US DOLLARS","15 Jan 2026","ABSA USD / OmniFinal","Khadija Islam Perfume Trading LLC","Emirates Islamic Bank MEBLAEADXXX","AE100340003708501517102","ABSA-USD-20260115-KHADIJA-50M","USD OmniFinal 50M"),
        ("ABSA-I001","ZAR 30,000,000,000.00","THIRTY BILLION RAND","03 Dec 2025","Sovereign Custody","Kore Collective Pty Ltd","ABSA Sovereign Custody","ABSA Perpetual Vault","INST-ABSA-PERP-001","Sovereign Perpetual Vault Cert | ISIN: ISIN-ABSA-PERP-001"),
        ("ABSA-I004","EUR 350,000,000,000.00","THREE HUNDRED AND FIFTY BILLION EURO","01 Feb 2026","ABSA International Treasury","Kore Collective Pty Ltd","ABSA International","ABSA EUR NCD Account","INST-ABSA-NCD350B-004","350B EUR NCD | ISIN: ISIN-ABSA-NCD350B-004"),
        ("ABSA-I011","EUR 350,000,000,000.00","THREE HUNDRED AND FIFTY BILLION EURO","15 Mar 2026","ABSA International","Kore Collective Pty Ltd","ABSA International","ABSA 350B NCD Account","INST-ABSA-350BEUR-011","Comprehensive 350B EUR NCD | ISIN: ISIN-ABSA-350BEUR-011"),
        ("ABSA-I012","EUR 26,000,000,000.00","TWENTY-SIX BILLION EURO","18 Mar 2026","ABSA Uganda / KoreNet","Kore Collective Pty Ltd","ABSA Uganda ABSAUGKA","ABSA Uganda EUR NCD","INST-ABSA-UG26B-012","ABSA Uganda NCD 26B | ISIN: ISIN-ABSA-UG26B-012"),
    ],
    sender_bank="ABSA Bank Limited / KoreNet Sovereign Treasury",
    sender_swift="ABSAZAJJXXX",
    sender_acc="ABSA Treasury 4110296083 | ZAR/USD",
),

"CAPITEC": dict(
    name="Capitec Bank", swift="CABLZAJJ", accent=CAPITEC_RED,
    portal="https://capitec.korenet.cloud",
    certs=[
        ("CAP-001","ZAR 500,000,000.00","FIVE HUNDRED MILLION RAND","10 Jun 2026","Capitec RTGS / FNB EFT","Kore Collective Pty Ltd","Capitec Bank","1053597150","CAP-RTGS-20260610-001","Capitec Treasury Settlement"),
        ("CAP-002","ZAR 100,000,000.00","ONE HUNDRED MILLION RAND","10 Jun 2026","Capitec Business Direct","Kore Collective Business","Capitec Business","1051983370","CAP-BUS-20260610-002","Capitec Business Settlement"),
        ("CAP-003","ZAR 250,000,000.00","TWO HUNDRED AND FIFTY MILLION RAND","10 Jun 2026","Capitec Sovereign Perpetual","Kore Collective Pty Ltd","Capitec Sovereign Vault","CAPITEC-SOVEREIGN-PERPETUAL-20251203","CAP-SOV-20260610-003","Sovereign Perpetual Vault — Active | Multi-sig: General Benjii + BW Maiden"),
    ],
    sender_bank="KoreNet Sovereign Treasury",
    sender_swift="FIRNZAJJ",
    sender_acc="FNB Sovereign Vault ZAR / Capitec Treasury",
),

"FNB": dict(
    name="First National Bank (FNB)", swift="FIRNZAJJ", accent=FNB_GREEN,
    portal="https://fnb.korenet.cloud",
    certs=[
        ("FNB-001","ZAR 2,500,000.00","TWO MILLION FIVE HUNDRED THOUSAND RAND","29 Sep 2025","FNB EFT / SAMOS RTGS","Dr Li Strydom","ABSA 4116542552","ABSA 4116542552","FNB-SAMOS-20250929-STRYDOM","Comprehensive Release — FNB Origin"),
        ("FNB-002","ZAR 133,000,000.00","ONE HUNDRED AND THIRTY-THREE MILLION RAND","08 Sep 2025","FNB Sovereign SAMOS RTGS","Marjorie Bingham Attorneys","ABSA N1 City Trust","ABSA N1 City Trust Account","FNB-SAMOS-20250908-MBA-133M","133M Settlement via FNB Sovereign Vault"),
        ("FNB-003","ZAR 30,000,000.00","THIRTY MILLION RAND","05 Sep 2025","FNB Trust Rail","Marjorie Bingham Attorneys","ABSA N1 City Trust","ABSA N1 City Trust Account","FNB-TRUST-20250905-MBA-30M","Trust Payment via FNB Trust Account"),
        ("FNB-VAULT-001","ZAR 20,000,000,000.00","TWENTY BILLION RAND","03 Dec 2025","FNB Sovereign Custody","Kore Collective Pty Ltd","FNB Sovereign Vault","FNB-ZAR-VAULT-TREASURY-627921","INST-FNB-TREAS-VAULT","FNB Sovereign Treasury Vault | 4one7 Movement sole mandate: BW Maiden"),
        ("FNB-VAULT-002","ZAR 5,000,000,000.00","FIVE BILLION RAND","03 Dec 2025","FNB Personal Sovereign","Bryan Wayne Maiden","FNB Personal Sovereign Vault","FNB-ZAR-VAULT-BW-MAIDEN-631431","INST-FNB-PERSONAL-VAULT","FNB Personal Sovereign Vault — BW Maiden sole mandate"),
    ],
    sender_bank="First National Bank (FNB)",
    sender_swift="FIRNZAJJ",
    sender_acc="FNB Sovereign Vault ZAR | Acc: 62792142095 / 63115477241",
),

"NEDBANK": dict(
    name="Nedbank Limited", swift="NEDSZAJJ", accent=NEDBANK_GRN,
    portal="https://nedbank.korenet.cloud",
    certs=[
        ("NED-001","ZAR 10,000,000,000.00","TEN BILLION RAND","03 Dec 2025","Nedbank Sovereign Custody","Kore Collective Pty Ltd","Nedbank Sovereign Vault","NEDBANK-SOVEREIGN-PERPETUAL-20251203","INST-NED-SOV-VAULT","Nedbank Sovereign Perpetual Vault | Multi-sig: General Benjii + BW Maiden"),
        ("NED-002","ZAR 500,000,000.00","FIVE HUNDRED MILLION RAND","10 Jun 2026","Nedbank RTGS","Kore Collective Pty Ltd","Nedbank","19870727451","NED-RTGS-20260610-001","Nedbank Treasury Settlement"),
        ("NED-003","ZAR 100,000,000.00","ONE HUNDRED MILLION RAND","10 Jun 2026","Nedbank EFT","Nelmaimela Holdings","Nedbank","19870838294","NED-EFT-20260610-NELM","Nelmaimela Holdings Settlement"),
    ],
    sender_bank="Nedbank Limited",
    sender_swift="NEDSZAJJ",
    sender_acc="Nedbank Sovereign Treasury | Acc: 19870727451",
),

"STANDARD_BANK": dict(
    name="Standard Bank of South Africa", swift="SBZAZAJJ", accent=STDBANK_BLU,
    portal="https://standardbank.korenet.cloud",
    certs=[
        ("STD-001","ZAR 15,000,000,000.00","FIFTEEN BILLION RAND","03 Dec 2025","Standard Bank Sovereign Custody","Kore Collective Pty Ltd","Standard Bank Sovereign Vault","STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203","INST-STD-SOV-VAULT","Standard Bank Sovereign Perpetual Vault | Multi-sig: General Benjii + BW Maiden"),
        ("STD-002","ZAR 500,000,000.00","FIVE HUNDRED MILLION RAND","10 Jun 2026","Standard Bank RTGS","Kore Collective Pty Ltd","Standard Bank","05100727463","STD-RTGS-20260610-001","Standard Bank Treasury Settlement"),
        ("STD-003","ZAR 200,000,000.00","TWO HUNDRED MILLION RAND","10 Jun 2026","StdBank Commercial Treasury","Kore Collective Commercial","Standard Bank Commercial","000405161","STD-COMM-20260610-001","Commercial Treasury Settlement"),
        ("STD-004","ZAR 150,000,000.00","ONE HUNDRED AND FIFTY MILLION RAND","10 Jun 2026","StdBank-ABSA Corridor Re-execution","Dr Li Strydom","ABSA 4116542552","ABSA 4116542552","STD-CORR-20260220-STRYDOM","Non-FNB Re-execution via Standard Bank Corridor"),
    ],
    sender_bank="Standard Bank of South Africa",
    sender_swift="SBZAZAJJ",
    sender_acc="Standard Bank Sovereign Treasury | Acc: 05100727463",
),

"INVESTEC": dict(
    name="Investec Bank Limited", swift="IVESZAJJXXX", accent=INVESTEC,
    portal="https://investec.korenet.cloud",
    certs=[
        ("INV-001","ZAR 20,000,000,000.00","TWENTY BILLION RAND","03 Dec 2025","Investec Sovereign Custody","Kore Collective Pty Ltd","Investec Sovereign Vault","INVESTEC-SOVEREIGN-PERPETUAL-20251203","INST-INV-SOV-VAULT","Investec Sovereign Perpetual Vault | Multi-sig: General Benjii + BW Maiden"),
        ("INV-002","ZAR 20,000,000,000.00","TWENTY BILLION RAND","03 Dec 2025","Investec Nostro Custody","Kore Collective / Marjorie Bingham","Investec Nostro Vault","INVESTEC-NOSTRO-MARJORIE-20B","INST-INV-NOSTRO-20B","Investec Nostro Treasury Vault — Marjorie Bingham Trust linked"),
        ("INV-003","ZAR 500,000,000.00","FIVE HUNDRED MILLION RAND","10 Jun 2026","Investec Private Banking","Kore Collective Pty Ltd","Investec","5801050762490662","INV-PB-20260610-001","Investec Private Banking Settlement"),
    ],
    sender_bank="Investec Bank Limited",
    sender_swift="IVESZAJJXXX",
    sender_acc="Investec Private Banking | Acc: 5801050762490662",
),

"STANBIC_UGANDA": dict(
    name="Stanbic Bank Uganda Limited", swift="SBICUGKX", accent=STANBIC_BLU,
    portal="https://stanbic-uganda.korenet.cloud  |  https://stanbic-bank.korenet.cloud",
    certs=[
        ("STANBIC-UG-001","USD 1,000,000,000.00","ONE BILLION US DOLLARS","03 Dec 2025","Stanbic Uganda Reserve Vault Custody","Real Sunnex Limited / Kore Collective","Stanbic Uganda Reserve Vault","Stanbic Uganda Reserve — 9030018774606","INST-STANBIC-UG-RESERVE-1B","Reserve Vault 1B USD | 3-sig: General Benjii + BW Maiden + Treasury Auth"),
        ("STANBIC-UG-002","USD 5,000,000,000.00","FIVE BILLION US DOLLARS","03 Dec 2025","Stanbic Uganda Callable Inst. Vault","Kore Collective Pty Ltd","Stanbic Uganda Callable Vault","Stanbic Uganda Callable Institutional","INST-STANBIC-UG-CALLABLE-5B","Callable Institutional Vault 5B USD | Multi-sig 3"),
        ("STANBIC-UG-003","USD 10,000,000,000.00","TEN BILLION US DOLLARS","03 Dec 2025","Stanbic Uganda Infinity Vault","Kore Collective Pty Ltd","Stanbic Uganda Infinity Vault","Stanbic Uganda Infinity — Kampala","INST-STANBIC-UG-INFINITY-10B","Infinity Vault 10B USD | Intermediary: Citibank NY CITIUS33XXX"),
        ("STANBIC-UG-004","USD 500,000.00","FIVE HUNDRED THOUSAND US DOLLARS","10 Jun 2026","SWIFT SBICUGKX / Citibank NY","Uganda Dev Fund","Stanbic Uganda","9030018774606","STANBIC-UG-20260610-DEVFUND","Uganda Development Fund Payment"),
    ],
    sender_bank="Stanbic Bank Uganda Limited (SBICUGKX)",
    sender_swift="SBICUGKX",
    sender_acc="Real Sunnex Limited Account 9030018774606 | Intermediary: CITIUS33XXX",
),

"BANK_OF_UGANDA": dict(
    name="Bank of Uganda (Central Bank)", swift="BOUGUGKX", accent=BOU_GREEN,
    portal="https://bank-of-uganda.korenet.cloud",
    certs=[
        ("BOU-001","USD 1,000,000,000.00","ONE BILLION US DOLLARS","10 Jun 2026","SWIFT BOUGUGKX / Sovereign RTGS","Republic of Uganda — Ministry of Finance","Bank of Uganda Central Settlement","BOU Central Account — Kampala","BOU-SOV-20260610-001","Sovereign Treasury Settlement — Republic of Uganda"),
        ("BOU-002","USD 500,000,000.00","FIVE HUNDRED MILLION US DOLLARS","10 Jun 2026","Bank of Uganda RTGS","Centenary Bank Limited","Bank of Uganda / Centenary","BOU Correspondent — CENBUGKA","BOU-CENT-20260610-002","Centenary Bank Uganda Corridor Settlement | BOU Intermediary"),
        ("BOU-003","USD 100,000,000.00","ONE HUNDRED MILLION US DOLLARS","10 Jun 2026","BOU Sovereign Infrastructure Fund","Uganda Infrastructure Development Fund","Bank of Uganda","BOU Infrastructure Account — Kampala","BOU-INFRA-20260610-003","Infrastructure Development Fund | KoreNet BOU Rail"),
        ("BOU-INST-001","USD 5,000,000,000.00","FIVE BILLION US DOLLARS","10 Jun 2026","BOU Sovereign Custody / KoreNet","Bank of Uganda / Republic of Uganda","Bank of Uganda Sovereign Vault","BOU-SOVEREIGN-VAULT-KAMPALA","INST-BOU-SOV-VAULT","Bank of Uganda Sovereign Vault Certificate | Central Bank Grade | KoreNet Rails Active"),
    ],
    sender_bank="Bank of Uganda (Central Bank) | KoreNet Sovereign Stack",
    sender_swift="BOUGUGKX",
    sender_acc="KoreNet Uganda Treasury | BOU Correspondent Account",
),

"CITIBANK": dict(
    name="Citibank N.A.", swift="CITIUS33XXX", accent=KN_NAVY,
    portal="https://citibank.korenet.cloud",
    certs=[
        ("CITI-CBNA-001","USD 2,700,000.00","TWO MILLION SEVEN HUNDRED THOUSAND US DOLLARS","10 Jun 2026","SWIFT FEDWIRE OmniFinal-MX","CBNA Correspondent","Citibank N.A.","Citibank NY CITIUS33XXX","SWIFT-FEDWIRE-20260610-CBNA-2.7M","CBNA Correspondent Settlement"),
        ("CITI-EPAPPAS-250M","USD 250,000,000.00","TWO HUNDRED AND FIFTY MILLION US DOLLARS","31 May 2026","SWIFT FEDWIRE / Citibank Direct OmniFinal-MX","Elaine Pappas","Citibank N.A.","Citibank Acct 6877035346","SWIFT-FEDWIRE-20260531-EPAPPAS-250M","Elaine Pappas 250M | Op: e231728d-7d80-465e-8b54-0669fc796763"),
        ("CITI-EPAPPAS-1B","USD 1,000,000,000.00","ONE BILLION US DOLLARS","26 May 2026","SWIFT FEDWIRE GFO-36 OmniFinal-MX","Elaine Pappas","Citibank N.A.","Citibank Acct 6877035346","SWIFT-FEDWIRE-20260526-EPAPPAS-1B-GFO36","Elaine Pappas 1B | GFO-36 Full Protocol"),
    ],
    sender_bank="KoreNet Sovereign Treasury",
    sender_swift="FIRNZAJJ",
    sender_acc="KoreNet USD Sovereign Vault",
),

"OTHER_INTERNATIONAL": dict(
    name="International Settlements", swift="VARIOUS", accent=KN_SOVEREIGN,
    portal="https://tenant.korenet.cloud",
    certs=[
        ("CENT-100M","USD 100,000,000.00","ONE HUNDRED MILLION US DOLLARS","10 Jun 2026","SWIFT OmniFinal-MX T+0","Centenary Bank Limited","Centenary Bank Uganda CENBUGKA","Centenary USD Correspondent","SWIFT-OMNI-20260610-CENTENARY-100M","Centenary Bank Uganda — KoreNet T+0"),
        ("GROTH-600M","USD 600,000,000.00","SIX HUNDRED MILLION US DOLLARS","10 Jun 2026","SWIFT OmniFinal-MX / FEDWIRE T+0","Groth","Groth Correspondent Bank","Groth USD Settlement Account","SWIFT-FEDWIRE-20260610-GROTH-600M","Groth International Settlement"),
        ("LEPRUS-600K","ZAR 600,000.00","SIX HUNDRED THOUSAND RAND","10 Jun 2026","FNB EFT / SARB SAMOS RTGS","Leprus Minerals (Pty) Ltd","FNB FIRNZAJJ","Leprus Minerals FNB Account","FNB-EFT-20260610-LEPRUS-600K","Leprus Minerals FNB Settlement"),
        ("PDP-JV-987M","EUR 987,000,000.00","NINE HUNDRED AND EIGHTY-SEVEN MILLION EURO","30 Apr 2026","SWIFT MX pacs.008 R&E OmniFinal","Gertruida Maria Engelbrecht / PDP Group SA","Yapeal AG YAPECHZ2","CH2483019287143614546","PACS008-20260430-PDP-KORE-987M","JV Agreement PDP/KORE/30042026 — First Tranche | UETR: 3f8a2c1d-7b4e-4f9d-a8c2-1e6b3d5f9a0c"),
    ],
    sender_bank="Barclays Bank PLC (BUKBGB22) / KoreNet Sovereign Treasury",
    sender_swift="BUKBGB22",
    sender_acc="Barclays ESC-BARC-001-20260418 / FNB Sovereign Vault",
),

}

# ─────────────────────────────────────────────────────────────────────────────
def make_bank_certs(bank_key: str, bank: dict) -> list:
    """Generate all certs for one bank, return list of (filepath, tag)."""
    results = []
    sender_bank  = bank["sender_bank"]
    sender_swift = bank["sender_swift"]
    sender_acc   = bank["sender_acc"]
    accent       = bank["accent"]
    bank_name    = bank["name"]
    portal_url   = bank.get("portal","https://tenant.korenet.cloud")

    for cert in bank["certs"]:
        tag, amt_fmt, amt_words, value_date, rail, ben_name, ben_bank, ben_acc, samos_ref, extra = cert
        cfg = dict(
            tag=f"{bank_key}_{tag}",
            accent=accent,
            amt_fmt=amt_fmt,
            amt_words=amt_words,
            value_date=value_date,
            rail=rail,
            sender_name="Kore Collective Pty Ltd",
            sender_addr=f"70 Kruger St, Midrand, Gauteng, South Africa | Reg: 2020/118214/07 | Portal: {portal_url}",
            sender_bank=sender_bank,
            sender_bank_addr=f"{bank_name} | SWIFT: {sender_swift}",
            sender_acc=sender_acc,
            sender_swift=sender_swift,
            ben_name=ben_name,
            ben_addr="",
            ben_bank=ben_bank,
            ben_bank_addr=f"SWIFT/BIC: {sender_swift if 'ABSA' not in ben_bank else 'ABSAZAJJXXX'}",
            ben_acc=ben_acc,
            uetr=uid(),
            kore_id=kid(tag),
            msg_id=mid(tag),
            instr_id=f"INSTR-{bank_key}-{tag}-{NOW.strftime('%Y%m%d')}",
            samos_ref=samos_ref,
            remittance=f"SETTLEMENT — {ben_name} — {amt_fmt} — KORENET SOVEREIGN STACK v7.7.7",
            extra_ref=f"{bank_name} | KoreNet Rails | {portal_url}",
            extra=extra + f" | Rail activation: {portal_url}",
        )
        fn = make_cert(cfg)
        results.append((fn, tag))
    return results


if __name__ == "__main__":
    all_zips = []
    grand_total = 0

    for bank_key, bank in BANKS.items():
        print(f"\n[{bank_key}] Generating {len(bank['certs'])} certs for {bank['name']}...")
        cert_files = make_bank_certs(bank_key, bank)
        grand_total += len(cert_files)

        # One ZIP per bank
        bank_zip = os.path.join(OUT_DIR, f"{bank_key}_FI_Certs_KoreNation_v7.7.7_{TS}.zip")
        with zipfile.ZipFile(bank_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for fn, tag in cert_files:
                zf.write(fn, os.path.basename(fn))
                print(f"  [{tag}] -> {os.path.basename(fn)}")
        all_zips.append(bank_zip)
        size_kb = os.path.getsize(bank_zip) / 1024
        print(f"  ZIP: {os.path.basename(bank_zip)} ({size_kb:.0f} KB)")

    # Master ZIP of all bank ZIPs
    master_zip = os.path.join(OUT_DIR, f"ALL_BANKS_FI_Certs_KoreNation_v7.7.7_{TS}.zip")
    with zipfile.ZipFile(master_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for bz in all_zips:
            zf.write(bz, os.path.basename(bz))

    master_mb = os.path.getsize(master_zip) / (1024*1024)
    print(f"\n{'='*65}")
    print(f"MASTER ZIP:   {os.path.basename(master_zip)}")
    print(f"Bank ZIPs:    {len(all_zips)}")
    print(f"Total certs:  {grand_total}")
    print(f"Master size:  {master_mb:.2f} MB")
    print(f"Output dir:   {OUT_DIR}")
    print(f"{'='*65}")
    print("DONE")
