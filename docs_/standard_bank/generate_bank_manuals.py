#!/usr/bin/env python3
"""
KoreNet multi-bank Integration, Operations & Technicians Manual generator.

Data-driven: for banks with a committed profile under config/banks/<slug>.yaml the
manual is sourced directly from that YAML. For banks that are currently held as
correspondent / edge-only records (Uganda banks, Access, Bidvest, RMB) an embedded
PROVISIONING profile is used and the document is clearly marked as a provisioning
template rather than a committed bank profile.

Produces one branded PDF per bank into docs/bank_manuals/.
"""

import os

import yaml
import json
from datetime import datetime, timezone

from fpdf import FPDF

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BANKS_DIR = os.path.join(REPO_ROOT, "config", "banks")
EDGE_DIR = os.path.join(REPO_ROOT, "config", "edge-routing")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_manuals")

KORE_NAVY = (0, 21, 63)
KORE_GOLD = (196, 164, 105)
KORE_DARK = (30, 30, 30)
KORE_GRAY = (100, 100, 100)
KORE_LIGHT_BG = (245, 245, 250)
KORE_WHITE = (255, 255, 255)
KORE_ACCENT = (0, 82, 136)

VERSION = "v7.7.7"


def hex_to_rgb(h, default=(0, 51, 160)):
    if not h:
        return default
    h = h.lstrip("#")
    if len(h) != 6:
        return default
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return default


# ----------------------------------------------------------------------- profiles
# Embedded PROVISIONING profiles for banks without a committed config/banks YAML.
# Sourced from config/accounts/correspondents (Uganda) and config/edge-routing
# (Bidvest, RMB). Marked as provisioning templates in the document.

UG_BASE = {
    "jurisdiction": {
        "country": "UG", "regulator": "Bank of Uganda (BOU)", "region": "AFRICA",
        "timezone": "Africa/Kampala",
        "complianceFrameworks": ["FATF", "Basel III", "AML Act 2013 (UG)", "FIA 2004"],
    },
    "ledgerModel": {
        "type": "CORRESPONDENT", "accountingStandard": "IFRS", "baseCurrency": "UGX",
        "supportedCurrencies": ["UGX", "USD", "EUR", "GBP", "KES", "TZS"],
        "reconciliationMode": "REAL_TIME",
        "ledgerSyncTargets": ["ULL", "UBL", "CoreLedger", "KoreLedger", "TreasuryLedger"],
    },
    "debitSource": {"minimumBalance": 0, "overdraftLimit": 0},
    "creditGLGuidance": {"postingRules": [
        {"transactionType": "SWIFT_INCOMING", "glCode": "GL-CR-SWIFT",
         "requiresApproval": True, "approvalThreshold": 5000000},
        {"transactionType": "RTGS_INCOMING (UNISS)", "glCode": "GL-CR-RTGS",
         "requiresApproval": True, "approvalThreshold": 2500000},
        {"transactionType": "EFT_INCOMING (UGACH)", "glCode": "GL-CR-EFT",
         "requiresApproval": False, "approvalThreshold": 0},
    ]},
    "prohibitedRoutes": {
        "blockedCountries": ["KP", "IR", "SY", "CU", "VE", "BY", "RU"],
        "blockedTransactionTypes": ["CRYPTO_DIRECT"],
        "sanctionsLists": ["OFAC_SDN", "UN_CONSOLIDATED", "EU_SANCTIONS", "UK_SANCTIONS"],
        "highRiskJurisdictions": ["AF", "MM", "YE", "LY", "SO", "SS", "CF"],
    },
    "postingSLA": {
        "domesticPayments": {"standardSLA": "PT2H", "expressSLA": "PT30M", "cutoffTime": "16:00"},
        "internationalPayments": {"standardSLA": "P1D", "expressSLA": "PT4H", "cutoffTime": "13:00"},
        "settlementWindows": [
            {"name": "BOU_UNISS_RTGS", "startTime": "08:00", "endTime": "16:30",
             "daysOfWeek": [1, 2, 3, 4, 5]},
            {"name": "UGACH_EFT", "startTime": "08:00", "endTime": "15:00",
             "daysOfWeek": [1, 2, 3, 4, 5]},
            {"name": "EAC_CORRESPONDENT", "startTime": "08:00", "endTime": "16:00",
             "daysOfWeek": [1, 2, 3, 4, 5]},
        ],
    },
    "sentinelThresholds": {
        "transactionLimits": {"singleTransaction": 5000000000, "dailyAggregate": 20000000000,
                              "weeklyAggregate": 80000000000, "monthlyAggregate": 300000000000},
        "alertThresholds": {"tier1": 50000000, "tier2": 250000000, "tier3": 1000000000,
                            "tier4": 5000000000},
        "velocityLimits": {"maxTransactionsPerHour": 100, "maxTransactionsPerDay": 500,
                           "maxUniqueRecipients": 50},
        "krptTriggers": ["AMOUNT_EXCEEDS_TIER4", "VELOCITY_BREACH", "NEW_BENEFICIARY_HIGH_VALUE",
                         "CROSS_BORDER_HIGH_VALUE", "SANCTIONS_NEAR_MATCH"],
    },
    "paymentRails": [
        {"type": "RTGS (UNISS)", "enabled": True, "maxAmount": 999999999999,
         "fees": {"fixed": 0, "percentage": 0}},
        {"type": "EFT (UGACH)", "enabled": True, "maxAmount": 100000000,
         "fees": {"fixed": 0, "percentage": 0}},
        {"type": "SWIFT", "enabled": True, "maxAmount": 999999999999,
         "fees": {"fixed": 0, "percentage": 0}},
    ],
    "integration": {"apiEndpoint": "https://api.korenet.cloud", "vaultType": "INSTITUTIONAL",
                    "complianceLevel": "TIER_1_INSTITUTIONAL", "multiSigThreshold": 2,
                    "lickVariant": "sovereign"},
}

ZA_BASE = {
    "jurisdiction": {
        "country": "ZA", "regulator": "SARB", "region": "AFRICA",
        "timezone": "Africa/Johannesburg",
        "complianceFrameworks": ["FATF", "Basel III", "FICA", "POPIA", "NCA"],
    },
    "ledgerModel": {
        "type": "NOSTRO_VOSTRO", "accountingStandard": "IFRS", "baseCurrency": "ZAR",
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"],
        "reconciliationMode": "REAL_TIME",
        "ledgerSyncTargets": ["ULL", "UBL", "CoreLedger", "KoreLedger", "TreasuryLedger"],
    },
    "debitSource": {"minimumBalance": 10000, "overdraftLimit": 50000000},
    "creditGLGuidance": {"postingRules": [
        {"transactionType": "SWIFT_INCOMING", "glCode": "GL-CR-SWIFT",
         "requiresApproval": True, "approvalThreshold": 10000000},
        {"transactionType": "RTGS_INCOMING", "glCode": "GL-CR-RTGS",
         "requiresApproval": True, "approvalThreshold": 5000000},
        {"transactionType": "EFT_INCOMING", "glCode": "GL-CR-EFT",
         "requiresApproval": False, "approvalThreshold": 0},
    ]},
    "prohibitedRoutes": {
        "blockedCountries": ["KP", "IR", "SY", "CU", "VE", "BY", "RU"],
        "blockedTransactionTypes": ["CRYPTO_DIRECT"],
        "sanctionsLists": ["OFAC_SDN", "UN_CONSOLIDATED", "EU_SANCTIONS", "SARB_SANCTIONS",
                           "UK_SANCTIONS"],
        "highRiskJurisdictions": ["AF", "MM", "YE", "LY", "SO", "SS"],
    },
    "postingSLA": {
        "domesticPayments": {"standardSLA": "PT2H", "expressSLA": "PT30M", "cutoffTime": "16:30"},
        "internationalPayments": {"standardSLA": "P1D", "expressSLA": "PT4H", "cutoffTime": "14:30"},
        "settlementWindows": [
            {"name": "SARB_SAMOS", "startTime": "07:00", "endTime": "17:00",
             "daysOfWeek": [1, 2, 3, 4, 5]},
            {"name": "REAL_TIME_CLEARING", "startTime": "00:00", "endTime": "23:59",
             "daysOfWeek": [1, 2, 3, 4, 5, 6, 7]},
        ],
    },
    "sentinelThresholds": {
        "transactionLimits": {"singleTransaction": 500000000, "dailyAggregate": 2000000000,
                              "weeklyAggregate": 10000000000, "monthlyAggregate": 40000000000},
        "alertThresholds": {"tier1": 1000000, "tier2": 10000000, "tier3": 50000000,
                            "tier4": 150000000},
        "velocityLimits": {"maxTransactionsPerHour": 100, "maxTransactionsPerDay": 500,
                           "maxUniqueRecipients": 50},
        "krptTriggers": ["AMOUNT_EXCEEDS_TIER4", "VELOCITY_BREACH", "NEW_BENEFICIARY_HIGH_VALUE",
                         "CROSS_BORDER_HIGH_VALUE", "SANCTIONS_NEAR_MATCH"],
    },
    "paymentRails": [
        {"type": "REAL_TIME (RTC)", "enabled": True, "maxAmount": 5000000,
         "fees": {"fixed": 0, "percentage": 0}},
        {"type": "EFT", "enabled": True, "maxAmount": 50000000,
         "fees": {"fixed": 15, "percentage": 0}},
        {"type": "RTGS", "enabled": True, "maxAmount": 999999999999,
         "fees": {"fixed": 500, "percentage": 0.001}},
        {"type": "SWIFT", "enabled": True, "maxAmount": 999999999999,
         "fees": {"fixed": 350, "percentage": 0.0015}},
    ],
    "integration": {"apiEndpoint": "https://api.korenet.cloud", "vaultType": "INSTITUTIONAL",
                    "complianceLevel": "TIER_1_INSTITUTIONAL", "multiSigThreshold": 2,
                    "lickVariant": "sovereign"},
}


def merge(base, override):
    out = {k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in base.items()}
    out.update(override)
    return out


def ug_profile(code, name, brand):
    return merge(UG_BASE, {"bankCode": code, "bankName": name, "swiftCode": code,
                           "_brand": brand, "_source": "PROVISIONING (correspondent record)"})


def za_profile(code, name, swift, brand):
    return merge(ZA_BASE, {"bankCode": code, "bankName": name, "swiftCode": swift,
                           "_brand": brand, "_source": "PROVISIONING (edge-routing record)"})


