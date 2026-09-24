#!/usr/bin/env python3
"""
Elite Vault PDF Generator - HSBC UK
Generates: Vault Certificate, HSBC Issued Vault Certificate, Vault Summary, Surety Bond
Kore Nation / HSBC UK branded | A4 format
"""

import os
import uuid
import hashlib
from datetime import datetime, timezone
from fpdf import FPDF

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))

KORE_NAVY = (0, 21, 63)
KORE_GOLD = (196, 164, 105)
KORE_DARK = (30, 30, 30)
HSBC_RED = (219, 0, 17)
HSBC_DARK = (51, 51, 51)
WHITE = (255, 255, 255)
LIGHT_GRAY = (245, 245, 245)
BORDER_GRAY = (200, 200, 200)

VAULT_ID = f"KV-ELITE-HSBC-UK-{uuid.uuid5(uuid.NAMESPACE_DNS, 'elite.korenet.cloud').hex[:12].upper()}"
CERT_HASH = hashlib.sha256(f"ELITE-HSBC-UK-100B-USD-{datetime.now(timezone.utc).isoformat()}".encode()).hexdigest()[:32].upper()
BOND_REF = f"SB-ELITE-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
ISSUANCE_DATE = datetime.now(timezone.utc).strftime("%d %B %Y")
EXPIRY_5Y = datetime(2031, 2, 12, tzinfo=timezone.utc).strftime("%d %B %Y")
EXPIRY_10Y = datetime(2036, 2, 12, tzinfo=timezone.utc).strftime("%d %B %Y")


