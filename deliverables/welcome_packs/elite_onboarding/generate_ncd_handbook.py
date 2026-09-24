#!/usr/bin/env python3
"""
KoreNet NCD Handbook Generator
Comprehensive educational, practical, and operational guide to Negotiable Certificates of Deposit
Kore Nation Branded PDF
"""

import os
import uuid
from datetime import datetime, timezone

from fpdf import FPDF

KORE_NAVY = (0, 21, 63)
KORE_GOLD = (196, 164, 105)
KORE_DARK = (30, 30, 30)
KORE_GRAY = (100, 100, 100)
KORE_LIGHT_BG = (245, 245, 250)
KORE_WHITE = (255, 255, 255)
KORE_ACCENT = (0, 82, 136)

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


class KoreNationNCDHandbook(FPDF):

    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=25)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_fill_color(*KORE_NAVY)
        self.rect(0, 0, 210, 18, "F")
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*KORE_WHITE)
        self.set_xy(10, 5)
        self.cell(95, 8, "KORE NATION  |  NCD HANDBOOK v7.7.7", 0, 0, "L")
        self.cell(95, 8, "CONFIDENTIAL", 0, 0, "R")
        self.ln(15)

    def footer(self):
        self.set_y(-20)
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.5)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(*KORE_GRAY)
        self.cell(95, 5, "Kore Collective Pty Ltd  |  Reg: 2020/118214/07", 0, 0, "L")
        self.cell(95, 5, f"Page {self.page_no()}/{{nb}}", 0, 0, "R")

    # ------------------------------------------------------------------ helpers
    def section_title(self, num, title):
        self.set_font("Helvetica", "B", 16)
        self.set_text_color(*KORE_NAVY)
        self.cell(0, 12, f"{num}. {title}", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.8)
        self.line(10, self.get_y(), 120, self.get_y())
        self.ln(6)

    def sub_title(self, title):
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(*KORE_ACCENT)
        self.cell(0, 9, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def body(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*KORE_DARK)
        self.multi_cell(0, 5.5, text)
        self.ln(3)

    def bullet(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*KORE_DARK)
        x = self.get_x()
        self.cell(6, 5.5, "-")
        self.multi_cell(0, 5.5, text)
        self.set_x(x)

    def key_value_row(self, key, value, bold_val=False):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*KORE_DARK)
        self.cell(65, 6, f"{key}:")
        self.set_font("Helvetica", "B" if bold_val else "", 10)
        self.cell(0, 6, str(value), new_x="LMARGIN", new_y="NEXT")

    def info_box(self, title, text):
        self.set_fill_color(*KORE_LIGHT_BG)
        y = self.get_y()
        self.rect(10, y, 190, 28, "F")
        self.set_xy(14, y + 3)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*KORE_NAVY)
        self.cell(0, 6, title, new_x="LMARGIN", new_y="NEXT")
        self.set_x(14)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*KORE_DARK)
        self.multi_cell(182, 5, text)
        self.set_y(y + 30)

    def example_box(self, title, lines):
        self.set_fill_color(250, 250, 240)
        self.set_draw_color(*KORE_GOLD)
        y_start = self.get_y()
        h = 10 + len(lines) * 5.5
        if y_start + h > 270:
            self.add_page()
            y_start = self.get_y()
        self.rect(12, y_start, 186, h, "DF")
        self.set_xy(16, y_start + 3)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*KORE_ACCENT)
        self.cell(0, 5, f"EXAMPLE: {title}", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Courier", "", 8)
        self.set_text_color(*KORE_DARK)
        for line in lines:
            self.set_x(16)
            self.cell(0, 5.5, line, new_x="LMARGIN", new_y="NEXT")
        self.set_y(y_start + h + 4)


def build_handbook():
    pdf = KoreNationNCDHandbook()
    pdf.alias_nb_pages()

    # ================================================================ COVER
    pdf.add_page()
    pdf.set_fill_color(*KORE_NAVY)
    pdf.rect(0, 0, 210, 297, "F")

    # gold accent bar
    pdf.set_fill_color(*KORE_GOLD)
    pdf.rect(0, 90, 210, 3, "F")
    pdf.rect(0, 200, 210, 1, "F")

    pdf.set_font("Helvetica", "B", 32)
    pdf.set_text_color(*KORE_WHITE)
    pdf.set_xy(0, 40)
    pdf.cell(210, 15, "KORE NATION", 0, 1, "C")

    pdf.set_font("Helvetica", "", 14)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(210, 10, "Sovereign Financial Infrastructure", 0, 1, "C")

    pdf.set_xy(0, 105)
    pdf.set_font("Helvetica", "B", 24)
    pdf.set_text_color(*KORE_WHITE)
    pdf.cell(210, 14, "NCD HANDBOOK", 0, 1, "C")

    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(200, 200, 210)
    pdf.cell(210, 9, "Negotiable Certificates of Deposit", 0, 1, "C")
    pdf.cell(210, 9, "Educational  |  Practical  |  Operational", 0, 1, "C")

    pdf.set_xy(0, 160)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(210, 8, "Version 7.7.7  |  Omega Ultra Sovereign Edition", 0, 1, "C")
    pdf.cell(
        210,
        8,
        f"Published: {datetime.now(timezone.utc).strftime('%d %B %Y')}",
        0,
        1,
        "C",
    )

    pdf.set_xy(0, 210)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(180, 180, 190)
    pdf.cell(
        210, 6, "Kore Collective Pty Ltd  |  Registration No: 2020/118214/07", 0, 1, "C"
    )
    pdf.cell(210, 6, "Kore Society Sovereign DAO Cooperative", 0, 1, "C")
    pdf.cell(210, 6, "KoreNet Omega Ultra Sovereign Platform", 0, 1, "C")

    # ================================================================ TOC
    pdf.add_page()
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*KORE_NAVY)
    pdf.cell(0, 12, "TABLE OF CONTENTS", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*KORE_GOLD)
    pdf.set_line_width(0.8)
    pdf.line(10, pdf.get_y(), 80, pdf.get_y())
    pdf.ln(8)

    toc = [
        ("1", "Introduction to NCDs"),
        ("2", "Types of NCDs"),
        ("3", "NCD Lifecycle"),
        ("4", "Issuance Process on KoreNet"),
        ("5", "NCD Term Sheet Anatomy"),
        ("6", "Pricing & Valuation"),
        ("7", "Settlement & Clearstream Registration"),
        ("8", "Trading & Secondary Market"),
        ("9", "Regulatory & Compliance Framework"),
        ("10", "Operational Workflows & API Examples"),
        ("11", "Risk Management"),
        ("12", "Practical Case Studies"),
        ("13", "Glossary"),
    ]
    for num, title in toc:
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(*KORE_DARK)
        pdf.cell(12, 8, num + ".")
        pdf.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")

    # ================================================================ CH 1
    pdf.add_page()
    pdf.section_title("1", "Introduction to NCDs")

    pdf.body(
        "A Negotiable Certificate of Deposit (NCD) is a fixed-term deposit instrument issued by a bank "
        "or financial institution that is freely transferable in the secondary market. Unlike a standard "
        "certificate of deposit, an NCD can be bought, sold, and assigned without requiring the issuer's "
        "consent, making it a highly liquid money-market instrument."
    )

    pdf.sub_title("1.1 What Makes NCDs Unique")
    pdf.bullet(
        "Negotiability: NCDs can be transferred by delivery or endorsement, unlike ordinary time deposits."
    )
    pdf.bullet(
        "Liquidity: They trade actively in the secondary market, providing investors with flexible exit options."
    )
    pdf.bullet(
        "Senior Unsecured Obligation: NCDs rank pari passu with other senior unsecured obligations of the issuer."
    )
    pdf.bullet(
        "Large Denominations: Typically issued in amounts of USD 1,000,000 or more, targeting institutional investors."
    )
    pdf.bullet(
        "Fixed or Floating Rate: Interest may be at a fixed rate or linked to a benchmark (e.g., SOFR, JIBAR, SONIA)."
    )
    pdf.ln(3)

    pdf.sub_title("1.2 Key Participants")
    pdf.bullet(
        "Issuer: The bank or financial institution that creates and sells the NCD."
    )
    pdf.bullet("Holder/Beneficiary: The investor or entity that purchases the NCD.")
    pdf.bullet(
        "Depository: Clearstream, Euroclear, or STRATE that holds the NCD in book-entry form."
    )
    pdf.bullet(
        "Paying Agent: The entity responsible for disbursing interest and principal payments."
    )
    pdf.bullet(
        "KoreNet Platform: The sovereign financial infrastructure that orchestrates issuance, settlement, and lifecycle management."
    )
    pdf.ln(3)

    pdf.sub_title("1.3 Why NCDs Matter in KoreNet")
    pdf.body(
        "Within the KoreNet ecosystem, NCDs serve as foundational instruments for treasury management, "
        "liquidity provisioning, and sovereign vault capitalisation. They enable institutional vaults to "
        "hold verifiable, yield-bearing instruments that are blockchain-anchored and compliant with "
        "international settlement standards (SWIFT, Clearstream, Euroclear). Every NCD issued through "
        "KoreNet receives an ISIN, a blockchain anchor hash, and full compliance documentation."
    )

    # ================================================================ CH 2
    pdf.add_page()
    pdf.section_title("2", "Types of NCDs")

    pdf.sub_title("2.1 Immediately Callable NCDs (Zero Coupon)")
    pdf.body(
        "An immediately callable NCD grants the holder the absolute right to demand repayment of the "
        "full principal amount at any time prior to maturity. These instruments typically carry 0% interest "
        "and are used for liquidity positioning and balance-sheet optimisation."
    )
    pdf.info_box(
        "KEY FEATURE",
        "The holder may, at any time, deliver a Call Notice to the Issuer demanding immediate "
        "repayment. The Issuer must pay the full principal plus any accrued interest in immediately "
        "available funds within the specified settlement window (typically T+0 or T+1).",
    )
    pdf.ln(2)

    pdf.sub_title("2.2 Fixed-Rate Coupon NCDs")
    pdf.body(
        "Fixed-rate NCDs pay a predetermined interest rate for the life of the instrument. Interest is "
        "typically paid semi-annually or annually in arrears. These are the most common NCD type for "
        "institutional treasury operations."
    )
    pdf.example_box(
        "Fixed-Rate NCD Parameters",
        [
            "Issuer:      HSBC UK Bank plc",
            "Principal:   USD 100,000,000,000.00",
            "Rate:        4.75% per annum (fixed)",
            "Term:        5 years",
            "Day Count:   Actual/365 (Fixed)",
            "Payment:     Semi-annually in arrears",
            "Governing:   Laws of England and Wales",
        ],
    )
    pdf.ln(2)

    pdf.sub_title("2.3 Floating-Rate NCDs")
    pdf.body(
        "Floating-rate NCDs have interest rates linked to a reference benchmark plus a spread. "
        "Common benchmarks include SOFR (USD), SONIA (GBP), EURIBOR (EUR), and JIBAR (ZAR). "
        "The rate resets at defined intervals (quarterly, semi-annually)."
    )
    pdf.example_box(
        "Floating-Rate NCD Parameters",
        [
            "Issuer:      Barclays Bank plc",
            "Principal:   GBP 10,000,000,000.00",
            "Rate:        SONIA + 125 bps (floating, quarterly reset)",
            "Term:        3 years",
            "Day Count:   Actual/365",
            "Payment:     Quarterly in arrears",
        ],
    )
    pdf.ln(2)

    pdf.sub_title("2.4 Dual-Currency NCDs")
    pdf.body(
        "Dual-currency NCDs are issued in one currency but pay interest or principal in another. "
        "These are used for cross-border treasury operations and FX exposure management."
    )

    # ================================================================ CH 3
    pdf.add_page()
    pdf.section_title("3", "NCD Lifecycle")

    pdf.sub_title("3.1 Lifecycle Stages")
    stages = [
        (
            "Origination",
            "Issuer determines terms, amount, currency, rate, and maturity.",
        ),
        (
            "Issuance",
            "NCD is created, ISIN assigned, Clearstream registration initiated.",
        ),
        (
            "Primary Placement",
            "NCD sold to initial investor/holder via private placement or auction.",
        ),
        (
            "Settlement",
            "Funds transferred from holder to issuer; NCD credited to holder's custody account.",
        ),
        (
            "Coupon Payments",
            "Periodic interest payments made to registered holder on payment dates.",
        ),
        (
            "Secondary Trading",
            "NCD may be bought/sold in the secondary market without issuer consent.",
        ),
        (
            "Maturity/Call",
            "Principal repaid to holder at maturity or upon exercise of call right.",
        ),
        (
            "Redemption",
            "NCD cancelled; final settlement completed; blockchain record finalised.",
        ),
    ]
    for i, (stage, desc) in enumerate(stages, 1):
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*KORE_ACCENT)
        pdf.cell(8, 6, f"{i}.")
        pdf.cell(35, 6, stage)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*KORE_DARK)
        pdf.cell(0, 6, desc, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.sub_title("3.2 Lifecycle Diagram")
    pdf.set_font("Courier", "", 9)
    pdf.set_text_color(*KORE_DARK)
    diagram = [
        "  Origination --> Issuance --> ISIN Assignment --> Clearstream Registration",
        "       |                                                    |",
        "       v                                                    v",
        "  Primary Placement --> Settlement (T+0/T+1) --> Custody Account Credit",
        "       |                                                    |",
        "       v                                                    v",
        "  Coupon Payments (periodic) <-----> Secondary Market Trading",
        "       |                                                    |",
        "       v                                                    v",
        "  Maturity / Call Exercise --> Final Redemption --> Blockchain Finalisation",
    ]
    for line in diagram:
        pdf.cell(0, 5, line, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ================================================================ CH 4
    pdf.add_page()
    pdf.section_title("4", "Issuance Process on KoreNet")

    pdf.sub_title("4.1 Step-by-Step Issuance")
    pdf.body(
        "KoreNet provides a fully orchestrated NCD issuance pipeline that handles everything from "
        "term sheet generation to Clearstream registration and blockchain anchoring."
    )

    steps = [
        (
            "Step 1: Define Terms",
            "Specify issuer, principal, currency, rate, term, day count convention, and governing law.",
        ),
        (
            "Step 2: Generate Term Sheet",
            "KoreNet auto-generates a compliant term sheet with all required legal provisions.",
        ),
        (
            "Step 3: ISIN Assignment",
            "An ISIN is generated and registered with the relevant national numbering agency.",
        ),
        (
            "Step 4: Certificate Creation",
            "A formal NCD certificate is created with full legal text and signatory blocks.",
        ),
        (
            "Step 5: Clearstream Registration",
            "The NCD is registered with Clearstream Banking S.A. for settlement eligibility.",
        ),
        (
            "Step 6: Blockchain Anchoring",
            "A SHA-256 hash of the certificate is anchored to the Ethereum mainnet via KoreChain.",
        ),
        (
            "Step 7: Compliance Pack",
            "AML/KYC/FATF compliance documentation is generated and attached.",
        ),
        (
            "Step 8: Settlement",
            "Funds are transferred via SWIFT/CHAPS/FPS and the NCD is credited to the holder's account.",
        ),
    ]
    for title, desc in steps:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*KORE_NAVY)
        pdf.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*KORE_DARK)
        pdf.multi_cell(0, 5.5, desc)
        pdf.ln(2)

    pdf.ln(2)
    pdf.sub_title("4.2 API Example: Issue an NCD")
    pdf.example_box(
        "POST /api/ncd/issue",
        [
            "curl -X POST https://api.korenet.cloud/api/ncd/issue \\",
            "  --cert-type P12 --cert ./elite-mtls-client.pfx:<PASSWORD> \\",
            '  -H "Authorization: Bearer <JWT_TOKEN>" \\',
            '  -H "Content-Type: application/json" \\',
            "  -d '{",
            '    "issuer": "HSBC UK Bank plc",',
            '    "issuerBIC": "MIDLGB2L",',
            '    "holderEntity": "Kore Collective Pty Ltd",',
            '    "holderRegistration": "2020/118214/07",',
            '    "principal": 100000000000,',
            '    "currency": "USD",',
            '    "interestRate": 4.75,',
            '    "termYears": 5,',
            '    "dayCountConvention": "Actual/365",',
            '    "paymentFrequency": "semi-annual",',
            '    "governingLaw": "England and Wales",',
            '    "callable": false',
            "  }'",
        ],
    )

    # ================================================================ CH 5
    pdf.add_page()
    pdf.section_title("5", "NCD Term Sheet Anatomy")

    pdf.body(
        "Every NCD issued through KoreNet includes a comprehensive term sheet. Below is a detailed "
        "breakdown of each section and its significance."
    )

    fields = [
        (
            "1. Issuer",
            "The bank or institution creating the NCD. Must be a regulated financial entity.",
        ),
        (
            "2. Instrument",
            "Describes the NCD as a senior, unsecured, unsubordinated deposit obligation.",
        ),
        ("3. Issue Size", "The total principal amount (e.g., USD 100,000,000,000.00)."),
        ("4. Currency", "The denomination currency (USD, GBP, EUR, ZAR, etc.)."),
        (
            "5. Denominations",
            "Minimum trading size, typically USD/GBP 1,000,000 and integral multiples.",
        ),
        (
            "6. Issue Date",
            "The date the NCD becomes effective and interest begins accruing.",
        ),
        ("7. Maturity Date", "The date on which the principal must be repaid in full."),
        (
            "8. Term",
            "Duration from issue to maturity (e.g., 1 year, 3 years, 5 years).",
        ),
        (
            "9. Interest Rate",
            "Fixed rate or floating benchmark + spread (e.g., 5% p.a. or SONIA + 125bps).",
        ),
        (
            "10. Interest Payment",
            "Frequency and method (annually, semi-annually, quarterly in arrears).",
        ),
        (
            "11. Day Count",
            "Convention for calculating accrued interest (Actual/365, Actual/360, 30/360).",
        ),
        (
            "12. Redemption",
            "Terms for repayment at maturity and any early redemption provisions.",
        ),
        (
            "13. Status",
            "Confirms pari passu ranking with other senior unsecured obligations.",
        ),
        (
            "14. Form",
            "Bearer or registered form; transferable by delivery or endorsement.",
        ),
        (
            "15. Transferability",
            "Confirms free transferability in the secondary market.",
        ),
        (
            "16. Taxation",
            "Payments made free of withholding tax unless required by law.",
        ),
        (
            "17. Governing Law",
            "Jurisdiction governing the NCD (typically England and Wales).",
        ),
        (
            "18. Documentation",
            "References to master issuance agreements and offering circulars.",
        ),
    ]
    for f_title, f_desc in fields:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*KORE_NAVY)
        pdf.cell(0, 6, f_title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*KORE_DARK)
        pdf.multi_cell(0, 5, f_desc)
        pdf.ln(1)

    # ================================================================ CH 6
    pdf.add_page()
    pdf.section_title("6", "Pricing & Valuation")

    pdf.sub_title("6.1 Fixed-Rate NCD Pricing")
    pdf.body(
        "The price of a fixed-rate NCD is determined by discounting all future cash flows "
        "(coupon payments and principal repayment) at the prevailing market yield."
    )
    pdf.example_box(
        "Pricing Formula",
        [
            "Price = SUM [ C / (1 + y)^t ] + [ F / (1 + y)^n ]",
            "",
            "Where:",
            "  C = Coupon payment per period",
            "  y = Market yield per period",
            "  t = Period number (1, 2, ..., n)",
            "  F = Face value (principal)",
            "  n = Total number of periods",
            "",
            "Example: USD 1B NCD, 5% coupon, 5-year term, market yield 4.5%",
            "  Annual coupon = USD 50,000,000",
            "  Price = 50M/(1.045)^1 + 50M/(1.045)^2 + ... + 1.05B/(1.045)^5",
            "  Price = USD 1,021,948,012.55 (premium, since coupon > yield)",
        ],
    )
    pdf.ln(3)

    pdf.sub_title("6.2 Floating-Rate NCD Pricing")
    pdf.body(
        "Floating-rate NCDs are typically priced near par because the coupon resets to market rates "
        "at each fixing date. The spread over the benchmark reflects the issuer's credit risk."
    )

    pdf.sub_title("6.3 Zero-Coupon (Callable) NCD Pricing")
    pdf.body(
        "Zero-coupon NCDs are issued at a discount to face value. The price is simply the present "
        "value of the face amount discounted at the market yield."
    )
    pdf.example_box(
        "Zero-Coupon Pricing",
        [
            "Price = F / (1 + y)^n",
            "",
            "Example: USD 500M face, 3-year term, yield 4%",
            "  Price = 500,000,000 / (1.04)^3 = USD 444,498,082.20",
            "  Discount = USD 55,501,917.80",
        ],
    )
    pdf.ln(3)

    pdf.sub_title("6.4 Accrued Interest Calculation")
    pdf.body(
        "When trading an NCD between coupon dates, the buyer pays the seller accrued interest "
        "in addition to the clean price."
    )
    pdf.example_box(
        "Accrued Interest (Actual/365)",
        [
            "Accrued Interest = Principal x Rate x (Days Since Last Coupon / 365)",
            "",
            "Example: USD 1B, 5% rate, 120 days since last coupon",
            "  AI = 1,000,000,000 x 0.05 x (120/365) = USD 16,438,356.16",
        ],
    )

    # ================================================================ CH 7
    pdf.add_page()
    pdf.section_title("7", "Settlement & Clearstream Registration")

    pdf.sub_title("7.1 Settlement Process")
    pdf.body(
        "NCDs issued through KoreNet settle via Delivery versus Payment (DvP) through recognised "
        "international central securities depositories (ICSDs). The primary settlement venue is "
        "Clearstream Banking S.A., Luxembourg."
    )
    steps_settle = [
        "1. Trade confirmed between issuer and holder",
        "2. Settlement instructions matched in Clearstream/Euroclear",
        "3. Cash leg: SWIFT payment from holder to issuer (via CHAPS/Fedwire/TARGET2)",
        "4. Securities leg: NCD credited to holder's Clearstream account",
        "5. Settlement confirmed (T+0 or T+1 depending on currency)",
        "6. KoreNet records settlement in Universal Ledger Layer (ULL)",
        "7. Blockchain anchor hash generated and recorded",
    ]
    for s in steps_settle:
        pdf.bullet(s)
    pdf.ln(3)

    pdf.sub_title("7.2 Clearstream Registration Fields")
    pdf.key_value_row("Depository", "Clearstream Banking S.A., Luxembourg")
    pdf.key_value_row("Depository Code", "CEDELULLXXX")
    pdf.key_value_row("Settlement System", "Creation Connect / CASCADE")
    pdf.key_value_row(
        "ISIN Format", "[Country][9 chars][check digit] (e.g., GB0012345678)"
    )
    pdf.key_value_row("Settlement Cycle", "T+0 (EUR, GBP) / T+1 (USD)")
    pdf.key_value_row("Minimum Denomination", "USD/GBP/EUR 1,000,000")
    pdf.ln(3)

    pdf.sub_title("7.3 ISIN Structure")
    pdf.example_box(
        "ISIN Breakdown",
        [
            "ISIN: GB00BDRHNK18",
            "",
            "  GB  = Country Code (United Kingdom)",
            "  00BDRHNK1 = National Securities Identifying Number (NSIN)",
            "  8   = Check Digit (Luhn algorithm)",
            "",
            "KoreNet ISIN Format for NCDs:",
            "  [CC]NCD[ISSUER_CODE][YYMM][SEQ]",
            "  Example: GBNCDMIDL2601A (HSBC UK, Jan 2026, Series A)",
        ],
    )

    # ================================================================ CH 8
    pdf.add_page()
    pdf.section_title("8", "Trading & Secondary Market")

    pdf.sub_title("8.1 Secondary Market Trading")
    pdf.body(
        "NCDs are designed to be freely transferable in the secondary market. Trading occurs "
        "over-the-counter (OTC) between institutional participants. KoreNet provides a digital "
        "transfer mechanism via its vault-to-vault transfer API."
    )

    pdf.sub_title("8.2 Transfer Mechanism")
    pdf.body("NCD transfers on KoreNet use a multi-step process:")
    pdf.bullet("Seller initiates transfer via API or KoreNet portal")
    pdf.bullet("Buyer's vault is validated for settlement eligibility")
    pdf.bullet(
        "DvP settlement: securities move from seller to buyer, cash moves from buyer to seller"
    )
    pdf.bullet("Clearstream updated with new holder information")
    pdf.bullet("Blockchain record updated with transfer hash")
    pdf.bullet("Both parties receive confirmation documentation")
    pdf.ln(3)

    pdf.sub_title("8.3 API Example: Transfer an NCD")
    pdf.example_box(
        "POST /api/ncd/transfer",
        [
            "curl -X POST https://api.korenet.cloud/api/ncd/transfer \\",
            '  -H "Authorization: Bearer <JWT_TOKEN>" \\',
            '  -H "Content-Type: application/json" \\',
            "  -d '{",
            '    "ncdId": "NCD-HSBC-UK-2026-A",',
            '    "isin": "GBNCDMIDL2601A",',
            '    "sellerVaultId": "VAULT-SELLER-001",',
            '    "buyerVaultId": "VAULT-BUYER-002",',
            '    "tradePrice": 101250000000,',
            '    "settlementDate": "2026-02-11",',
            '    "settlementCurrency": "USD"',
            "  }'",
        ],
    )

    # ================================================================ CH 9
    pdf.add_page()
    pdf.section_title("9", "Regulatory & Compliance Framework")

    pdf.sub_title("9.1 Regulatory Authorities")
    regs = [
        ("FCA (UK)", "Financial Conduct Authority - regulates UK-issued NCDs"),
        ("PRA (UK)", "Prudential Regulation Authority - prudential oversight"),
        ("BaFin (DE)", "Bundesanstalt fur Finanzdienstleistungsaufsicht - German NCDs"),
        ("SARB (ZA)", "South African Reserve Bank - ZAR-denominated NCDs"),
        (
            "SEC (US)",
            "Securities and Exchange Commission - USD NCDs (if offered in US)",
        ),
        ("MAS (SG)", "Monetary Authority of Singapore - SGD NCDs"),
        ("FATF", "Financial Action Task Force - AML/CFT standards globally"),
    ]
    for reg, desc in regs:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*KORE_NAVY)
        pdf.cell(30, 6, reg)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*KORE_DARK)
        pdf.cell(0, 6, desc, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.sub_title("9.2 KYC/AML Requirements")
    pdf.body(
        "All NCD issuances and transfers on KoreNet are subject to comprehensive KYC/AML checks:"
    )
    pdf.bullet(
        "Holder identity verified through KoreID (biometric + document verification)"
    )
    pdf.bullet("Source of funds validated and documented")
    pdf.bullet("OFAC/EU/UN sanctions screening performed in real-time")
    pdf.bullet("Politically Exposed Person (PEP) checks completed")
    pdf.bullet("Continuous transaction monitoring via KoreGuard ML engine")
    pdf.bullet(
        "Suspicious Activity Reports (SARs) auto-generated when thresholds triggered"
    )
    pdf.ln(3)

    pdf.sub_title("9.3 Compliance Documentation")
    pdf.body("Every NCD issued through KoreNet generates a compliance pack containing:")
    pdf.bullet("Compliance Certificate (CC-[date]-[uuid])")
    pdf.bullet("AML Screening Report (sanctions, PEP, adverse media)")
    pdf.bullet("KYC Verification Summary (holder entity and beneficial owners)")
    pdf.bullet("Source of Funds Declaration")
    pdf.bullet("Tax Declaration (withholding tax status)")
    pdf.bullet("Regulatory Filing Confirmation (FCA/PRA/SARB as applicable)")

    # ================================================================ CH 10
    pdf.add_page()
    pdf.section_title("10", "Operational Workflows & API Examples")

    pdf.sub_title("10.1 Check NCD Balance / Holdings")
    pdf.example_box(
        "GET /api/ncd/holdings",
        [
            "curl https://api.korenet.cloud/api/ncd/holdings \\",
            '  -H "Authorization: Bearer <JWT_TOKEN>"',
            "",
            "Response:",
            "{",
            '  "holdings": [',
            "    {",
            '      "ncdId": "NCD-HSBC-UK-2026-A",',
            '      "isin": "GBNCDMIDL2601A",',
            '      "issuer": "HSBC UK Bank plc",',
            '      "principal": 100000000000.00,',
            '      "currency": "USD",',
            '      "interestRate": 4.75,',
            '      "maturityDate": "2031-02-10",',
            '      "accruedInterest": 0.00,',
            '      "status": "ACTIVE",',
            '      "clearstreamRef": "CLR-ELITE-001"',
            "    }",
            "  ]",
            "}",
        ],
    )
    pdf.ln(3)

    pdf.sub_title("10.2 Exercise Call Right (Callable NCD)")
    pdf.example_box(
        "POST /api/ncd/call",
        [
            "curl -X POST https://api.korenet.cloud/api/ncd/call \\",
            '  -H "Authorization: Bearer <JWT_TOKEN>" \\',
            '  -H "x-lick-sig: <HMAC_SIGNATURE>" \\',
            '  -H "x-lick-ts: <TIMESTAMP>" \\',
            '  -H "Content-Type: application/json" \\',
            "  -d '{",
            '    "ncdId": "NCD-CALLABLE-001",',
            '    "isin": "GBNCDMIDL2601B",',
            '    "callAmount": 500000000,',
            '    "settlementAccount": "GB82WEST12345698765432",',
            '    "settlementBIC": "MIDLGB2L"',
            "  }'",
            "",
            "Note: LICK signature required for call operations (high-value).",
        ],
    )
    pdf.ln(3)

    pdf.sub_title("10.3 Generate NCD Certificate PDF")
    pdf.example_box(
        "POST /api/ncd/certificate/pdf",
        [
            "curl -X POST https://api.korenet.cloud/api/ncd/certificate/pdf \\",
            '  -H "Authorization: Bearer <JWT_TOKEN>" \\',
            '  -d \'{"ncdId": "NCD-HSBC-UK-2026-A"}\' \\',
            "  -o ncd_certificate.pdf",
        ],
    )
    pdf.ln(3)

    pdf.sub_title("10.4 Coupon Payment Schedule")
    pdf.example_box(
        "GET /api/ncd/{ncdId}/coupon-schedule",
        [
            "curl https://api.korenet.cloud/api/ncd/NCD-HSBC-UK-2026-A/coupon-schedule \\",
            '  -H "Authorization: Bearer <JWT_TOKEN>"',
            "",
            "Response:",
            "{",
            '  "schedule": [',
            '    {"date": "2026-08-10", "amount": 2375000000, "status": "UPCOMING"},',
            '    {"date": "2027-02-10", "amount": 2375000000, "status": "UPCOMING"},',
            '    {"date": "2027-08-10", "amount": 2375000000, "status": "UPCOMING"},',
            "    ...",
            "  ]",
            "}",
        ],
    )

    # ================================================================ CH 11
    pdf.add_page()
    pdf.section_title("11", "Risk Management")

    pdf.sub_title("11.1 Credit Risk")
    pdf.body(
        "NCDs are unsecured obligations of the issuer. The primary risk is that the issuing bank "
        "defaults on its obligation to repay principal and interest. Mitigation strategies include:"
    )
    pdf.bullet("Invest only in NCDs from investment-grade rated banks (BBB- or above)")
    pdf.bullet("Diversify across multiple issuers and jurisdictions")
    pdf.bullet("Monitor issuer credit ratings via continuous surveillance")
    pdf.bullet("Use credit default swaps (CDS) as hedging instruments")
    pdf.ln(3)

    pdf.sub_title("11.2 Interest Rate Risk")
    pdf.body(
        "Fixed-rate NCDs are subject to interest rate risk. If market rates rise, the value of "
        "existing fixed-rate NCDs declines. Floating-rate NCDs mitigate this risk through "
        "periodic rate resets."
    )

    pdf.sub_title("11.3 Liquidity Risk")
    pdf.body(
        "While NCDs are negotiable, secondary market liquidity can vary. Large-denomination "
        "NCDs from major banks (HSBC, Barclays, JPMorgan) tend to have better liquidity than "
        "smaller issuances."
    )

    pdf.sub_title("11.4 Operational Risk")
    pdf.body(
        "Settlement failures, documentation errors, and system outages pose operational risks. "
        "KoreNet mitigates these through:"
    )
    pdf.bullet("Automated DvP settlement with real-time confirmation")
    pdf.bullet("Blockchain anchoring for immutable audit trails")
    pdf.bullet("Multi-signature validation for high-value operations")
    pdf.bullet("KoreDoctor automated system health monitoring and treatment protocols")
    pdf.bullet("Redundant infrastructure across Azure availability zones")

    pdf.sub_title("11.5 FX Risk")
    pdf.body(
        "Multi-currency NCDs and cross-border holdings expose investors to foreign exchange risk. "
        "Hedging strategies include FX forwards, options, and natural hedging through "
        "matching currency liabilities."
    )

    # ================================================================ CH 12
    pdf.add_page()
    pdf.section_title("12", "Practical Case Studies")

    pdf.sub_title("Case Study 1: HSBC UK 100B USD NCD for Elite Vault")
    pdf.body(
        "Kore Collective required a 100 billion USD vault capitalisation instrument at HSBC UK. "
        "A fixed-rate NCD was issued with the following parameters:"
    )
    pdf.key_value_row("Issuer", "HSBC UK Bank plc (MIDLGB2L)")
    pdf.key_value_row("Principal", "USD 100,000,000,000.00", bold_val=True)
    pdf.key_value_row("Rate", "4.75% per annum (fixed)")
    pdf.key_value_row("Term", "5 years")
    pdf.key_value_row("Settlement", "T+0 via SWIFT/CHAPS")
    pdf.key_value_row("Clearstream", "Registered, ISIN assigned")
    pdf.key_value_row("Blockchain", "Anchored to Ethereum mainnet")
    pdf.body(
        "The NCD was issued through KoreNet's orchestration pipeline, settled same-day, and "
        "the Elite vault was credited with the full principal amount. Compliance documentation "
        "including AML screening, KYC verification, and regulatory filings were auto-generated."
    )
    pdf.ln(3)

    pdf.sub_title("Case Study 2: Barclays 10B GBP 5-Year NCD")
    pdf.body(
        "A 10 billion GBP NCD was issued by Barclays Bank plc with a 5% fixed coupon. "
        "Key outcomes:"
    )
    pdf.bullet("ISIN registered with Clearstream (ZANCDBAR2501A)")
    pdf.bullet("Semi-annual coupon payments of GBP 250,000,000")
    pdf.bullet("Total interest over 5 years: GBP 2,500,000,000")
    pdf.bullet("Maturity value: GBP 12,500,000,000")
    pdf.bullet("Holder: Kore Collective Pty Ltd (Reg: 2020/118214/07)")
    pdf.ln(3)

    pdf.sub_title("Case Study 3: ABSA 500M ZAR NCD (JIBAR-linked)")
    pdf.body(
        "ABSA Bank Limited issued a 500 million ZAR floating-rate NCD linked to JIBAR + 125bps. "
        "This instrument was used for South African treasury operations and SARB compliance."
    )
    pdf.key_value_row("Rate", "JIBAR + 125bps (8.25% at issuance)")
    pdf.key_value_row("Payment", "Quarterly in arrears")
    pdf.key_value_row("Day Count", "Actual/365 (Fixed)")
    pdf.key_value_row("Governing Law", "Republic of South Africa")
    pdf.key_value_row("Regulator", "South African Reserve Bank (SARB)")

    # ================================================================ CH 13
    pdf.add_page()
    pdf.section_title("13", "Glossary")

    glossary = [
        (
            "NCD",
            "Negotiable Certificate of Deposit - a transferable fixed-term deposit instrument.",
        ),
        (
            "ISIN",
            "International Securities Identification Number - a 12-character alphanumeric code uniquely identifying a security.",
        ),
        (
            "Clearstream",
            "An international central securities depository (ICSD) based in Luxembourg.",
        ),
        (
            "Euroclear",
            "An international central securities depository based in Brussels.",
        ),
        (
            "SWIFT",
            "Society for Worldwide Interbank Financial Telecommunication - global messaging network for financial transactions.",
        ),
        (
            "CHAPS",
            "Clearing House Automated Payment System - UK same-day sterling payment system.",
        ),
        ("FPS", "Faster Payments Service - UK near-instant payment system."),
        (
            "DvP",
            "Delivery versus Payment - simultaneous exchange of securities and cash.",
        ),
        ("Pari Passu", "Equal ranking with other obligations of the same class."),
        ("Coupon", "The periodic interest payment on a fixed-income instrument."),
        (
            "Day Count Convention",
            "Method for calculating accrued interest (e.g., Actual/365, 30/360).",
        ),
        (
            "Bearer Form",
            "Securities owned by whoever physically holds the certificate.",
        ),
        ("SOFR", "Secured Overnight Financing Rate - USD benchmark rate."),
        ("SONIA", "Sterling Overnight Index Average - GBP benchmark rate."),
        ("JIBAR", "Johannesburg Interbank Average Rate - ZAR benchmark rate."),
        ("EURIBOR", "Euro Interbank Offered Rate - EUR benchmark rate."),
        (
            "LICK",
            "KoreNet's proprietary HMAC-based authentication system (17 variants).",
        ),
        (
            "ULL",
            "Universal Ledger Layer - KoreNet's real-time visibility and compliance broadcasting system.",
        ),
        (
            "KoreID",
            "KoreNet's identity management system (biometric + hardware authentication).",
        ),
        (
            "APO State",
            "Asset Processing Order state: VISIBLE > DEPENDABLE > AVAILABLE > SPENDABLE.",
        ),
        ("MT103", "SWIFT message type for single customer credit transfers."),
        (
            "PACS.008",
            "ISO 20022 message for customer credit transfers (successor to MT103).",
        ),
        (
            "UETR",
            "Unique End-to-End Transaction Reference - SWIFT gpi tracking identifier.",
        ),
        (
            "Blockchain Anchor",
            "SHA-256 hash of document/transaction recorded on a public blockchain.",
        ),
        (
            "Call Right",
            "The holder's right to demand immediate repayment of an NCD before maturity.",
        ),
        ("Spread", "The margin above a benchmark rate (e.g., JIBAR + 125bps)."),
        ("Basis Point (bp)", "One hundredth of one percent (0.01%)."),
    ]
    for term, defn in glossary:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*KORE_NAVY)
        pdf.cell(45, 6, term)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*KORE_DARK)
        pdf.multi_cell(0, 5, defn)
        pdf.ln(1)

    # ================================================================ BACK COVER
    pdf.add_page()
    pdf.set_fill_color(*KORE_NAVY)
    pdf.rect(0, 0, 210, 297, "F")

    pdf.set_fill_color(*KORE_GOLD)
    pdf.rect(0, 120, 210, 2, "F")

    pdf.set_xy(0, 80)
    pdf.set_font("Helvetica", "B", 24)
    pdf.set_text_color(*KORE_WHITE)
    pdf.cell(210, 14, "KORE NATION", 0, 1, "C")
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(210, 10, "NCD Handbook v7.7.7", 0, 1, "C")

    pdf.set_xy(0, 140)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(180, 180, 190)
    pdf.cell(210, 7, "Kore Collective Pty Ltd", 0, 1, "C")
    pdf.cell(210, 7, "Registration No: 2020/118214/07", 0, 1, "C")
    pdf.cell(210, 7, "Kore Society Sovereign DAO Cooperative", 0, 1, "C")
    pdf.ln(6)
    pdf.cell(210, 7, "acbops@korenet.cloud  |  https://korenet.cloud", 0, 1, "C")

    pdf.set_xy(0, 220)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(120, 120, 130)
    pdf.multi_cell(
        210,
        5,
        "This document is confidential and proprietary to Kore Collective Pty Ltd. "
        "It is provided for informational and operational purposes only and does not constitute "
        "financial advice. All NCD issuances are subject to applicable regulatory requirements.\n\n"
        "Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii",
        align="C",
    )

    # ================================================================ SAVE
    out_path = os.path.join(OUTPUT_DIR, "KORE_NATION_NCD_HANDBOOK.pdf")
    pdf.output(out_path)
    print(f"NCD Handbook generated: {out_path}")
    print(f"Total pages: {pdf.page_no()}")
    return out_path


if __name__ == "__main__":
    build_handbook()