NL_CB_BASE = {
    "jurisdiction": {
        "country": "NL", "regulator": "ECB / Eurosystem (DNB)", "region": "EMEA",
        "timezone": "Europe/Amsterdam",
        "complianceFrameworks": ["FATF", "Basel III", "GDPR", "MiFID II", "PSD2", "AML5D", "WWFT"],
    },
    "ledgerModel": {
        "type": "CENTRAL_BANK_RTGS", "accountingStandard": "ESA2010 / IFRS", "baseCurrency": "EUR",
        "supportedCurrencies": ["EUR", "USD", "GBP", "CHF"],
        "reconciliationMode": "REAL_TIME",
        "ledgerSyncTargets": ["ULL", "UBL", "CoreLedger", "KoreLedger", "TreasuryLedger",
                              "ComplianceLedger"],
    },
    "debitSource": {"minimumBalance": 0, "overdraftLimit": 0},
    "creditGLGuidance": {"postingRules": [
        {"transactionType": "TARGET2_INCOMING", "glCode": "GL-DNB-CR-T2",
         "requiresApproval": True, "approvalThreshold": 50000000},
        {"transactionType": "SWIFT_INCOMING", "glCode": "GL-DNB-CR-SWIFT",
         "requiresApproval": True, "approvalThreshold": 25000000},
        {"transactionType": "SEPA_INCOMING", "glCode": "GL-DNB-CR-SEPA",
         "requiresApproval": False, "approvalThreshold": 0},
    ]},
    "prohibitedRoutes": {
        "blockedCountries": ["KP", "IR", "SY", "CU", "VE", "BY", "RU", "MM"],
        "blockedTransactionTypes": ["CRYPTO_DIRECT", "UNREGULATED_EXCHANGE"],
        "sanctionsLists": ["OFAC_SDN", "UN_CONSOLIDATED", "EU_SANCTIONS", "UK_SANCTIONS",
                           "NL_SANCTIONS"],
        "highRiskJurisdictions": ["AF", "YE", "LY", "SO", "SS", "CF"],
    },
    "postingSLA": {
        "domesticPayments": {"standardSLA": "PT1H", "expressSLA": "PT15M", "cutoffTime": "17:00"},
        "internationalPayments": {"standardSLA": "P1D", "expressSLA": "PT4H", "cutoffTime": "15:00"},
        "settlementWindows": [
            {"name": "TARGET2 (T2 RTGS)", "startTime": "07:00", "endTime": "18:00",
             "daysOfWeek": [1, 2, 3, 4, 5]},
            {"name": "TIPS (instant)", "startTime": "00:00", "endTime": "23:59",
             "daysOfWeek": [1, 2, 3, 4, 5, 6, 7]},
            {"name": "SWIFT_GPI", "startTime": "06:00", "endTime": "20:00",
             "daysOfWeek": [1, 2, 3, 4, 5]},
        ],
    },
    "sentinelThresholds": {
        "transactionLimits": {"singleTransaction": 5000000000, "dailyAggregate": 25000000000,
                              "weeklyAggregate": 100000000000, "monthlyAggregate": 400000000000},
        "alertThresholds": {"tier1": 5000000, "tier2": 50000000, "tier3": 250000000,
                            "tier4": 1000000000},
        "velocityLimits": {"maxTransactionsPerHour": 200, "maxTransactionsPerDay": 1000,
                           "maxUniqueRecipients": 100},
        "krptTriggers": ["AMOUNT_EXCEEDS_TIER4", "VELOCITY_BREACH", "CROSS_BORDER_HIGH_VALUE",
                         "SANCTIONS_NEAR_MATCH", "PEP_TRANSACTION"],
    },
    "paymentRails": [
        {"type": "TARGET2 (RTGS)", "enabled": True, "maxAmount": 999999999999,
         "fees": {"fixed": 0, "percentage": 0}},
        {"type": "SEPA / TIPS", "enabled": True, "maxAmount": 100000000,
         "fees": {"fixed": 0, "percentage": 0}},
        {"type": "SWIFT", "enabled": True, "maxAmount": 999999999999,
         "fees": {"fixed": 0, "percentage": 0}},
    ],
    "integration": {"apiEndpoint": "https://api.korenet.cloud", "vaultType": "CENTRAL_BANK",
                    "complianceLevel": "TIER_1_INSTITUTIONAL", "multiSigThreshold": 3,
                    "lickVariant": "sovereign"},
}


FALLBACK = {
    # Uganda
    "absa-uganda": ug_profile("BARCUGKX", "Absa Bank Uganda Limited", (220, 0, 50)),
    "citibank-uganda": ug_profile("CITIUGKA", "Citibank Uganda Limited (CBNA)", (0, 70, 173)),
    "centenary-uganda": ug_profile("CERBUGKA", "Centenary Rural Development Bank Limited", (0, 110, 70)),
    "stanbic-uganda": ug_profile("SBICUGKX", "Stanbic Bank Uganda Limited", (0, 51, 160)),
    "bank-of-uganda": ug_profile("UGBAUGKA", "Bank of Uganda (Central Bank)", (10, 30, 90)),
    # South Africa (edge-only / no committed profile yet)
    "access": za_profile("ACCESS", "Access Bank South Africa Limited", "GROBZAJJ", (224, 30, 38)),
    "bidvest": za_profile("BIDVEST", "Bidvest Bank Limited", "BIDBZAJJ", (0, 40, 95)),
    "rmb": za_profile("RMB", "Rand Merchant Bank (FirstRand Bank Ltd)", "FIRNZAJJ", (0, 33, 71)),
    # Netherlands central bank
    "de-nederlandsche-bank": merge(NL_CB_BASE, {
        "bankCode": "DNB", "bankName": "De Nederlandsche Bank N.V.", "swiftCode": "FLORNL2A",
        "_brand": (0, 40, 85), "_source": "PROVISIONING (central-bank template)"}),
}

# Display registry: (slug, display_name, yaml_or_fallback)
REGISTRY = [
    # Uganda
    ("absa-uganda", "Absa Bank Uganda"),
    ("citibank-uganda", "Citibank Uganda (CBNA)"),
    ("centenary-uganda", "Centenary Bank Uganda"),
    ("stanbic-uganda", "Stanbic Bank Uganda"),
    ("bank-of-uganda", "Bank of Uganda"),
    # South Africa + others
    ("absa", "Absa Bank"),
    ("investec", "Investec Bank"),
    ("fnb", "First National Bank (FNB)"),
    ("access", "Access Bank SA"),
    ("nedbank", "Nedbank"),
    ("bidvest", "Bidvest Bank"),
    ("capitec", "Capitec Bank"),
    ("rmb", "Rand Merchant Bank (RMB)"),
]

# slug -> (edge host, nginx conf filename)
EDGE = {
    "absa": ("absa.edge.korenet.cloud", "nginx-edge-absa-sa.conf"),
    "investec": ("investec.edge.korenet.cloud", "nginx-edge-investec-sa.conf"),
    "fnb": ("fnb.edge.korenet.cloud", "nginx-edge-fnb-sa.conf"),
    "nedbank": ("nedbank.edge.korenet.cloud", "nginx-edge-nedbank-sa.conf"),
    "capitec": ("capitec.edge.korenet.cloud", "nginx-edge-capitec-sa.conf"),
    "bidvest": ("bidvest.edge.korenet.cloud", "nginx-edge-bidvest-sa.conf"),
    "rmb": ("rmb.edge.korenet.cloud", "nginx-edge-rmb-sa.conf"),
    "abn-amro": ("abn-amro.edge.korenet.cloud", "nginx-edge-abn-amro-emea.conf"),
    "ing": ("ing.edge.korenet.cloud", "nginx-edge-ing-emea.conf"),
    "rabobank": ("rabobank.edge.korenet.cloud", "nginx-edge-rabobank-emea.conf"),
}


def load_profile(slug):
    path = os.path.join(BANKS_DIR, f"{slug}.yaml")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            prof = yaml.safe_load(f)
        prof["_source"] = f"COMMITTED CONFIG (config/banks/{slug}.yaml)"
        bg = (prof.get("artefactWording") or {}).get("brandingGuidelines") or {}
        prof["_brand"] = hex_to_rgb(bg.get("primaryColor"))
        return prof
    return FALLBACK[slug]


# ----------------------------------------------------------------------- renderer
class Manual(FPDF):
    def __init__(self, brand):
        super().__init__()
        self.brand = brand
        self.set_auto_page_break(auto=True, margin=20)
        self.alias_nb_pages()

    def header(self):
        if self.page_no() == 1:
            return
        self.set_fill_color(*KORE_NAVY)
        self.rect(0, 0, 210, 18, "F")
        self.set_fill_color(*self.brand)
        self.rect(0, 16, 210, 2, "F")
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*KORE_WHITE)
        self.set_xy(10, 5)
        self.cell(130, 8, f"KORENET INTEGRATION & OPS MANUAL  {VERSION}", 0, 0, "L")
        self.cell(60, 8, "CONFIDENTIAL", 0, 0, "R")
        self.ln(16)

    def footer(self):
        self.set_y(-16)
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.4)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(1.5)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(*KORE_GRAY)
        self.cell(95, 5, "Kore Collective Pty Ltd  |  Reg: 2020/118214/07", 0, 0, "L")
        self.cell(95, 5, f"Page {self.page_no()}/{{nb}}", 0, 0, "R")

    def part_divider(self, letter, title, subtitle):
        self.add_page()
        self.set_fill_color(*KORE_NAVY)
        self.rect(0, 70, 210, 70, "F")
        self.set_fill_color(*self.brand)
        self.rect(0, 70, 210, 3, "F")
        self.set_xy(0, 86)
        self.set_font("Helvetica", "B", 38)
        self.set_text_color(*KORE_GOLD)
        self.cell(0, 18, f"PART {letter}", 0, 1, "C")
        self.set_font("Helvetica", "B", 20)
        self.set_text_color(*KORE_WHITE)
        self.cell(0, 12, title, 0, 1, "C")
        self.set_xy(0, 124)
        self.set_font("Helvetica", "", 11)
        self.set_text_color(*KORE_GOLD)
        self.cell(0, 8, subtitle, 0, 1, "C")

    def section_title(self, num, title):
        if self.get_y() > 240:
            self.add_page()
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(*KORE_NAVY)
        self.cell(0, 10, f"{num}  {title}", 0, 1, "L")
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.7)
        self.line(10, self.get_y(), 125, self.get_y())
        self.ln(4)

    def body(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*KORE_DARK)
        self.multi_cell(0, 5.3, text)
        self.ln(2)

    def bullet(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*KORE_DARK)
        x = self.get_x()
        self.cell(6, 5.2, chr(149))
        self.multi_cell(0, 5.2, text)
        self.set_x(x)

    def info_box(self, title, text, color=None):
        color = color or self.brand
        self.ln(1)
        lines = max(1, int(len(text) / 92) + text.count("\n") + 1)
        h = 11 + lines * 4.7
        if self.get_y() + h > 272:
            self.add_page()
        y = self.get_y()
        self.set_fill_color(*KORE_LIGHT_BG)
        self.rect(10, y, 190, h, "F")
        self.set_fill_color(*color)
        self.rect(10, y, 2.5, h, "F")
        self.set_xy(15, y + 3)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*color)
        self.cell(0, 5, title, 0, 1)
        self.set_x(15)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*KORE_DARK)
        self.multi_cell(180, 4.7, text)
        self.set_y(y + h + 3)

    def code_box(self, title, lines):
        n = len(lines)
        h = 10 + n * 4.6
        if self.get_y() + h > 272:
            self.add_page()
        y = self.get_y()
        self.set_fill_color(245, 246, 250)
        self.set_draw_color(*self.brand)
        self.set_line_width(0.3)
        self.rect(12, y, 186, h, "DF")
        self.set_xy(16, y + 3)
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(*self.brand)
        self.cell(0, 5, title, 0, 1)
        self.set_font("Courier", "", 8)
        self.set_text_color(*KORE_DARK)
        for ln in lines:
            self.set_x(16)
            self.cell(0, 4.6, ln[:98], 0, 1)
        self.set_y(y + h + 3)

    def table(self, headers, rows, widths):
        if self.get_y() + 10 + len(rows) * 6 > 278:
            self.add_page()
        self._thead(headers, widths)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(*KORE_DARK)
        fill = False
        for row in rows:
            if self.get_y() > 272:
                self.add_page()
                self._thead(headers, widths)
                self.set_font("Helvetica", "", 8.5)
                self.set_text_color(*KORE_DARK)
            self.set_fill_color(*(KORE_LIGHT_BG if fill else KORE_WHITE))
            for cell, w in zip(row, widths):
                self.cell(w, 6, str(cell), 1, 0, "L", True)
            self.ln()
            fill = not fill
        self.ln(3)

    def _thead(self, headers, widths):
        self.set_font("Helvetica", "B", 8.5)
        self.set_fill_color(*KORE_NAVY)
        self.set_text_color(*KORE_WHITE)
        for h, w in zip(headers, widths):
            self.cell(w, 7, h, 1, 0, "C", True)
        self.ln()