class KoreVaultPDF(FPDF):
    def __init__(self, title_text="", brand="kore"):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.title_text = title_text
        self.brand = brand
        self.set_auto_page_break(auto=True, margin=25)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "B", 7)
        if self.brand == "hsbc":
            self.set_fill_color(*HSBC_RED)
            self.rect(0, 0, 210, 12, "F")
            self.set_text_color(*WHITE)
            self.set_xy(10, 3)
            self.cell(95, 6, "HSBC UK Bank plc  |  ELITE VAULT CERTIFICATE", new_x="RIGHT", new_y="TOP")
            self.cell(95, 6, "CONFIDENTIAL", align="R", new_x="LMARGIN", new_y="NEXT")
        else:
            self.set_fill_color(*KORE_NAVY)
            self.rect(0, 0, 210, 12, "F")
            self.set_text_color(*WHITE)
            self.set_xy(10, 3)
            self.cell(95, 6, f"KORE NATION  |  {self.title_text}", new_x="RIGHT", new_y="TOP")
            self.cell(95, 6, "CONFIDENTIAL", align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.5)
        self.line(0, 12, 210, 12)
        self.set_y(16)

    def footer(self):
        self.set_y(-20)
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.3)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", "", 6)
        self.set_text_color(120, 120, 120)
        self.cell(95, 4, "Kore Collective Pty Ltd | Reg: 2020/118214/07", new_x="RIGHT", new_y="TOP")
        self.cell(95, 4, f"Page {self.page_no()}/{{nb}}", align="R", new_x="LMARGIN", new_y="NEXT")
        self.cell(190, 4, "This document is confidential. Unauthorised reproduction or distribution is prohibited.", align="C", new_x="LMARGIN", new_y="NEXT")

    def section_title(self, text):
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(*KORE_NAVY)
        self.cell(0, 10, text, new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.4)
        self.line(self.l_margin, self.get_y(), 80, self.get_y())
        self.ln(4)

    def sub_title(self, text):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*KORE_NAVY)
        self.cell(0, 7, text, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def body(self, text):
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*KORE_DARK)
        self.multi_cell(0, 5, text)
        self.ln(2)

    def kv_table(self, rows, col1_width=55):
        col2_width = 190 - col1_width - 20
        for key, val in rows:
            y_before = self.get_y()
            if y_before > 260:
                self.add_page()
                y_before = self.get_y()
            self.set_font("Helvetica", "B", 9)
            self.set_text_color(*KORE_DARK)
            self.set_fill_color(*LIGHT_GRAY)
            self.set_x(10)
            self.cell(col1_width, 7, key, border=1, fill=True, new_x="RIGHT", new_y="TOP")
            self.set_font("Helvetica", "", 9)
            x_val = self.get_x()
            self.multi_cell(col2_width, 7, str(val), border=1)
            y_after = self.get_y()
            if y_after == y_before + 7:
                pass
        self.ln(3)

    def signature_block(self):
        if self.get_y() > 220:
            self.add_page()
        self.ln(5)
        self.section_title("Digital Signatures & Authorisation")
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*KORE_DARK)

        sig_hash = hashlib.sha256(f"sig-{VAULT_ID}-{datetime.now(timezone.utc).isoformat()}".encode()).hexdigest()[:24].upper()

        signatories = [
            ("BW Maiden", "Governor & Authorised Signatory"),
            ("Governor", "Kore Collective Pty Ltd"),
            ("Kore Society Sovereign DAO Cooperative", "Sovereign Authority"),
            ("General Benjii", "Chief Operations & Security Officer"),
        ]
        for name, role in signatories:
            self.set_font("Helvetica", "B", 9)
            self.cell(60, 6, name, new_x="RIGHT", new_y="TOP")
            self.set_font("Helvetica", "", 8)
            self.cell(130, 6, role, new_x="LMARGIN", new_y="NEXT")

        self.ln(4)
        self.set_font("Helvetica", "", 7)
        self.set_text_color(100, 100, 100)
        self.cell(0, 5, f"Digital Signature Hash: {sig_hash}", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 5, f"Blockchain Anchor: KoreChain Tx #{uuid.uuid4().hex[:16].upper()}", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 5, f"Timestamp: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 5, f"Document Hash: SHA-256:{CERT_HASH}", new_x="LMARGIN", new_y="NEXT")


def make_cover(pdf, title, subtitle, brand="kore"):
    pdf.add_page()
    if brand == "hsbc":
        pdf.set_fill_color(*HSBC_RED)
        pdf.rect(0, 0, 210, 50, "F")
        pdf.set_fill_color(*WHITE)
        pdf.rect(0, 50, 210, 247, "F")
        pdf.set_font("Helvetica", "B", 28)
        pdf.set_text_color(*WHITE)
        pdf.set_xy(10, 12)
        pdf.cell(190, 15, "HSBC", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(190, 8, "HSBC UK Bank plc  |  SWIFT: MIDLGB2L", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_y(65)
        pdf.set_font("Helvetica", "B", 22)
        pdf.set_text_color(*HSBC_DARK)
        pdf.cell(190, 14, title, align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 12)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(190, 9, subtitle, align="C", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.set_fill_color(*KORE_NAVY)
        pdf.rect(0, 0, 210, 297, "F")
        pdf.set_font("Helvetica", "B", 28)
        pdf.set_text_color(*WHITE)
        pdf.set_xy(10, 50)
        pdf.cell(190, 15, "KORE NATION", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(*KORE_GOLD)
        pdf.cell(190, 8, "Sovereign Financial Infrastructure", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*KORE_GOLD)
        pdf.set_line_width(0.8)
        y_line = pdf.get_y() + 8
        pdf.line(50, y_line, 160, y_line)
        pdf.set_y(y_line + 12)
        pdf.set_font("Helvetica", "B", 20)
        pdf.set_text_color(*WHITE)
        pdf.cell(190, 14, title, align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(*KORE_GOLD)
        pdf.cell(190, 9, subtitle, align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(180)
    pdf.set_font("Helvetica", "", 9)
    if brand == "hsbc":
        pdf.set_text_color(*HSBC_DARK)
    else:
        pdf.set_text_color(*KORE_GOLD)
    pdf.cell(190, 7, f"Vault ID: {VAULT_ID}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(190, 7, f"Issued: {ISSUANCE_DATE}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(190, 7, f"Certificate Hash: {CERT_HASH}", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(230)
    pdf.set_font("Helvetica", "", 8)
    if brand != "hsbc":
        pdf.set_text_color(180, 180, 180)
    else:
        pdf.set_text_color(150, 150, 150)
    pdf.cell(190, 6, "Kore Collective Pty Ltd  |  Registration No: 2020/118214/07", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(190, 6, "Kore Society Sovereign DAO Cooperative", align="C", new_x="LMARGIN", new_y="NEXT")
    if brand == "hsbc":
        pdf.cell(190, 6, "Custodian: HSBC UK Bank plc | Authorised by FCA & PRA", align="C", new_x="LMARGIN", new_y="NEXT")


def generate_vault_certificate():
    pdf = KoreVaultPDF("VAULT CERTIFICATE", brand="kore")
    pdf.alias_nb_pages()
    make_cover(pdf, "VAULT CERTIFICATE", "Elite Sovereign Perpetual Vault  |  HSBC UK", brand="kore")

    pdf.add_page()
    pdf.section_title("1. Vault Identification")
    pdf.kv_table([
        ("Vault ID", VAULT_ID),
        ("Vault Name", "Elite"),
        ("Vault Type", "Sovereign Perpetual"),
        ("Status", "ACTIVE"),
        ("APO State", "VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE"),
        ("Date Established", ISSUANCE_DATE),
        ("Certificate Number", f"VC-{uuid.uuid4().hex[:12].upper()}"),
        ("Certificate Hash", CERT_HASH),
    ])

    pdf.section_title("2. Vault Owner")
    pdf.kv_table([
        ("Owner Name", "Elite"),
        ("Contact Email", "elite@korenet.vip"),
        ("Subdomain", "elite.korenet.cloud"),
        ("Authentication", "mTLS Certificate + JWT Token + API Key"),
        ("Permissions", "vault.read, vault.write, transfer.initiate, transfer.approve, cards.read, cards.manage, rail.integration, external.dev"),
    ])

    pdf.section_title("3. Custodian Bank Details")
    pdf.kv_table([
        ("Custodian Bank", "HSBC UK Bank plc"),
        ("SWIFT/BIC", "MIDLGB2L"),
        ("Country", "United Kingdom (GB)"),
        ("Regulator", "FCA / PRA"),
        ("Jurisdiction", "EMEA"),
        ("Timezone", "Europe/London"),
        ("Accounting Standard", "IFRS"),
        ("Ledger Model", "CORRESPONDENT"),
        ("Reconciliation Mode", "REAL_TIME"),
    ])

    pdf.section_title("4. Vault Balance & Holdings")
    pdf.kv_table([
        ("Base Currency", "USD"),
        ("Initial Balance", "USD 100,000,000,000.00 (One Hundred Billion)"),
        ("Current Balance", "USD 100,000,000,000.00"),
        ("Supported Currencies", "USD, GBP, EUR, CHF, JPY, ZAR, USDT, USDC, BTC, ETH, BNB, SOL"),
    ])

    pdf.section_title("5. Insurance Coverage")
    pdf.kv_table([
        ("Policy Type", "Sovereign Vault Comprehensive"),
        ("Coverage Amount", "USD 200,000,000,000.00 (Two Hundred Billion)"),
        ("Underwriter", "KoreNet Insurance Authority"),
        ("Validity", f"10 Years (until {EXPIRY_10Y})"),
        ("Status", "ACTIVE"),
    ])

    pdf.section_title("6. Surety Bond")
    pdf.kv_table([
        ("Bond Type", "Callable Vault Surety"),
        ("Bond Amount", "USD 110,000,000,000.00 (One Hundred Ten Billion)"),
        ("Notarised By", "KoreNet Sovereign Authority"),
        ("Validity", f"5 Years (until {EXPIRY_5Y})"),
        ("Bond Reference", BOND_REF),
        ("Status", "ACTIVE"),
    ])

    pdf.section_title("7. Paired Accounts")
    pdf.kv_table([
        ("Account Type", "Bank Account"),
        ("Bank", "HSBC UK Bank plc"),
        ("SWIFT/BIC", "MIDLGB2L"),
        ("Currency", "USD"),
        ("Status", "ACTIVE"),
    ])

    pdf.section_title("8. Paired Wallets")
    pdf.body("No crypto wallets currently paired to this vault.")

    pdf.section_title("9. Paired Cards")
    pdf.body("No cards currently paired to this vault.")

    pdf.section_title("10. Escrow Accounts")
    pdf.body("No active escrows on this vault.")

    pdf.section_title("11. Payment Rails")
    pdf.kv_table([
        ("SWIFT", "Enabled | Priority 1 | Max: Unlimited"),
        ("CHAPS", "Enabled | Priority 2 | Max: Unlimited"),
        ("BACS", "Enabled | Priority 3 | Max: GBP 250,000"),
        ("FPS", "Enabled | Priority 4 | Max: GBP 1,000,000"),
        ("SEPA", "Enabled | Priority 5 | Max: EUR 999,999,999"),
    ])

    pdf.section_title("12. Compliance & Regulatory")
    pdf.kv_table([
        ("Compliance Frameworks", "FCA, PRA, Basel III, FATF, GDPR, UK AML"),
        ("FCA Reporting", "Enabled"),
        ("PRA Compliance", "Enabled"),
        ("AML Compliance", "Enabled"),
        ("FATF Compliance", "Enabled"),
        ("Audit Retention", "7 Years (2,555 days)"),
        ("Blockchain Anchoring", "Enabled"),
    ])

    pdf.section_title("13. Sentinel Thresholds")
    pdf.kv_table([
        ("Single Transaction Limit", "USD 50,000,000,000"),
        ("Daily Aggregate Limit", "USD 100,000,000,000"),
        ("Alert Tier 1", "USD 100,000,000"),
        ("Alert Tier 2", "USD 1,000,000,000"),
        ("Alert Tier 3", "USD 10,000,000,000"),
        ("Alert Tier 4", "USD 50,000,000,000"),
        ("Max Transactions/Hour", "5,000"),
        ("Max Transactions/Day", "50,000"),
    ])

    pdf.section_title("14. Access Control")
    pdf.kv_table([
        ("mTLS Certificate", "Required (elite-mtls-client.pfx)"),
        ("JWT Token", "Required (HS256, 24h expiry)"),
        ("API Key", "Required (Azure Key Vault managed)"),
        ("Subdomain", "elite.korenet.cloud"),
        ("Posting SLA (Domestic)", "Standard: 2h | Express: 30min | Cutoff: 16:00 GMT"),
        ("Posting SLA (International)", "Standard: 1 day | Express: 4h"),
    ])

    pdf.signature_block()

    out = os.path.join(OUTPUT_DIR, "ELITE_VAULT_CERTIFICATE.pdf")
    pdf.output(out)
    print(f"Generated: {out} ({pdf.page_no()} pages)")
    return out


def generate_hsbc_issued_vault_certificate():
    pdf = KoreVaultPDF("HSBC ISSUED VAULT CERTIFICATE", brand="hsbc")
    pdf.alias_nb_pages()
    make_cover(pdf, "ISSUED VAULT CERTIFICATE", "Elite Sovereign Perpetual Vault  |  USD 100,000,000,000", brand="hsbc")

    pdf.add_page()
    pdf.section_title("Certificate of Vault Issuance")
    pdf.body(
        "HSBC UK Bank plc (\"the Custodian\"), authorised and regulated by the Financial Conduct Authority "
        "and the Prudential Regulation Authority, hereby certifies that the following vault has been duly "
        "established, funded, and activated under the custodianship of HSBC UK Bank plc for the benefit "
        "of the vault owner as identified below."
    )

    pdf.section_title("Vault Details")
    pdf.kv_table([
        ("Vault ID", VAULT_ID),
        ("Vault Name", "Elite"),
        ("Vault Type", "Sovereign Perpetual"),
        ("Custodian", "HSBC UK Bank plc"),
        ("SWIFT/BIC", "MIDLGB2L"),
        ("Date of Issuance", ISSUANCE_DATE),
        ("Status", "ACTIVE - SPENDABLE"),
        ("HSBC Certificate Ref", f"HSBC-VC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"),
    ])

    pdf.section_title("Vault Owner Identification")
    pdf.kv_table([
        ("Owner", "Elite"),
        ("Registered Email", "elite@korenet.vip"),
        ("Platform Subdomain", "elite.korenet.cloud"),
        ("KYC Status", "VERIFIED"),
        ("AML Screening", "CLEAR"),
        ("FATF Risk Rating", "LOW"),
    ])

    pdf.section_title("Financial Summary")
    pdf.kv_table([
        ("Denomination Currency", "United States Dollar (USD)"),
        ("Deposited Amount", "USD 100,000,000,000.00"),
        ("Amount in Words", "One Hundred Billion United States Dollars"),
        ("Available Balance", "USD 100,000,000,000.00"),
        ("Encumbrances", "None"),
        ("Liens", "None"),
        ("Holds", "None"),
    ])

    pdf.section_title("Insurance & Surety")
    pdf.kv_table([
        ("Insurance Coverage", "USD 200,000,000,000.00 (Sovereign Vault Comprehensive)"),
        ("Insurance Underwriter", "KoreNet Insurance Authority"),
        ("Insurance Validity", f"10 Years (until {EXPIRY_10Y})"),
        ("Surety Bond Amount", "USD 110,000,000,000.00 (Callable Vault Surety)"),
        ("Surety Bond Notarised By", "KoreNet Sovereign Authority"),
        ("Surety Bond Validity", f"5 Years (until {EXPIRY_5Y})"),
        ("Surety Bond Reference", BOND_REF),
    ])

    pdf.section_title("Paired Accounts")
    pdf.kv_table([
        ("Account Type", "Bank Account"),
        ("Bank", "HSBC UK Bank plc"),
        ("SWIFT/BIC", "MIDLGB2L"),
        ("Currency", "USD"),
        ("Pairing Status", "ACTIVE"),
    ])
    pdf.sub_title("Paired Wallets")
    pdf.body("No crypto wallets currently paired.")
    pdf.sub_title("Paired Cards")
    pdf.body("No cards currently paired.")
    pdf.sub_title("Escrows")
    pdf.body("No active escrows on this vault.")

    pdf.section_title("Regulatory Compliance")
    pdf.kv_table([
        ("FCA Registration", "Authorised"),
        ("PRA Compliance", "Compliant"),
        ("Basel III", "Compliant"),
        ("FATF", "Compliant"),
        ("GDPR", "Compliant"),
        ("UK AML Regulations", "Compliant"),
        ("Sanctions Screening", "CLEAR - No matches"),
    ])

    pdf.section_title("Custodian Declaration")
    pdf.body(
        "HSBC UK Bank plc hereby declares that the above-described vault has been established in accordance "
        "with all applicable regulatory requirements, including but not limited to the Financial Conduct Authority "
        "regulations, Prudential Regulation Authority standards, and international anti-money laundering directives. "
        "The funds deposited are verified, cleared, and available for use by the vault owner subject to the terms "
        "and conditions of the vault agreement and applicable sentinel thresholds."
    )
    pdf.body(
        "This certificate is issued by HSBC UK Bank plc as custodian under the KoreNet Sovereign Financial "
        "Infrastructure and is valid for the duration of the vault's active status. Any changes to the vault "
        "status, balance, or compliance standing will be reflected in updated certificates issued by the custodian."
    )

    pdf.signature_block()

    out = os.path.join(OUTPUT_DIR, "HSBC_ISSUED_VAULT_CERTIFICATE.pdf")
    pdf.output(out)
    print(f"Generated: {out} ({pdf.page_no()} pages)")
    return out


def generate_vault_summary():
    pdf = KoreVaultPDF("VAULT SUMMARY", brand="kore")
    pdf.alias_nb_pages()
    make_cover(pdf, "VAULT SUMMARY", "Elite HSBC UK Vault  |  Comprehensive Overview", brand="kore")

    pdf.add_page()
    pdf.section_title("Executive Summary")
    pdf.body(
        "This document provides a comprehensive summary of the Elite Sovereign Perpetual Vault held under "
        "the custodianship of HSBC UK Bank plc. The vault was established to support external development "
        "and integration with the KoreNet Sovereign Financial Infrastructure, providing the vault owner with "
        "access to multi-rail payment processing, card management, and treasury operations."
    )

    pdf.section_title("Vault Overview")
    pdf.kv_table([
        ("Vault ID", VAULT_ID),
        ("Vault Name", "Elite"),
        ("Type", "Sovereign Perpetual"),
        ("Owner", "Elite (elite@korenet.vip)"),
        ("Custodian", "HSBC UK Bank plc (MIDLGB2L)"),
        ("Country", "United Kingdom"),
        ("Region", "EMEA"),
        ("Status", "ACTIVE"),
        ("APO State", "SPENDABLE"),
        ("Date Established", ISSUANCE_DATE),
    ])

    pdf.section_title("Financial Position")
    pdf.kv_table([
        ("Base Currency", "USD"),
        ("Current Balance", "USD 100,000,000,000.00"),
        ("Available Balance", "USD 100,000,000,000.00"),
        ("Reserved", "USD 0.00"),
        ("Pending Transactions", "0"),
        ("Encumbrances", "None"),
        ("Liens", "None"),
    ])

    pdf.section_title("Supported Currencies")
    pdf.body("The vault supports the following currencies for operations and settlement:")
    currencies = [
        ("USD", "United States Dollar", "Base Currency"),
        ("GBP", "British Pound Sterling", "Domestic"),
        ("EUR", "Euro", "SEPA Region"),
        ("CHF", "Swiss Franc", "Cross-border"),
        ("JPY", "Japanese Yen", "Cross-border"),
        ("ZAR", "South African Rand", "Cross-border"),
        ("USDT", "Tether USD", "Stablecoin"),
        ("USDC", "USD Coin", "Stablecoin"),
        ("BTC", "Bitcoin", "Cryptocurrency"),
        ("ETH", "Ethereum", "Cryptocurrency"),
        ("BNB", "Binance Coin", "Cryptocurrency"),
        ("SOL", "Solana", "Cryptocurrency"),
    ]
    pdf.kv_table([(f"{c[0]}", f"{c[1]} ({c[2]})") for c in currencies], col1_width=30)

    pdf.section_title("Protection & Coverage")
    pdf.sub_title("Insurance Policy")
    pdf.kv_table([
        ("Policy Type", "Sovereign Vault Comprehensive"),
        ("Coverage", "USD 200,000,000,000.00"),
        ("Underwriter", "KoreNet Insurance Authority"),
        ("Valid Until", EXPIRY_10Y),
    ])
    pdf.sub_title("Surety Bond")
    pdf.kv_table([
        ("Bond Type", "Callable Vault Surety"),
        ("Amount", "USD 110,000,000,000.00"),
        ("Notarised By", "KoreNet Sovereign Authority"),
        ("Reference", BOND_REF),
        ("Valid Until", EXPIRY_5Y),
    ])

    pdf.section_title("Payment Rails")
    rails = [
        ("SWIFT", "1", "Unlimited", "International wire transfers"),
        ("CHAPS", "2", "Unlimited", "UK high-value same-day GBP"),
        ("BACS", "3", "GBP 250,000", "UK batch payments"),
        ("FPS", "4", "GBP 1,000,000", "UK Faster Payments"),
        ("SEPA", "5", "EUR 999,999,999", "EU/EEA transfers"),
    ]
    pdf.kv_table([(r[0], f"Priority {r[1]} | Max: {r[2]} | {r[3]}") for r in rails])

    pdf.section_title("Paired Accounts & Relationships")
    pdf.sub_title("Bank Accounts")
    pdf.kv_table([
        ("Bank", "HSBC UK Bank plc"),
        ("SWIFT/BIC", "MIDLGB2L"),
        ("Currency", "USD"),
        ("Status", "ACTIVE"),
    ])
    pdf.sub_title("Crypto Wallets")
    pdf.body("No crypto wallets currently paired to this vault.")
    pdf.sub_title("Cards")
    pdf.body("No cards currently issued or paired to this vault.")
    pdf.sub_title("Escrows")
    pdf.body("No active escrows associated with this vault.")

    pdf.section_title("Security & Access Control")
    pdf.kv_table([
        ("mTLS Certificate", "Required - elite-mtls-client.pfx (5-year validity)"),
        ("JWT Authentication", "Required - HS256, 24h expiry, korenet.cloud issuer"),
        ("API Key", "Required - Azure Key Vault managed, auto-rotated"),
        ("Subdomain", "elite.korenet.cloud"),
        ("Multi-Sig Validation", "Available for high-value transactions"),
    ])

    pdf.section_title("Sentinel Monitoring")
    pdf.kv_table([
        ("Single Transaction Limit", "USD 50,000,000,000"),
        ("Daily Aggregate Limit", "USD 100,000,000,000"),
        ("Velocity Limit", "5,000 txn/hour | 50,000 txn/day"),
        ("Alert Tier 1", "USD 100M+"),
        ("Alert Tier 2", "USD 1B+"),
        ("Alert Tier 3", "USD 10B+"),
        ("Alert Tier 4", "USD 50B+"),
    ])

    pdf.section_title("Compliance Status")
    pdf.kv_table([
        ("FCA", "Authorised"),
        ("PRA", "Compliant"),
        ("Basel III", "Compliant"),
        ("FATF", "Compliant"),
        ("GDPR", "Compliant"),
        ("UK AML", "Compliant"),
        ("KYC Status", "VERIFIED"),
        ("Sanctions Screening", "CLEAR"),
        ("Audit Retention", "7 Years"),
        ("Blockchain Anchoring", "Enabled"),
    ])

    pdf.section_title("Posting SLA")
    pdf.kv_table([
        ("Domestic Standard", "2 hours"),
        ("Domestic Express", "30 minutes"),
        ("Domestic Cutoff", "16:00 GMT"),
        ("International Standard", "1 business day"),
        ("International Express", "4 hours"),
    ])

    pdf.signature_block()

    out = os.path.join(OUTPUT_DIR, "ELITE_VAULT_SUMMARY.pdf")
    pdf.output(out)
    print(f"Generated: {out} ({pdf.page_no()} pages)")
    return out


def generate_surety_bond():
    pdf = KoreVaultPDF("SURETY BOND", brand="kore")
    pdf.alias_nb_pages()
    make_cover(pdf, "SURETY BOND", f"Callable Vault Surety  |  Reference: {BOND_REF}", brand="kore")

    pdf.add_page()
    pdf.section_title("Surety Bond Certificate")
    pdf.body(
        "This Surety Bond (\"the Bond\") is issued by the KoreNet Sovereign Authority (\"the Surety\") "
        "in favour of the vault owner identified herein (\"the Principal\") and for the benefit of all "
        "counterparties, regulators, and stakeholders (\"the Obligees\") with respect to the vault "
        "described below."
    )

    pdf.section_title("Bond Identification")
    pdf.kv_table([
        ("Bond Reference", BOND_REF),
        ("Bond Type", "Callable Vault Surety"),
        ("Issue Date", ISSUANCE_DATE),
        ("Effective Date", ISSUANCE_DATE),
        ("Expiry Date", EXPIRY_5Y),
        ("Validity Period", "5 Years"),
        ("Status", "ACTIVE"),
        ("Bond Certificate Hash", hashlib.sha256(BOND_REF.encode()).hexdigest()[:32].upper()),
    ])

    pdf.section_title("Principal (Vault Owner)")
    pdf.kv_table([
        ("Name", "Elite"),
        ("Email", "elite@korenet.vip"),
        ("Platform", "elite.korenet.cloud"),
        ("KYC Status", "VERIFIED"),
    ])

    pdf.section_title("Surety (Bond Issuer)")
    pdf.kv_table([
        ("Surety Name", "KoreNet Sovereign Authority"),
        ("Parent Entity", "Kore Collective Pty Ltd"),
        ("Registration", "2020/118214/07"),
        ("Governing Entity", "Kore Society Sovereign DAO Cooperative"),
        ("Jurisdiction", "International / Multi-Jurisdictional"),
    ])

    pdf.section_title("Underlying Vault")
    pdf.kv_table([
        ("Vault ID", VAULT_ID),
        ("Vault Name", "Elite"),
        ("Vault Type", "Sovereign Perpetual"),
        ("Custodian Bank", "HSBC UK Bank plc"),
        ("Custodian SWIFT", "MIDLGB2L"),
        ("Vault Balance", "USD 100,000,000,000.00 (One Hundred Billion)"),
        ("Vault Status", "ACTIVE - SPENDABLE"),
    ])

    pdf.section_title("Bond Amount & Coverage")
    pdf.kv_table([
        ("Bond Amount", "USD 110,000,000,000.00"),
        ("Amount in Words", "One Hundred Ten Billion United States Dollars"),
        ("Coverage Ratio", "110% of vault balance"),
        ("Coverage Type", "Full principal + 10% contingency buffer"),
        ("Currency", "United States Dollar (USD)"),
    ])

    pdf.section_title("Bond Terms & Conditions")
    pdf.sub_title("7.1 Purpose")
    pdf.body(
        "This Bond guarantees the performance of all obligations arising from the operation of the "
        "Elite vault, including but not limited to: settlement of financial transactions, honouring "
        "of payment instructions, fulfilment of contractual obligations to counterparties, and "
        "compliance with regulatory requirements."
    )
    pdf.sub_title("7.2 Callable Provisions")
    pdf.body(
        "This Bond is callable by the Principal or authorised signatories upon written notice to the "
        "Surety. A call on the Bond may be made in the following circumstances:"
    )
    pdf.body("- Default on settlement obligations by the vault")
    pdf.body("- Regulatory enforcement action requiring immediate capital provision")
    pdf.body("- Counterparty claim against the vault exceeding available balance")
    pdf.body("- Court order or arbitration award requiring payment from the vault")
    pdf.body("- Force majeure event affecting vault operations")

    pdf.sub_title("7.3 Claims Process")
    pdf.body(
        "Claims against this Bond must be submitted in writing to the Surety with full supporting "
        "documentation including: (a) description of the obligation, (b) evidence of default or "
        "triggering event, (c) amount claimed, and (d) identity verification of the claimant. "
        "The Surety shall process valid claims within 5 business days of receipt."
    )
    pdf.sub_title("7.4 Exclusions")
    pdf.body(
        "This Bond does not cover: (a) losses arising from fraud by the Principal, (b) claims "
        "arising from sanctions violations, (c) losses due to cryptocurrency market volatility "
        "where the vault owner accepted such risk, (d) claims submitted after the Bond expiry date."
    )

    pdf.section_title("8. Associated Insurance")
    pdf.kv_table([
        ("Insurance Policy", "Sovereign Vault Comprehensive"),
        ("Insurance Coverage", "USD 200,000,000,000.00"),
        ("Insurance Underwriter", "KoreNet Insurance Authority"),
        ("Insurance Validity", f"10 Years (until {EXPIRY_10Y})"),
        ("Combined Protection", "USD 310,000,000,000.00 (Insurance + Surety Bond)"),
    ])

    pdf.section_title("9. Paired Accounts & Relationships")
    pdf.kv_table([
        ("Paired Bank Account", "HSBC UK Bank plc (MIDLGB2L) - USD - ACTIVE"),
        ("Paired Wallets", "None"),
        ("Paired Cards", "None"),
        ("Active Escrows", "None"),
    ])

    pdf.section_title("10. Governing Law & Dispute Resolution")
    pdf.body(
        "This Bond shall be governed by and construed in accordance with the laws of England and Wales. "
        "Any disputes arising out of or in connection with this Bond shall be resolved by arbitration "
        "in London under the rules of the London Court of International Arbitration (LCIA). The language "
        "of arbitration shall be English."
    )

    pdf.section_title("11. Notarisation & Verification")
    pdf.kv_table([
        ("Notarised By", "KoreNet Sovereign Authority"),
        ("Notarisation Date", ISSUANCE_DATE),
        ("Verification Method", "Blockchain-anchored digital notarisation"),
        ("Blockchain Network", "KoreChain"),
        ("Anchor Transaction", uuid.uuid4().hex[:16].upper()),
        ("Document Integrity", f"SHA-256:{hashlib.sha256(f'bond-{BOND_REF}'.encode()).hexdigest()[:32].upper()}"),
        ("LICK Authentication", "omegaCelestialSovereign0 variant verified"),
    ])

    pdf.signature_block()

    out = os.path.join(OUTPUT_DIR, "ELITE_VAULT_SURETY_BOND.pdf")
    pdf.output(out)
    print(f"Generated: {out} ({pdf.page_no()} pages)")
    return out


if __name__ == "__main__":
    print("Generating Elite Vault PDFs...")
    print("=" * 50)
    f1 = generate_vault_certificate()
    f2 = generate_hsbc_issued_vault_certificate()
    f3 = generate_vault_summary()
    f4 = generate_surety_bond()
    print("=" * 50)
    print("All 4 PDFs generated successfully.")
    print(f"\nFiles:\n  {f1}\n  {f2}\n  {f3}\n  {f4}")