def fmt(n):
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return str(n)


def build_manual(slug, display, prof):
    brand = prof.get("_brand", (0, 51, 160))
    pdf = Manual(brand)
    j = prof.get("jurisdiction", {})
    lm = prof.get("ledgerModel", {})
    sla = prof.get("postingSLA", {})
    st = prof.get("sentinelThresholds", {})
    name = prof.get("bankName", display)
    swift = prof.get("swiftCode", "-")
    ccy = lm.get("baseCurrency", "-")
    is_committed = prof.get("_source", "").startswith("COMMITTED")
    edge_info = EDGE.get(slug)
    edge = edge_info[0] if edge_info else None
    edge_conf = edge_info[1] if edge_info else None
    country = j.get("country", "")
    win_names = [w.get("name", "") for w in sla.get("settlementWindows", []) if w.get("name")]

    # ---- cover
    pdf.add_page()
    pdf.set_fill_color(*KORE_NAVY)
    pdf.rect(0, 0, 210, 297, "F")
    pdf.set_fill_color(*brand)
    pdf.rect(0, 74, 210, 4, "F")
    pdf.rect(0, 150, 210, 4, "F")
    pdf.set_xy(0, 32)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(0, 8, "KORE NATION  -  SOVEREIGN SETTLEMENT STACK", 0, 1, "C")
    pdf.set_xy(0, 90)
    pdf.set_font("Helvetica", "B", 26)
    pdf.set_text_color(*KORE_WHITE)
    pdf.multi_cell(0, 12, name.upper(), 0, "C")
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(0, 10, "Integration, Operations & Technicians Manual", 0, 1, "C")
    pdf.set_xy(0, 162)
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(*KORE_WHITE)
    pdf.cell(0, 8, f"SWIFT / BIC: {swift}    Base Currency: {ccy}", 0, 1, "C")
    pdf.cell(0, 8, f"Jurisdiction: {j.get('country','-')}  -  Regulator: {j.get('regulator','-')}", 0, 1, "C")
    pdf.set_xy(0, 244)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(0, 6, f"Version {VERSION}    Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", 0, 1, "C")
    pdf.set_text_color(200, 200, 210)
    pdf.cell(0, 6, f"Data source: {prof.get('_source','-')}", 0, 1, "C")
    pdf.cell(0, 6, "CLASSIFICATION: CONFIDENTIAL - TIER 1 INSTITUTIONAL", 0, 1, "C")

    if not is_committed:
        pdf.add_page()
        pdf.info_box(
            "Provisioning Template Notice",
            f"{name} is currently held in KoreNet as a {'correspondent' if j.get('country')=='UG' else 'edge-routing'} "
            "record and does not yet have a committed config/banks/<slug>.yaml profile. The values in "
            "this manual are PROVISIONING DEFAULTS for onboarding and must be confirmed against the "
            "bank's live operating parameters before production use. They are not an attestation of "
            "agreed terms.",
            color=(176, 96, 0),
        )

    # ============================================================= PART A
    pdf.part_divider("A", "Integration Architecture", "Identity  -  Routing  -  Rails  -  Ledger Sync")
    pdf.add_page()
    pdf.section_title("A1", "Bank Profile & Identity")
    pdf.table(["Attribute", "Value"], [
        ["Bank Code", prof.get("bankCode", "-")],
        ["Legal Name", name],
        ["SWIFT / BIC", swift],
        ["Jurisdiction / Regulator", f"{j.get('country','-')} / {j.get('regulator','-')}"],
        ["Region / Timezone", f"{j.get('region','-')} / {j.get('timezone','-')}"],
        ["Base Currency", ccy],
        ["Ledger Model", f"{lm.get('type','-')} ({lm.get('accountingStandard','-')})"],
        ["Reconciliation Mode", lm.get("reconciliationMode", "-")],
        ["Compliance Tier", (prof.get("integration") or {}).get("complianceLevel", "-")],
        ["LICK Variant", (prof.get("integration") or {}).get("lickVariant", "-")],
        ["Multi-sig Threshold", (prof.get("integration") or {}).get("multiSigThreshold", "-")],
    ], [70, 120])
    pdf.body("Supported currencies: " + ", ".join(lm.get("supportedCurrencies", [])) + ".")
    pdf.info_box("Config-Only Onboarding",
                 "Behaviour is driven entirely by the bank profile configuration - adding currencies, "
                 "rails or thresholds is a config edit and redeploy, never a code change.")

    pdf.section_title("A2", "Integration Topology & Routing")
    pdf.body(
        "Outbound instructions flow from the KoreNet API through the sovereign stack to the bank's "
        "channel; inbound acknowledgements and credit notifications return for UETR correlation and "
        "ledger posting.")
    routing = [f"KoreNet API base : {(prof.get('integration') or {}).get('apiEndpoint','https://api.korenet.cloud')}"]
    if edge:
        routing.append(f"Edge gateway     : https://{edge}")
        routing.append(f"Edge nginx config: config/edge-routing/{edge_conf}")
    if win_names:
        routing.append("Settlement windows: " + ", ".join(win_names))
    if country == "UG":
        routing.append("Cross-border     : SWIFT / EAC correspondent")
    else:
        routing.append("Cross-border     : SWIFT / SWIFT gpi")
    routing.append("SwiftNet endpoint: koreswiftnet.korenet.svc.cluster.local:8080")
    pdf.code_box("Routing", routing)

    pdf.section_title("A3", "Message Standards & Authentication")
    pdf.bullet("ISO 20022 pain.001 for credit transfer initiation; pacs/camt for clearing + reporting.")
    pdf.bullet("SWIFT MT103 / MT202 supported for legacy correspondent lanes; UETR tracked end-to-end.")
    pdf.bullet("OAuth2 client-credentials per channel where the bank exposes a host-to-host API.")
    pdf.bullet("KoreNet LICK sovereign HMAC sealing of request bodies; X-Correlation-Id propagated.")
    pdf.bullet("Secrets resolved via Workload Identity + Key Vault - never hardcoded or logged.")
    pdf.info_box("Fail-Closed", "Live transmission requires the per-corridor LIVE flag. If unset, the "
                 "orchestrator raises and refuses to transmit - there is no silent simulation fallback.",
                 color=brand)

    pdf.section_title("A4", "Payment Rails")
    rail_rows = []
    for r in prof.get("paymentRails", []):
        fees = r.get("fees", {})
        fee = f"{fees.get('fixed',0)} + {fees.get('percentage',0)*100:.3f}%" if fees.get("percentage") else f"{fees.get('fixed',0)}"
        rail_rows.append([r.get("type", "-"), "Yes" if r.get("enabled") else "No",
                          fmt(r.get("maxAmount", "-")), fee])
    pdf.table(["Rail", "Enabled", f"Max Amount ({ccy})", "Fee"], rail_rows, [55, 25, 70, 40])

    pdf.section_title("A5", "Ledger Synchronisation")
    pdf.body("Posting events fan out to the sovereign ledgers in real time with UETR tracking and "
             "credit/debit visibility on the hub node.")
    pdf.bullet("Ledger sync targets: " + ", ".join(lm.get("ledgerSyncTargets", [])) + ".")
    pdf.bullet(f"Reconciliation mode: {lm.get('reconciliationMode','-')} ({lm.get('type','-')}).")

    # ============================================================= PART B
    pdf.part_divider("B", "Operations Manual", "Windows  -  SLAs  -  Risk  -  Recon  -  Runbooks")
    pdf.add_page()
    pdf.section_title("B1", "Settlement Windows & Cut-off Times")
    days = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun"}
    wrows = []
    for w in sla.get("settlementWindows", []):
        d = w.get("daysOfWeek", [])
        dstr = f"{days.get(d[0],'?')}-{days.get(d[-1],'?')}" if d else "-"
        wrows.append([w.get("name", "-"), w.get("startTime", "-"), w.get("endTime", "-"), dstr])
    pdf.table(["Window", "Start", "End", "Days"], wrows, [80, 30, 30, 50])
    dom = sla.get("domesticPayments", {})
    intl = sla.get("internationalPayments", {})
    pdf.info_box("SLAs & Timezone",
                 f"Timezone {j.get('timezone','-')}. Domestic: standard {dom.get('standardSLA','-')} / "
                 f"express {dom.get('expressSLA','-')} (cut-off {dom.get('cutoffTime','-')}). "
                 f"International: standard {intl.get('standardSLA','-')} / express {intl.get('expressSLA','-')} "
                 f"(cut-off {intl.get('cutoffTime','-')}).")

    pdf.section_title("B2", "Posting Rules & Approval Thresholds")
    prows = []
    for r in (prof.get("creditGLGuidance") or {}).get("postingRules", []):
        prows.append([r.get("transactionType", "-"), r.get("glCode", "-"),
                      "Required" if r.get("requiresApproval") else "No", fmt(r.get("approvalThreshold", 0))])
    pdf.table(["Transaction Type", "GL Code", "Approval", f"Threshold ({ccy})"], prows, [55, 45, 30, 60])

    pdf.section_title("B3", "Sentinel Risk Controls")
    tl = st.get("transactionLimits", {})
    vl = st.get("velocityLimits", {})
    al = st.get("alertThresholds", {})
    pdf.table(["Control", f"Value ({ccy} / count)"], [
        ["Single transaction limit", fmt(tl.get("singleTransaction", "-"))],
        ["Daily aggregate", fmt(tl.get("dailyAggregate", "-"))],
        ["Weekly aggregate", fmt(tl.get("weeklyAggregate", "-"))],
        ["Monthly aggregate", fmt(tl.get("monthlyAggregate", "-"))],
        ["Max txns / hour", fmt(vl.get("maxTransactionsPerHour", "-"))],
        ["Max txns / day", fmt(vl.get("maxTransactionsPerDay", "-"))],
        ["Max unique recipients", fmt(vl.get("maxUniqueRecipients", "-"))],
    ], [95, 95])
    pdf.body(f"Alert tiers: T1 {fmt(al.get('tier1','-'))}, T2 {fmt(al.get('tier2','-'))}, "
             f"T3 {fmt(al.get('tier3','-'))}, T4 {fmt(al.get('tier4','-'))}.")
    pdf.body("KRPT triggers: " + ", ".join(st.get("krptTriggers", [])) + ".")

    pdf.section_title("B4", "Reconciliation & Ops Packs")
    pdf.body("Reconciliation runs in REAL_TIME. Items needing counterparty confirmation are staged "
             "as an Ops Pack (DRAFT_ONLY / STAGED_NOT_SENT) for the bank's Treasury Operations team.")
    pdf.bullet("Read-only MCP observability: settlement totals, pending queue, reconciliation, "
               "exceptions and SLA - no write to ledger/payment state without a confirmed runbook.")
    pdf.bullet("Ops Pack actions: CONFIRM_TRANSACTIONS, PROVIDE_MISSING_REFS, APPROVE_REMEDIATION.")
    pdf.bullet("Acknowledgement SLA: 24 hours from notification.")

    pdf.section_title("B5", "Runbooks & Confirmation Gate")
    pdf.body("All state-changing operations run through the runbook executor behind an exact "
             "confirmation-phrase gate; a mismatch is rejected and an audit event is published.")
    pdf.code_box("Confirmation gate", ["CONFIRM RUNBOOK EXECUTION: <runbookId>"])

    pdf.section_title("B6", "Escalation & Error Routing")
    pdf.table(["Error Category", "Service Bus Topic"], [
        ["Payment-related", "korenet-payment-errors"],
        ["Settlement-related", "korenet-settlement-errors"],
        ["Compliance", "korenet-compliance-errors"],
        ["Infrastructure / network", "korenet-infrastructure-errors"],
        ["Vault / auth / token", "korenet-vault-errors"],
    ], [95, 95])
    pdf.bullet("Every caught error logs structured JSON and publishes with correlationId + severity.")

    # ============================================================= PART C
    pdf.part_divider("C", "Technicians Handbook", "Config  -  Secrets  -  Deploy  -  Troubleshoot")
    pdf.add_page()
    pdf.section_title("C1", "Configuration Reference")
    cfg_rows = []
    if is_committed:
        cfg_rows.append(["Bank profile", f"config/banks/{slug}.yaml"])
    else:
        cfg_rows.append(["Profile (to commit)", f"config/banks/{slug}.yaml  (not yet committed)"])
        if j.get("country") == "UG":
            cfg_rows.append(["Correspondent record", "config/accounts/correspondents/africa_east.json"])
    if edge:
        cfg_rows.append(["Edge routing", f"config/edge-routing/{edge_conf}"])
    cfg_rows.append(["Settlement schema", "config/banks/_schema.yaml"])
    pdf.table(["Purpose", "Path"], cfg_rows, [55, 135])

    pdf.section_title("C2", "Environment & Secrets")
    pdf.bullet("Per-corridor LIVE flag must be set for live transmission (fail-closed otherwise).")
    pdf.bullet("OAuth client id/secret and channel tokens stored in Key Vault, mounted via CSI driver.")
    pdf.bullet("Never echo secrets in workflows or logs; reference by name only.")
    pdf.info_box("Secrets via Key Vault only",
                 "All channel credentials resolve through Workload Identity + Azure Key Vault. "
                 "Token presence/health is observable; token values are never exposed.", color=brand)

    pdf.section_title("C3", "Deployment & Health Verification")
    pdf.code_box("Verification", [
        f"# Onboarding record by BIC",
        f"GET /api/v1/onboarding/{swift}",
        "",
        "# Pod / rollout health",
        "kubectl get pods -n korenet | findstr korenet-api",
        "kubectl rollout status deploy/korenet-api -n korenet",
        "",
        "# Endpoint wiring",
        "kubectl get endpoints korenet-api -n korenet",
    ])

    pdf.section_title("C4", "Troubleshooting Playbook")
    pdf.table(["Symptom", "Likely Cause", "Action"], [
        ["Dispatch refuses", "LIVE flag unset", "Set per-corridor LIVE flag"],
        ["401 from bank auth", "OAuth scope/secret", "Check scope + Key Vault token"],
        ["UETR status missing", "Status path/UETR", "Verify status path + UETR"],
        ["Posting stuck pending", "Approval threshold", "Action approval per B2"],
        ["Recon mismatch", "Missing refs/UETR", "Stage Ops Pack, request refs"],
        ["Runbook rejected", "Phrase mismatch", "Use exact CONFIRM phrase"],
        ["Edge 502", "Edge gateway down", "Check nginx-edge + pod"],
    ], [42, 48, 100])
    pdf.info_box("Golden Rule", "Never auto-correct or round money values. On validation error, fail "
                 "explicitly and route to the mapped Service Bus topic with correlationId + severity.")

    pdf.section_title("C5", "Compliance & Prohibited Routes")
    pr = prof.get("prohibitedRoutes", {})
    pdf.bullet("Frameworks: " + ", ".join(j.get("complianceFrameworks", [])) + ".")
    pdf.bullet("Sanctions lists: " + ", ".join(pr.get("sanctionsLists", [])) + ".")
    pdf.bullet("Blocked countries: " + ", ".join(pr.get("blockedCountries", [])) + ".")
    pdf.bullet("Blocked transaction types: " + ", ".join(pr.get("blockedTransactionTypes", [])) + ".")
    pdf.bullet("High-risk jurisdictions: " + ", ".join(pr.get("highRiskJurisdictions", [])) + ".")
    pdf.ln(2)
    pdf.info_box("Document Control",
                 f"{display} | Version {VERSION} | Source: {prof.get('_source','-')} | "
                 "Classification CONFIDENTIAL - TIER 1 INSTITUTIONAL. Review on any change to the bank "
                 "profile, settlement config, or channel endpoints.", color=brand)

    safe = _safe(display)
    out = os.path.join(OUTPUT_DIR, f"{safe}_Integration_Ops_Technicians_Manual.pdf")
    pdf.output(out)
    return out


# ===================================================================== infographics
def _safe(s):
    s = s.replace("/", "-")
    for ch in "(),'\"&.":
        s = s.replace(ch, "")
    return "_".join(s.split())


def lighten(c, f=0.85):
    return tuple(int(v + (255 - v) * f) for v in c)


def draw_node(pdf, x, y, w, h, title, sub, fill, tcolor=KORE_WHITE):
    pdf.set_fill_color(*fill)
    pdf.rect(x, y, w, h, "F")
    pdf.set_text_color(*tcolor)
    if sub:
        pdf.set_xy(x, y + h / 2 - 5)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(w, 5, title, 0, 0, "C")
        pdf.set_xy(x, y + h / 2 + 0.5)
        pdf.set_font("Helvetica", "", 7)
        pdf.cell(w, 4, sub, 0, 0, "C")
    else:
        pdf.set_xy(x, y + h / 2 - 2.5)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(w, 5, title, 0, 0, "C")


def arrow_down(pdf, xc, y1, y2, color):
    pdf.set_draw_color(*color)
    pdf.set_line_width(0.6)
    pdf.line(xc, y1, xc, y2)
    pdf.line(xc, y2, xc - 1.8, y2 - 2.6)
    pdf.line(xc, y2, xc + 1.8, y2 - 2.6)


def arrow_h(pdf, x1, xc_y, x2, color):
    pdf.set_draw_color(*color)
    pdf.set_line_width(0.5)
    pdf.line(x1, xc_y, x2, xc_y)
    pdf.line(x2, xc_y, x2 - 2.6, xc_y - 1.8)
    pdf.line(x2, xc_y, x2 - 2.6, xc_y + 1.8)


def stat_tile(pdf, x, y, w, h, value, label, fill):
    pdf.set_fill_color(*fill)
    pdf.rect(x, y, w, h, "F")
    pdf.set_xy(x, y + 4)
    pdf.set_font("Helvetica", "B", 19)
    pdf.set_text_color(*KORE_WHITE)
    pdf.cell(w, 10, str(value), 0, 0, "C")
    pdf.set_xy(x, y + h - 8)
    pdf.set_font("Helvetica", "", 7.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(w, 5, label.upper(), 0, 0, "C")


def hbar(pdf, x, y, w, label, frac, color, vtext):
    pdf.set_xy(x, y)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(*KORE_DARK)
    pdf.cell(38, 5, label, 0, 0, "L")
    bx = x + 40
    bw = w - 40 - 30
    pdf.set_fill_color(*lighten(color, 0.82))
    pdf.rect(bx, y, bw, 5, "F")
    pdf.set_fill_color(*color)
    pdf.rect(bx, y, max(1.5, bw * min(1.0, frac)), 5, "F")
    pdf.set_xy(bx + bw + 2, y)
    pdf.set_font("Helvetica", "", 7.5)
    pdf.set_text_color(*KORE_GRAY)
    pdf.cell(28, 5, vtext, 0, 0, "L")


def hero_cover(pdf, brand, kicker, title_lines, subtitle, tiles, meta):
    pdf.add_page()
    pdf.set_fill_color(*KORE_NAVY)
    pdf.rect(0, 0, 210, 297, "F")
    pdf.set_fill_color(*brand)
    pdf.rect(0, 0, 210, 6, "F")
    pdf.rect(0, 118, 210, 3, "F")
    pdf.set_xy(0, 26)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(0, 8, kicker, 0, 1, "C")
    pdf.set_xy(0, 52)
    pdf.set_font("Helvetica", "B", 30)
    pdf.set_text_color(*KORE_WHITE)
    for t in title_lines:
        pdf.cell(0, 13, t, 0, 1, "C")
    pdf.ln(1)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(0, 9, subtitle, 0, 1, "C")
    # stat tile row
    n = len(tiles)
    tw = 40
    gap = 6
    total = n * tw + (n - 1) * gap
    sx = (210 - total) / 2
    ty = 140
    for i, (val, lab) in enumerate(tiles):
        stat_tile(pdf, sx + i * (tw + gap), ty, tw, 26, val, lab, brand if i % 2 == 0 else KORE_ACCENT)
    pdf.set_xy(0, 250)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*KORE_GOLD)
    for m in meta:
        pdf.cell(0, 6, m, 0, 1, "C")


def region_clearing(prof):
    j = prof.get("jurisdiction", {})
    ccy = prof.get("ledgerModel", {}).get("baseCurrency", "")
    if j.get("country") == "UG":
        return "BOU UNISS (RTGS) + UGACH (EFT/ACH) + EAC correspondent"
    if ccy == "EUR" or j.get("region") == "EMEA":
        return "TARGET2 (RTGS) + SEPA SCT / SCT Inst + SWIFT gpi"
    if ccy == "ZAR":
        return "SARB SAMOS (RTGS) + RTC (real-time) + EFT + SWIFT gpi"
    return "Domestic RTGS + ACH + SWIFT gpi"


# ===================================================================== WELCOME PACK
def build_welcome_pack(slug, display, prof):
    brand = prof.get("_brand", (0, 51, 160))
    pdf = Manual(brand)
    j = prof.get("jurisdiction", {})
    lm = prof.get("ledgerModel", {})
    ccy = lm.get("baseCurrency", "-")
    swift = prof.get("swiftCode", "-")
    edge_info = EDGE.get(slug)
    base = f"https://{edge_info[0]}" if edge_info else "https://api.korenet.cloud"
    rails = [r.get("type", "") for r in prof.get("paymentRails", [])]

    hero_cover(pdf, brand, "KORE NATION  -  INTEGRATOR WELCOME PACK",
               [w for w in _wrap(prof.get("bankName", display), 18)],
               "Onboarding & Developer Integration Guide",
               [(len(lm.get("supportedCurrencies", [])), "Currencies"),
                (len(rails), "Rails"),
                (len(lm.get("ledgerSyncTargets", [])), "Ledgers"),
                ((prof.get("integration") or {}).get("multiSigThreshold", "-"), "Multi-sig")],
               [f"SWIFT/BIC {swift}   Base {ccy}   {j.get('regulator','-')}",
                f"Version {VERSION}   {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                "CONFIDENTIAL - distribute only to the named integrator"])

    pdf.add_page()
    pdf.section_title("1", "Welcome & What You Receive")
    pdf.body(f"Welcome to the KoreNet sovereign settlement stack. This pack onboards your team to the "
             f"{prof.get('bankName', display)} corridor. Treat every credential in your separate secure "
             "welcome envelope as secret - this document contains no live secrets, only placeholders.")
    pdf.bullet("mTLS client certificate (.pfx) + password (delivered separately, never in this PDF).")
    pdf.bullet("JWT bearer token + API key for your subdomain.")
    pdf.bullet("Vault identifier and corridor configuration.")
    pdf.bullet("This integration guide, the topology atlas, and the corridor bible.")
    pdf.info_box("Security First", "Never commit certificates, tokens, or API keys to source control. "
                 "Store them in a secret manager. KoreNet resolves all server-side secrets via Azure "
                 "Key Vault + Workload Identity and never returns secret values over the API.", color=brand)

    pdf.section_title("2", "Getting Started")
    pdf.code_box(".env (placeholders - fill from your welcome envelope)", [
        f"KORENET_BASE_URL={base}",
        f"KORENET_API_URL={base}/api",
        "KORENET_VAULT_ID=<YOUR_VAULT_ID>",
        "KORENET_CERT_PATH=./client-mtls.pfx",
        "KORENET_CERT_PASSWORD=<SEE_WELCOME_ENVELOPE>",
        "KORENET_API_KEY=<YOUR_API_KEY>",
    ])
    pdf.code_box("Quick health check", [
        "curl --cert-type P12 --cert ./client-mtls.pfx:<CERT_PASSWORD> \\",
        '     -H "Authorization: Bearer <JWT>" -H "X-API-Key: <API_KEY>" \\',
        f"     {base}/api/health",
    ])

    pdf.section_title("3", "Authentication Layers")
    pdf.table(["Layer", "Mechanism", "Header / Artifact"], [
        ["1", "Mutual TLS", "client-mtls.pfx (P12)"],
        ["2", "JWT bearer", "Authorization: Bearer <JWT>"],
        ["3", "API key", "X-API-Key: <API_KEY>"],
        ["4", "LICK signature (high value)", "x-lick-sig / x-lick-ts / x-lick-variant"],
    ], [18, 70, 102])
    pdf.body("LICK HMAC sealing is required for high-value operations and is validated server-side. "
             f"Variant for this corridor: {(prof.get('integration') or {}).get('lickVariant','sovereign')}.")

    pdf.section_title("4", "Payment Rails")
    pdf.body("Clearing for this corridor: " + region_clearing(prof) + ".")
    rrows = []
    for r in prof.get("paymentRails", []):
        fees = r.get("fees", {})
        fee = f"{fees.get('fixed',0)} + {fees.get('percentage',0)*100:.3f}%" if fees.get("percentage") else f"{fees.get('fixed',0)}"
        rrows.append([r.get("type", "-"), fmt(r.get("maxAmount", "-")), fee])
    pdf.table(["Rail", f"Max ({ccy})", "Fee"], rrows, [70, 70, 50])
    pdf.code_box("Initiate a credit transfer (ISO 20022 pain.001 abstraction)", [
        "POST {API}/api/transfer/wire",
        '{ "sourceVaultId":"<VAULT_ID>", "beneficiaryName":"<NAME>",',
        '  "beneficiaryAccount":"<IBAN/ACCT>", "beneficiaryBIC":"<BIC>",',
        f'  "amount": 1000000, "currency":"{ccy}", "reference":"REF-001",',
        '  "chargeBearer":"SHA" }',
    ])
    pdf.code_box("Status + confirmation", [
        "GET  {API}/api/transfer/status/{transferId}",
        "GET  {API}/api/transfer/nostro/{transferId}/mt103-pdf",
    ])

    pdf.section_title("5", "Vault Management")
    pdf.code_box("Common vault calls", [
        "GET  {API}/api/vault/{vaultId}/balance",
        "POST {API}/api/transfer/vault-to-vault",
        "POST {API}/api/vault/{vaultId}/pair-bank-account",
        "GET  {API}/api/vault/all",
    ])

    pdf.section_title("6", "API Reference")
    pdf.table(["Concern", "Limit"], [
        ["Read operations", "1000 req/min"],
        ["Write operations", "100 req/min"],
        ["Transfer operations", "50 req/min"],
    ], [95, 95])
    pdf.table(["Code", "Meaning"], [
        ["401", "Missing / invalid auth"], ["403", "Insufficient permissions"],
        ["404", "Resource not found"], ["429", "Rate limit exceeded"],
        ["500", "Internal server error"],
    ], [40, 150])

    pdf.section_title("7", "Troubleshooting & Support")
    pdf.table(["Symptom", "Action"], [
        ["400 'No required SSL certificate'", "Present your mTLS client cert (P12)"],
        ["401 Unauthorized", "Refresh JWT via /onboarding/login"],
        ["429 Too Many Requests", "Back off; respect rate limits"],
        ["LICK rejected", "Recompute HMAC over exact body + ts"],
    ], [85, 105])
    pdf.info_box("Onboarding Checklist",
                 "1) Install cert + verify health  2) Obtain JWT + API key  3) Confirm vault balance  "
                 "4) Run a low-value test transfer  5) Verify MT103/confirmation  6) Wire alerts to your "
                 "ops channel. Support: ops@korenet.cloud (include correlationId).", color=brand)

    out = os.path.join(WP_DIR, f"{_safe(display)}_Welcome_Pack.pdf")
    pdf.output(out)
    return out


# ===================================================================== TOPOLOGY ATLAS
def build_topology_atlas(slug, display, prof):
    brand = prof.get("_brand", (0, 51, 160))
    pdf = Manual(brand)
    j = prof.get("jurisdiction", {})
    lm = prof.get("ledgerModel", {})
    ccy = lm.get("baseCurrency", "-")
    swift = prof.get("swiftCode", "-")
    edge_info = EDGE.get(slug)
    rails = [r.get("type", "") for r in prof.get("paymentRails", [])]
    targets = lm.get("ledgerSyncTargets", [])
    ccys = lm.get("supportedCurrencies", [])
    windows = prof.get("postingSLA", {}).get("settlementWindows", [])

    hero_cover(pdf, brand, "KORE NATION  -  SOVEREIGN TOPOLOGY ATLAS",
               _wrap(prof.get("bankName", display), 18),
               "Integration Topology & Corridor Atlas",
               [(len(ccys), "Currencies"), (len(rails), "Rails"),
                (len(targets), "Ledgers"), (len(windows), "Windows")],
               [f"SWIFT/BIC {swift}   {j.get('country','-')} / {j.get('regulator','-')}",
                f"Version {VERSION}   {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                "CONFIDENTIAL - TIER 1 INSTITUTIONAL"])

    # ---- Plate 1: integration flow stack
    pdf.add_page()
    pdf.section_title("Plate 1", "Sovereign Integration Flow")
    layers = [
        ("KoreNet API", "api.korenet.cloud", KORE_NAVY),
        ("Sovereign Stack + LICK seal", "Workload Identity / Key Vault", KORE_ACCENT),
        (f"Edge Gateway", edge_info[0] if edge_info else "korenet edge", brand),
        (f"{prof.get('bankName', display)}", f"channel  -  BIC {swift}", (60, 60, 70)),
        ("Clearing & Settlement", region_clearing(prof), (90, 90, 100)),
    ]
    x = 45
    w = 120
    y = pdf.get_y() + 2
    h = 17
    gap = 9
    for i, (t, s, c) in enumerate(layers):
        draw_node(pdf, x, y, w, h, t, s, c)
        if i < len(layers) - 1:
            arrow_down(pdf, x + w / 2, y + h, y + h + gap, KORE_GOLD)
        y += h + gap
    pdf.set_y(y + 2)
    pdf.info_box("Read path", "Acknowledgements, UETR status and credit notifications return up the same "
                 "stack for reconciliation and ledger posting. Errors fan out to mapped Service Bus "
                 "topics with correlationId + severity.", color=brand)

    # ---- Plate 2: ledger fan-out
    pdf.add_page()
    pdf.section_title("Plate 2", "Ledger Fan-out")
    pdf.body(f"Reconciliation mode: {lm.get('reconciliationMode','-')} ({lm.get('type','-')}). Each posting "
             "event fans out to the sovereign ledgers with UETR tracking.")
    cx, cy = 105, pdf.get_y() + 8
    draw_node(pdf, cx - 30, cy, 60, 16, "Posting Event", f"UETR  -  {ccy}", brand)
    ty = cy + 34
    n = len(targets)
    cols = min(3, max(1, n))
    bw, bh, gx, gy = 52, 14, 8, 10
    rows = (n + cols - 1) // cols
    total_w = cols * bw + (cols - 1) * gx
    startx = (210 - total_w) / 2
    for i, t in enumerate(targets):
        r, cc = divmod(i, cols)
        bx = startx + cc * (bw + gx)
        by = ty + r * (bh + gy)
        arrow_down(pdf, bx + bw / 2, cy + 16, by, KORE_GOLD)
        draw_node(pdf, bx, by, bw, bh, t, None, KORE_ACCENT)
    pdf.set_y(ty + rows * (bh + gy) + 4)
    pdf.info_box("Hub node", "Credit + debit visibility enabled; ULL/UBL anchor liquidity; CoreLedger / "
                 "KoreLedger hold the canonical double-entry; TreasuryLedger + ComplianceLedger mirror "
                 "for treasury and audit.", color=brand)

    # ---- Plate 3: rail throughput
    pdf.add_page()
    pdf.section_title("Plate 3", "Rail Capacity & Fees")
    maxv = max([r.get("maxAmount", 1) for r in prof.get("paymentRails", [])] + [1])
    import math
    y = pdf.get_y() + 2
    for r in prof.get("paymentRails", []):
        amt = r.get("maxAmount", 0) or 0
        frac = (math.log10(amt + 1) / math.log10(maxv + 1)) if maxv > 1 else 0.5
        fees = r.get("fees", {})
        fee = f"{fees.get('fixed',0)}+{fees.get('percentage',0)*100:.2f}%" if fees.get("percentage") else f"{fees.get('fixed',0)}"
        hbar(pdf, 14, y, 182, r.get("type", "-")[:18], frac, brand, f"{fmt(amt)} | fee {fee}")
        y += 9
    pdf.set_y(y + 2)
    pdf.body("Bars are log-scaled to the largest rail ceiling; figures are the per-transaction maxima "
             f"in {ccy}.")

    # ---- Plate 4: settlement window clock
    pdf.section_title("Plate 4", "Settlement Window Timeline (24h)")
    days = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun"}
    track_x, track_w = 50, 130
    y = pdf.get_y() + 4
    # hour axis
    pdf.set_font("Helvetica", "", 6.5)
    pdf.set_text_color(*KORE_GRAY)
    for hh in (0, 6, 12, 18, 24):
        hx = track_x + track_w * hh / 24
        pdf.set_xy(hx - 4, y - 5)
        pdf.cell(8, 4, f"{hh:02d}h", 0, 0, "C")
    for w in windows:
        try:
            sh = int(w.get("startTime", "0").split(":")[0])
            eh = int(w.get("endTime", "0").split(":")[0])
            if eh == 0:
                eh = 24
        except ValueError:
            sh, eh = 0, 24
        pdf.set_xy(10, y)
        pdf.set_font("Helvetica", "B", 7.5)
        pdf.set_text_color(*KORE_DARK)
        pdf.cell(38, 5, w.get("name", "-")[:20], 0, 0, "L")
        pdf.set_fill_color(*lighten(brand, 0.85))
        pdf.rect(track_x, y, track_w, 5, "F")
        pdf.set_fill_color(*brand)
        pdf.rect(track_x + track_w * sh / 24, y, max(2, track_w * (eh - sh) / 24), 5, "F")
        d = w.get("daysOfWeek", [])
        dstr = f"{days.get(d[0],'?')}-{days.get(d[-1],'?')}" if d else "-"
        pdf.set_xy(track_x + track_w + 3, y)
        pdf.set_font("Helvetica", "", 7)
        pdf.set_text_color(*KORE_GRAY)
        pdf.cell(25, 5, dstr, 0, 0, "L")
        y += 8
    pdf.set_y(y + 2)
    pdf.info_box("Timezone", f"All windows in {j.get('timezone','-')}. Cut-offs gate same-day posting; "
                 "instructions after cut-off roll to the next window.", color=brand)

    # ---- Plate 5: currency atlas
    pdf.add_page()
    pdf.section_title("Plate 5", "Supported Currency Atlas")
    cw, ch, gx, gy = 28, 14, 5, 6
    perrow = 6
    x0 = (210 - (perrow * cw + (perrow - 1) * gx)) / 2
    y = pdf.get_y() + 2
    for i, c in enumerate(ccys):
        r, cc = divmod(i, perrow)
        bx = x0 + cc * (cw + gx)
        by = y + r * (ch + gy)
        is_base = (c == ccy)
        pdf.set_fill_color(*(brand if is_base else lighten(brand, 0.8)))
        pdf.rect(bx, by, cw, ch, "F")
        pdf.set_xy(bx, by + 3.5)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(*(KORE_WHITE if is_base else KORE_NAVY))
        pdf.cell(cw, 7, c, 0, 0, "C")
    rows = (len(ccys) + perrow - 1) // perrow
    pdf.set_y(y + rows * (ch + gy) + 4)
    pdf.body(f"Base currency {ccy} highlighted. {len(ccys)} settlement currencies are routable on this "
             "corridor subject to the prohibited-route and sanctions controls.")
    pr = prof.get("prohibitedRoutes", {})
    pdf.section_title("Plate 6", "Guardrails")
    pdf.bullet("Sanctions screening: " + ", ".join(pr.get("sanctionsLists", [])) + ".")
    pdf.bullet("Blocked countries: " + ", ".join(pr.get("blockedCountries", [])) + ".")
    pdf.bullet("High-risk jurisdictions flagged: " + ", ".join(pr.get("highRiskJurisdictions", [])) + ".")
    pdf.info_box("Document Control", f"{display} Topology Atlas | {VERSION} | Source {prof.get('_source','-')}.",
                 color=brand)

    out = os.path.join(ATLAS_DIR, f"{_safe(display)}_Topology_Atlas.pdf")
    pdf.output(out)
    return out


# ===================================================================== CORRIDOR BIBLE
def build_bible(slug, display, prof):
    brand = prof.get("_brand", (0, 51, 160))
    pdf = Manual(brand)
    j = prof.get("jurisdiction", {})
    lm = prof.get("ledgerModel", {})
    st = prof.get("sentinelThresholds", {})
    ccy = lm.get("baseCurrency", "-")
    swift = prof.get("swiftCode", "-")
    name = prof.get("bankName", display)

    hero_cover(pdf, brand, "KORE NATION  -  CORRIDOR BIBLE",
               _wrap(name, 16),
               "Source-of-Truth Corridor Reference",
               [(len(lm.get("supportedCurrencies", [])), "Currencies"),
                (len(prof.get("paymentRails", [])), "Rails"),
                (len(j.get("complianceFrameworks", [])), "Frameworks"),
                ((prof.get("integration") or {}).get("multiSigThreshold", "-"), "Multi-sig")],
               [f"SWIFT/BIC {swift}   {j.get('country','-')} / {j.get('regulator','-')}",
                f"Version {VERSION}   {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                "CONFIDENTIAL - TIER 1 INSTITUTIONAL"])

    pdf.add_page()
    pdf.info_box("Preamble",
                 f"This is the source-of-truth corridor reference (\"Bible\") for the {name} integration "
                 "into the KoreNet sovereign settlement stack. Where a module README or operational note "
                 "disagrees, this Bible governs and any drift must be reconciled back here. It inherits "
                 "the platform doctrine from docs/KORENET_BIBLE.md.", color=brand)

    pdf.section_title("1", "Identity & Mandate")
    pdf.table(["Attribute", "Value"], [
        ["Legal name", name], ["Bank code", prof.get("bankCode", "-")],
        ["SWIFT / BIC", swift], ["Jurisdiction", j.get("country", "-")],
        ["Regulator", j.get("regulator", "-")], ["Region", j.get("region", "-")],
        ["Base currency", ccy], ["Ledger model", lm.get("type", "-")],
        ["Reconciliation", lm.get("reconciliationMode", "-")],
        ["Compliance tier", (prof.get("integration") or {}).get("complianceLevel", "-")],
        ["LICK variant", (prof.get("integration") or {}).get("lickVariant", "-")],
    ], [60, 130])

    pdf.section_title("2", "Doctrine & Priority Order")
    for i, d in enumerate(["Safety & Security", "Correctness & Determinism", "Auditability & Traceability",
                           "Reliability & Resilience", "Maintainability & Clarity", "Performance",
                           "Developer convenience"], 1):
        pdf.bullet(f"{i}. {d}")
    pdf.info_box("Fail-Closed", "No value moves without an explicit confirmed runbook. Money values are "
                 "never auto-corrected or rounded; on validation error the corridor fails explicitly and "
                 "routes the error to its mapped topic.", color=brand)

    pdf.section_title("3", "Six-Layer Architecture Mapping")
    pdf.table(["Layer", "Role for this corridor"], [
        ["L3 Connectivity", "Edge routing + SwiftNet transport"],
        ["L4 S.A.T.O.S.H.I", "Settlement state machine + ledger posting"],
        ["LICK", "Sovereign HMAC sealing of instructions"],
        ["ULL / UBL", "Liquidity anchoring + balances"],
        ["Sentinel", "Real-time risk + sanctions screening"],
        ["KORS / PNR", "Go-live arming + kill-switch preflight"],
    ], [55, 135])

    pdf.section_title("4", "Rails & Clearing Canon")
    pdf.body("Clearing: " + region_clearing(prof) + ".")
    rrows = []
    for r in prof.get("paymentRails", []):
        fees = r.get("fees", {})
        fee = f"{fees.get('fixed',0)} + {fees.get('percentage',0)*100:.3f}%" if fees.get("percentage") else f"{fees.get('fixed',0)}"
        rrows.append([r.get("type", "-"), fmt(r.get("maxAmount", "-")), fee])
    pdf.table(["Rail", f"Max ({ccy})", "Fee"], rrows, [70, 70, 50])

    pdf.section_title("5", "Risk & Sentinel Canon")
    tl = st.get("transactionLimits", {})
    al = st.get("alertThresholds", {})
    pdf.table(["Control", f"Value ({ccy})"], [
        ["Single transaction", fmt(tl.get("singleTransaction", "-"))],
        ["Daily aggregate", fmt(tl.get("dailyAggregate", "-"))],
        ["Monthly aggregate", fmt(tl.get("monthlyAggregate", "-"))],
        ["Alert T4", fmt(al.get("tier4", "-"))],
    ], [95, 95])
    pdf.body("KRPT triggers: " + ", ".join(st.get("krptTriggers", [])) + ".")

    pdf.section_title("6", "Compliance & Sanctions Canon")
    pr = prof.get("prohibitedRoutes", {})
    pdf.bullet("Frameworks: " + ", ".join(j.get("complianceFrameworks", [])) + ".")
    pdf.bullet("Sanctions lists: " + ", ".join(pr.get("sanctionsLists", [])) + ".")
    pdf.bullet("Blocked countries: " + ", ".join(pr.get("blockedCountries", [])) + ".")
    pdf.bullet("Blocked transaction types: " + ", ".join(pr.get("blockedTransactionTypes", [])) + ".")

    pdf.section_title("7", "Runbook & Confirmation-Gate Canon")
    pdf.code_box("Gate", ["CONFIRM RUNBOOK EXECUTION: <runbookId>",
                          "PNR preflight must be Armed and kill-switch clear (fail-closed)."])

    pdf.section_title("8", "Error-Routing Canon")
    pdf.table(["Category", "Topic"], [
        ["payment-*", "korenet-payment-errors"],
        ["settlement-*", "korenet-settlement-errors"],
        ["compliance-*", "korenet-compliance-errors"],
        ["infra-*", "korenet-infrastructure-errors"],
        ["vault-* / auth-*", "korenet-vault-errors"],
    ], [95, 95])

    pdf.section_title("9", "Glossary")
    for term, mean in [
        ("LICK", "Sovereign HMAC sealing applied to instructions and evidence."),
        ("ULL / UBL", "Universal Liquidity / Balance Ledgers anchoring funds."),
        ("UETR", "Unique end-to-end transaction reference tracked across the corridor."),
        ("Ops Pack", "Staged reconciliation package for counterparty confirmation."),
        ("KRPT", "Sentinel risk-trigger taxonomy gating high-risk flows."),
        ("PNR / KORS", "Go-live arming + readiness control plane (fail-closed)."),
    ]:
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*KORE_NAVY)
        pdf.cell(28, 5.4, term, 0, 0)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*KORE_DARK)
        pdf.multi_cell(0, 5.4, mean)

    pdf.ln(2)
    pdf.section_title("10", "Governance & Change Control")
    pdf.bullet("This Bible is versioned with the corridor; update it in the same PR as any config change.")
    pdf.bullet("Related: docs/KORENET_BIBLE.md (platform), docs/KORENATION_BIBLE.md (sovereign governance).")
    pdf.info_box("Document Control", f"{display} Corridor Bible | {VERSION} | Source {prof.get('_source','-')} "
                 "| CONFIDENTIAL - TIER 1 INSTITUTIONAL.", color=brand)

    out = os.path.join(BIBLE_DIR, f"{_safe(display)}_Corridor_Bible.pdf")
    pdf.output(out)
    return out


# ===================================================================== VAULT PACK
def build_vault_pack(slug, display, prof):
    brand = prof.get("_brand", (0, 51, 160))
    pdf = Manual(brand)
    j = prof.get("jurisdiction", {})
    lm = prof.get("ledgerModel", {})
    ccy = lm.get("baseCurrency", "-")
    swift = prof.get("swiftCode", "-")
    name = prof.get("bankName", display)
    integ = prof.get("integration", {})

    hero_cover(pdf, brand, "KORE NATION  -  INSTITUTIONAL VAULT PACK",
               _wrap(name, 16),
               "Custody Structure & Vault Authentication",
               [(integ.get("vaultType", "INST")[:4], "Vault"),
                (integ.get("multiSigThreshold", "-"), "Multi-sig"),
                (len(lm.get("ledgerSyncTargets", [])), "Ledgers"),
                (len(lm.get("supportedCurrencies", [])), "Currencies")],
               [f"Custodian {name}   BIC {swift}   Base {ccy}",
                f"Version {VERSION}   {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                "CONFIDENTIAL - TIER 1 INSTITUTIONAL  -  TEMPLATE (no live holder data)"])

    pdf.add_page()
    pdf.info_box("Template Notice", "This is an institutional vault custody PACK TEMPLATE for the "
                 f"{name} corridor. Holder name, vault id, balance and APO state are shown as fields to "
                 "be bound at issuance from verified KoreNet vault state. No live balance or holder data "
                 "is asserted here.", color=(176, 96, 0))

    pdf.section_title("1", "Vault Identity")
    pdf.table(["Field", "Value / Binding"], [
        ["Custodian", name],
        ["Custodian BIC", swift],
        ["Vault ID", "<VAULT_ID>"],
        ["Vault type", integ.get("vaultType", "INSTITUTIONAL")],
        ["Base currency", ccy],
        ["APO state", "<SPENDABLE | LOCKED | PENDING>"],
        ["Status", "<ACTIVE>"],
        ["Compliance tier", integ.get("complianceLevel", "-")],
    ], [55, 135])

    pdf.section_title("2", "Custody Fan-out")
    cx, cy = 105, pdf.get_y() + 6
    draw_node(pdf, cx - 32, cy, 64, 16, "Vault Root", f"{integ.get('vaultType','INST')}", brand)
    sub = ["Treasury", "Settlement", "Nostro", "Vostro", "Suspense", "Escrow"]
    ty = cy + 32
    cols, bw, bh, gx, gy = 3, 52, 14, 8, 10
    total_w = cols * bw + (cols - 1) * gx
    sx = (210 - total_w) / 2
    for i, s in enumerate(sub):
        r, cc = divmod(i, cols)
        bx = sx + cc * (bw + gx)
        by = ty + r * (bh + gy)
        arrow_down(pdf, bx + bw / 2, cy + 16, by, KORE_GOLD)
        draw_node(pdf, bx, by, bw, bh, s, None, KORE_ACCENT)
    pdf.set_y(ty + 2 * (bh + gy) + 4)
    pdf.info_box("Sub-accounts", "Each vault decomposes into treasury, settlement, nostro, vostro, "
                 "suspense and escrow sub-ledgers, mirrored to the sovereign ledgers for double-entry "
                 "integrity and audit.", color=brand)

    pdf.section_title("3", "LICK / UV Authentication")
    pdf.table(["Control", "Binding"], [
        ["LICK variant", integ.get("lickVariant", "sovereign")],
        ["LICK signature", "<HMAC-SHA256 over custody manifest>"],
        ["UV anchor", "<ULL/UBL anchor reference>"],
        ["Multi-sig threshold", integ.get("multiSigThreshold", "-")],
        ["Evidence ref", "<KIP / sovereign evidence reference>"],
    ], [55, 135])
    pdf.info_box("Fail-Closed Custody", "Vault movements require a confirmed runbook behind the exact "
                 "confirmation-phrase gate with PNR preflight Armed and kill-switch clear. Balances and "
                 "holder data are never auto-generated - they bind from verified vault state only.",
                 color=brand)

    pdf.section_title("4", "Pairing & Movement Surface")
    pdf.code_box("Vault operations (READ unless gated)", [
        "GET  /api/vault/{vaultId}/balance",
        "POST /api/vault/{vaultId}/pair-bank-account",
        "POST /api/vault/{vaultId}/pair-wallet",
        "POST /api/transfer/vault-to-vault        (gated)",
    ])

    pdf.section_title("5", "Redacted Custody Manifest")
    pdf.table(["Sub-account", "Ledger ID (bound at issuance)"], [
        ["Treasury", "KORE-<BIC>-TREASURY-<CCY>-001"],
        ["Settlement", "KORE-<BIC>-SETTLEMENT-<CCY>-001"],
        ["Nostro", "KORE-<BIC>-NOSTRO-<CCY>-001"],
        ["Escrow", "KORE-<BIC>-ESCROW-<CCY>-001"],
    ], [55, 135])
    pdf.info_box("Document Control", f"{display} Vault Pack (template) | {VERSION} | Source "
                 f"{prof.get('_source','-')} | CONFIDENTIAL - TIER 1 INSTITUTIONAL.", color=brand)

    out = os.path.join(VAULT_DIR, f"{_safe(display)}_Vault_Pack.pdf")
    pdf.output(out)
    return out


# ===================================================================== NCD PACK
def build_ncd_pack(slug, display, prof):
    brand = prof.get("_brand", (0, 51, 160))
    pdf = Manual(brand)
    j = prof.get("jurisdiction", {})
    lm = prof.get("ledgerModel", {})
    ccy = lm.get("baseCurrency", "-")
    swift = prof.get("swiftCode", "-")
    name = prof.get("bankName", display)

    hero_cover(pdf, brand, "KORE NATION  -  NCD INSTRUMENT PACK",
               _wrap(name, 16),
               "Negotiable Certificate of Deposit  -  Corridor Template",
               [(ccy, "Currency"), (j.get("country", "-"), "Issuer Juris"),
                (lm.get("accountingStandard", "IFRS"), "Standard"),
                ((prof.get("integration") or {}).get("multiSigThreshold", "-"), "Multi-sig")],
               [f"Issuer {name}   BIC {swift}",
                f"Version {VERSION}   {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                "CONFIDENTIAL - TIER 1 INSTITUTIONAL  -  TEMPLATE (no issued amount)"])

    pdf.add_page()
    pdf.info_box("Template Notice", "This is an NCD instrument PACK TEMPLATE for the "
                 f"{name} corridor. Principal, issue/maturity dates, rate and holder are shown as fields "
                 "to be bound at issuance under the issuing bank's authority. This document does not "
                 "issue, confirm, or attest any certificate or amount.", color=(176, 96, 0))

    pdf.section_title("1", "What an NCD Is")
    pdf.body("A Negotiable Certificate of Deposit (NCD) is a tradable money-market instrument issued by "
             "a bank certifying a deposit of a fixed principal for a fixed term at a stated rate. It is "
             "transferable in the secondary market before maturity and settles at par plus interest at "
             "maturity.")

    pdf.section_title("2", "Instrument Terms (binding fields)")
    pdf.table(["Term", "Value / Binding"], [
        ["Issuer", name],
        ["Issuer BIC", swift],
        ["Currency", ccy],
        ["Principal", "<PRINCIPAL_AMOUNT>"],
        ["Issue date", "<YYYY-MM-DD>"],
        ["Maturity date", "<YYYY-MM-DD>"],
        ["Tenor", "<e.g. 91 / 182 / 365 days>"],
        ["Coupon / yield", "<RATE %>  (day-count <ACT/365>)"],
        ["Negotiability", "Transferable - bearer/registered per issuer"],
        ["Accounting standard", lm.get("accountingStandard", "IFRS")],
    ], [55, 135])

    pdf.section_title("3", "Lifecycle")
    stages = [("Issue", "par in"), ("Hold / Trade", "secondary"), ("Accrue", "interest"),
              ("Maturity", "par + int"), ("Settle", "ledger post")]
    x = 18
    bw, bh = 32, 16
    gap = 6
    y = pdf.get_y() + 4
    for i, (t, s) in enumerate(stages):
        draw_node(pdf, x, y, bw, bh, t, s, brand if i % 2 == 0 else KORE_ACCENT)
        if i < len(stages) - 1:
            arrow_h(pdf, x + bw, y + bh / 2, x + bw + gap, KORE_GOLD)
        x += bw + gap
    pdf.set_y(y + bh + 6)
    pdf.info_box("Settlement", "Issuance and maturity settle through the corridor rails (" +
                 region_clearing(prof) + ") with UETR tracking and real-time ledger posting.",
                 color=brand)

    pdf.section_title("4", "Risk, Compliance & Controls")
    pr = prof.get("prohibitedRoutes", {})
    pdf.bullet("Frameworks: " + ", ".join(j.get("complianceFrameworks", [])) + ".")
    pdf.bullet("Sanctions screening on holder + transferee: " + ", ".join(pr.get("sanctionsLists", [])) + ".")
    pdf.bullet("Issuance/transfer above thresholds requires runbook + confirmation gate.")
    pdf.bullet("LICK-sealed evidence anchored to ULL/UBL; immutable audit via The Scribe.")

    pdf.section_title("5", "Settlement & Ledger Posting")
    pdf.table(["Event", "Ledger action"], [
        ["Issue", "Debit subscriber / credit issuer NCD liability"],
        ["Coupon accrual", "Accrue interest payable"],
        ["Maturity", "Pay par + interest; retire liability"],
        ["Secondary trade", "Re-register holder; settle clean/dirty price"],
    ], [55, 135])
    pdf.info_box("Document Control", f"{display} NCD Pack (template) | {VERSION} | Source "
                 f"{prof.get('_source','-')} | CONFIDENTIAL - TIER 1 INSTITUTIONAL.", color=brand)

    out = os.path.join(NCD_DIR, f"{_safe(display)}_NCD_Pack.pdf")
    pdf.output(out)
    return out


def _wrap(text, width):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= width:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [text]


WP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "welcome_packs")
ATLAS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "topology_atlas")
BIBLE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bibles")
VAULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vault_packs")
NCD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ncd_packs")

EU_REGISTRY = [
    ("abn-amro", "ABN AMRO Bank"),
    ("ing", "ING Bank"),
    ("rabobank", "Rabobank"),
    ("revolut", "Revolut"),
    ("de-nederlandsche-bank", "De Nederlandsche Bank"),
]

# Pan-African corridor metadata for correspondent-driven document packs.
AFRICA_META = {
    "ZA": dict(ccy="ZAR", reg="SARB", tz="Africa/Johannesburg", brand=(0, 122, 77),
               win=[("SARB SAMOS RTGS", "07:00", "17:00"), ("RTC (real-time)", "00:00", "23:59"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
    "UG": dict(ccy="UGX", reg="Bank of Uganda (BOU)", tz="Africa/Kampala", brand=(222, 170, 0),
               win=[("BOU UNISS RTGS", "08:00", "16:30"), ("UGACH EFT", "08:00", "15:00"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
    "BW": dict(ccy="BWP", reg="Bank of Botswana", tz="Africa/Gaborone", brand=(0, 90, 150),
               win=[("BISS RTGS", "08:00", "16:30"), ("EFT / ACH", "08:00", "15:00"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
    "MW": dict(ccy="MWK", reg="Reserve Bank of Malawi", tz="Africa/Blantyre", brand=(190, 0, 0),
               win=[("MITASS RTGS", "08:00", "16:00"), ("ACH", "08:00", "15:00"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
    "KE": dict(ccy="KES", reg="Central Bank of Kenya", tz="Africa/Nairobi", brand=(0, 90, 40),
               win=[("KEPSS RTGS", "08:30", "16:30"), ("ACH / PesaLink", "08:00", "15:00"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
    "ZW": dict(ccy="USD", reg="Reserve Bank of Zimbabwe", tz="Africa/Harare", brand=(0, 110, 55),
               win=[("ZETSS RTGS", "08:00", "16:30"), ("ACH", "08:00", "15:00"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
    "AO": dict(ccy="AOA", reg="Banco Nacional de Angola", tz="Africa/Luanda", brand=(180, 0, 0),
               win=[("SPTR RTGS", "08:00", "15:30"), ("SCV ACH", "08:00", "14:00"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
    "NA": dict(ccy="NAD", reg="Bank of Namibia", tz="Africa/Windhoek", brand=(0, 70, 150),
               win=[("NISS RTGS", "08:00", "16:30"), ("NamPay EFT", "08:00", "15:00"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
    "CD": dict(ccy="CDF", reg="Banque Centrale du Congo", tz="Africa/Kinshasa", brand=(0, 90, 170),
               win=[("BCC RTGS", "08:00", "15:30"), ("ACH", "08:00", "14:00"),
                    ("SWIFT_GPI", "06:00", "18:00")]),
}
AFRICA_COUNTRIES = ["ZA", "UG", "BW", "MW", "KE", "ZW", "AO", "NA", "CD"]
INDEX_PATH = os.path.join(REPO_ROOT, "config", "accounts", "correspondent-index.json")


def africa_base(cc):
    import copy
    meta = AFRICA_META[cc]
    b = copy.deepcopy(UG_BASE)
    cur = meta["ccy"]
    sc = [cur] + [x for x in ["USD", "EUR", "GBP", "ZAR"] if x != cur]
    b["jurisdiction"] = {"country": cc, "regulator": meta["reg"], "region": "AFRICA",
                         "timezone": meta["tz"],
                         "complianceFrameworks": ["FATF", "Basel III", "AML/CFT", "Wolfsberg Principles"]}
    b["ledgerModel"] = copy.deepcopy(b["ledgerModel"])
    b["ledgerModel"]["baseCurrency"] = cur
    b["ledgerModel"]["supportedCurrencies"] = sc
    b["postingSLA"] = copy.deepcopy(b["postingSLA"])
    b["postingSLA"]["settlementWindows"] = [
        {"name": w[0], "startTime": w[1], "endTime": w[2], "daysOfWeek": [1, 2, 3, 4, 5]}
        for w in meta["win"]]
    b["paymentRails"] = [
        {"type": meta["win"][0][0], "enabled": True, "maxAmount": 999999999999,
         "fees": {"fixed": 0, "percentage": 0}},
        {"type": "ACH / EFT", "enabled": True, "maxAmount": 100000000,
         "fees": {"fixed": 0, "percentage": 0}},
        {"type": "SWIFT", "enabled": True, "maxAmount": 999999999999,
         "fees": {"fixed": 0, "percentage": 0}},
    ]
    return b


def committed_bic_map():
    import glob
    m = {}
    for path in glob.glob(os.path.join(BANKS_DIR, "*.yaml")):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug.startswith("_"):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                p = yaml.safe_load(f) or {}
            sw = p.get("swiftCode")
            if sw and sw.upper() not in m:
                m[sw.upper()] = slug
        except Exception:
            pass
    return m


def enumerate_country_banks(items, cc):
    seen, out = set(), []
    for e in items:
        if not isinstance(e, dict):
            continue
        if (e.get("c") or e.get("country")) != cc:
            continue
        bic = e.get("k") or e.get("swiftBic") or e.get("bankCode")
        name = e.get("n") or e.get("bankName")
        if not bic or not name:
            continue
        u = name.upper()
        if not ("BANK" in u or "BANQUE" in u or "RESERVE" in u):
            continue
        if bic in seen:
            continue
        seen.add(bic)
        out.append((bic, name))
    out.sort(key=lambda x: x[1])
    return out


def main():
    import sys
    global OUTPUT_DIR, WP_DIR, ATLAS_DIR, BIBLE_DIR, VAULT_DIR, NCD_DIR
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    for d in (OUTPUT_DIR, WP_DIR, ATLAS_DIR, BIBLE_DIR, VAULT_DIR, NCD_DIR):
        os.makedirs(d, exist_ok=True)

    if mode in ("eu", "nl"):
        import zipfile
        registry = EU_REGISTRY if mode == "eu" else EU_REGISTRY[:3]
        base = os.path.dirname(os.path.abspath(__file__))
        suite_root = os.path.join(base, "eu_suite")
        zip_dir = os.path.join(base, "bank_zips")
        os.makedirs(zip_dir, exist_ok=True)
        print(f"Generating full document suites + per-bank ZIPs ({mode}) ...\n")
        for slug, display in registry:
            bank_dir = os.path.join(suite_root, _safe(display))
            os.makedirs(bank_dir, exist_ok=True)
            # point every builder at this bank's folder
            OUTPUT_DIR = WP_DIR = ATLAS_DIR = BIBLE_DIR = VAULT_DIR = NCD_DIR = bank_dir
            prof = load_profile(slug)
            paths = [
                build_manual(slug, display, prof),
                build_welcome_pack(slug, display, prof),
                build_topology_atlas(slug, display, prof),
                build_bible(slug, display, prof),
                build_vault_pack(slug, display, prof),
                build_ncd_pack(slug, display, prof),
            ]
            zpath = os.path.join(zip_dir, f"{_safe(display)}_KoreNet_Document_Pack.zip")
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
                for p in paths:
                    z.write(p, os.path.basename(p))
            print(f"  {display}")
            for p in paths:
                print(f"    {os.path.basename(p):58} {os.path.getsize(p)/1024:5.0f} KB")
            print(f"    -> ZIP: {os.path.basename(zpath):54} {os.path.getsize(zpath)/1024:5.0f} KB\n")
        return

    if mode == "africa":
        import zipfile
        base = os.path.dirname(os.path.abspath(__file__))
        suite_root = os.path.join(base, "africa_suite")
        zip_root = os.path.join(base, "bank_zips")
        os.makedirs(zip_root, exist_ok=True)
        with open(INDEX_PATH, encoding="utf-8") as f:
            d = json.load(f)
        entries = d.get("correspondents", d) if isinstance(d, dict) else d
        items = list(entries.values()) if isinstance(entries, dict) else entries
        bicmap = committed_bic_map()
        grand = 0
        for cc in AFRICA_COUNTRIES:
            banks = enumerate_country_banks(items, cc)
            czip = os.path.join(zip_root, cc)
            os.makedirs(czip, exist_ok=True)
            print(f"=== {cc}: {len(banks)} banks ===")
            for bic, name in banks:
                slug = bicmap.get(str(bic).upper())
                if slug:
                    prof = load_profile(slug)
                    display = prof.get("bankName", name)
                else:
                    prof = africa_base(cc)
                    prof["bankCode"] = bic
                    prof["bankName"] = name
                    prof["swiftCode"] = bic
                    prof["_brand"] = AFRICA_META[cc]["brand"]
                    prof["_source"] = "PROVISIONING (correspondent index)"
                    slug = str(bic).lower()
                    display = name
                bank_dir = os.path.join(suite_root, cc, _safe(str(bic)))
                os.makedirs(bank_dir, exist_ok=True)
                OUTPUT_DIR = WP_DIR = ATLAS_DIR = BIBLE_DIR = VAULT_DIR = NCD_DIR = bank_dir
                paths = [
                    build_manual(slug, display, prof),
                    build_welcome_pack(slug, display, prof),
                    build_topology_atlas(slug, display, prof),
                    build_bible(slug, display, prof),
                    build_vault_pack(slug, display, prof),
                    build_ncd_pack(slug, display, prof),
                ]
                zbase = _safe(display)
                if str(bic).lower() not in zbase.lower():
                    zbase = f"{zbase}_{bic}"
                zpath = os.path.join(czip, f"{zbase}_KoreNet_Document_Pack.zip")
                with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
                    for p in paths:
                        z.write(p, os.path.basename(p))
                grand += 1
            print(f"  -> {len(banks)} ZIPs in bank_zips/{cc}\n")
        print(f"TOTAL banks zipped: {grand}")
        return

    results = []
    for slug, display in REGISTRY:
        prof = load_profile(slug)
        path = build_manual(slug, display, prof)
        kb = os.path.getsize(path) / 1024
        results.append((display, os.path.basename(path), kb, prof.get("_source", "-")))
    print(f"Generated {len(results)} manuals into {OUTPUT_DIR}\n")
    for display, fname, kb, src in results:
        tag = "config" if src.startswith("COMMITTED") else "provisioning"
        print(f"  [{tag:12}] {fname}  ({kb:.0f} KB)")


if __name__ == "__main__":
    main()
