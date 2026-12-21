#!/usr/bin/env python3
"""
KoreNet x Standard Bank of South Africa
Integration, Operations & Technicians Manual / Handbook generator.

Single source PDF covering:
  - Part A: Integration architecture (ISO 20022 H2H, OAuth, rails, ledger sync)
  - Part B: Operations manual (SLAs, settlement windows, reconciliation, runbooks)
  - Part C: Technicians handbook (config, env vars, deployment, troubleshooting)

Branded Kore Nation PDF. Compatible with legacy fpdf 1.7.2 and fpdf2.
"""

import os
from datetime import datetime, timezone

from fpdf import FPDF

# ----------------------------------------------------------------- brand colors
KORE_NAVY = (0, 21, 63)
KORE_GOLD = (196, 164, 105)
KORE_DARK = (30, 30, 30)
KORE_GRAY = (100, 100, 100)
KORE_LIGHT_BG = (245, 245, 250)
KORE_WHITE = (255, 255, 255)
KORE_ACCENT = (0, 82, 136)
SB_BLUE = (0, 51, 160)  # Standard Bank primary brand blue

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))
VERSION = "v7.7.7"
DOC_REF = "KN-SBZA-MANUAL-20260622-001"


class SBManual(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=22)
        self.alias_nb_pages()

    # ---------------------------------------------------------------- chrome
    def header(self):
        if self.page_no() == 1:
            return
        self.set_fill_color(*KORE_NAVY)
        self.rect(0, 0, 210, 18, "F")
        self.set_fill_color(*SB_BLUE)
        self.rect(0, 16, 210, 2, "F")
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*KORE_WHITE)
        self.set_xy(10, 5)
        self.cell(120, 8, f"KORENET  x  STANDARD BANK  |  INTEGRATION & OPS MANUAL {VERSION}", 0, 0, "L")
        self.cell(70, 8, "CONFIDENTIAL", 0, 0, "R")
        self.ln(16)

    def footer(self):
        self.set_y(-18)
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.5)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(*KORE_GRAY)
        self.cell(95, 5, "Kore Collective Pty Ltd  |  Reg: 2020/118214/07", 0, 0, "L")
        self.cell(95, 5, f"Page {self.page_no()}/{{nb}}", 0, 0, "R")

    # ---------------------------------------------------------------- helpers
    def part_divider(self, letter, title, subtitle):
        self.add_page()
        self.set_fill_color(*KORE_NAVY)
        self.rect(0, 60, 210, 80, "F")
        self.set_fill_color(*SB_BLUE)
        self.rect(0, 60, 210, 3, "F")
        self.set_xy(0, 78)
        self.set_font("Helvetica", "B", 40)
        self.set_text_color(*KORE_GOLD)
        self.cell(0, 20, f"PART {letter}", 0, 1, "C")
        self.set_font("Helvetica", "B", 22)
        self.set_text_color(*KORE_WHITE)
        self.cell(0, 14, title, 0, 1, "C")
        self.set_font("Helvetica", "", 12)
        self.set_text_color(*KORE_GOLD)
        self.set_xy(0, 124)
        self.cell(0, 8, subtitle, 0, 1, "C")

    def section_title(self, num, title):
        if self.get_y() > 235:
            self.add_page()
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(*KORE_NAVY)
        self.cell(0, 11, f"{num}  {title}", 0, 1, "L")
        self.set_draw_color(*KORE_GOLD)
        self.set_line_width(0.8)
        self.line(10, self.get_y(), 130, self.get_y())
        self.ln(5)

    def sub_title(self, title):
        if self.get_y() > 250:
            self.add_page()
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(*KORE_ACCENT)
        self.cell(0, 8, title, 0, 1, "L")
        self.ln(1)

    def body(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*KORE_DARK)
        self.multi_cell(0, 5.4, text)
        self.ln(2.5)

    def bullet(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*KORE_DARK)
        x = self.get_x()
        self.cell(6, 5.2, chr(149))
        self.multi_cell(0, 5.2, text)
        self.set_x(x)

    def kv(self, key, value):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*KORE_DARK)
        self.cell(70, 6, f"{key}")
        self.set_font("Helvetica", "", 10)
        self.multi_cell(0, 6, str(value))

    def info_box(self, title, text, color=KORE_ACCENT):
        self.ln(1)
        self.set_font("Helvetica", "", 9)
        # estimate height
        lines = max(1, int(len(text) / 95) + text.count("\n") + 1)
        h = 11 + lines * 4.8
        if self.get_y() + h > 270:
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
        self.multi_cell(180, 4.8, text)
        self.set_y(y + h + 3)

    def code_box(self, title, lines):
        n = len(lines)
        h = 10 + n * 4.6
        if self.get_y() + h > 272:
            self.add_page()
        y = self.get_y()
        self.set_fill_color(245, 246, 250)
        self.set_draw_color(*SB_BLUE)
        self.set_line_width(0.3)
        self.rect(12, y, 186, h, "DF")
        self.set_xy(16, y + 3)
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(*SB_BLUE)
        self.cell(0, 5, title, 0, 1)
        self.set_font("Courier", "", 8)
        self.set_text_color(*KORE_DARK)
        for ln in lines:
            self.set_x(16)
            self.cell(0, 4.6, ln[:98], 0, 1)
        self.set_y(y + h + 3)

    def table(self, headers, rows, widths):
        if self.get_y() + 10 + len(rows) * 6 > 275:
            self.add_page()
        self.set_font("Helvetica", "B", 8.5)
        self.set_fill_color(*KORE_NAVY)
        self.set_text_color(*KORE_WHITE)
        for h, w in zip(headers, widths):
            self.cell(w, 7, h, 1, 0, "C", True)
        self.ln()
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(*KORE_DARK)
        fill = False
        for row in rows:
            if self.get_y() > 270:
                self.add_page()
                self.set_font("Helvetica", "B", 8.5)
                self.set_fill_color(*KORE_NAVY)
                self.set_text_color(*KORE_WHITE)
                for h, w in zip(headers, widths):
                    self.cell(w, 7, h, 1, 0, "C", True)
                self.ln()
                self.set_font("Helvetica", "", 8.5)
                self.set_text_color(*KORE_DARK)
            self.set_fill_color(*(KORE_LIGHT_BG if fill else KORE_WHITE))
            for cell, w in zip(row, widths):
                self.cell(w, 6, str(cell), 1, 0, "L", True)
            self.ln()
            fill = not fill
        self.ln(3)


def build():
    pdf = SBManual()

    # ============================================================ COVER
    pdf.add_page()
    pdf.set_fill_color(*KORE_NAVY)
    pdf.rect(0, 0, 210, 297, "F")
    pdf.set_fill_color(*SB_BLUE)
    pdf.rect(0, 70, 210, 4, "F")
    pdf.rect(0, 150, 210, 4, "F")
    pdf.set_xy(0, 30)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(0, 8, "KORE NATION  -  SOVEREIGN SETTLEMENT STACK", 0, 1, "C")
    pdf.set_xy(0, 86)
    pdf.set_font("Helvetica", "B", 30)
    pdf.set_text_color(*KORE_WHITE)
    pdf.cell(0, 14, "STANDARD BANK", 0, 1, "C")
    pdf.cell(0, 14, "INTEGRATION", 0, 1, "C")
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(0, 12, "Operations & Technicians Manual", 0, 1, "C")
    pdf.set_xy(0, 162)
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(*KORE_WHITE)
    pdf.cell(0, 8, "The Standard Bank of South Africa Limited  -  SWIFT: SBZAZAJJ", 0, 1, "C")
    pdf.cell(0, 8, "ISO 20022 Host-to-Host  |  SARB / SAMOS  |  PASA Real-Time Clearing", 0, 1, "C")
    pdf.set_xy(0, 250)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*KORE_GOLD)
    pdf.cell(0, 6, f"Document Ref: {DOC_REF}    Version: {VERSION}", 0, 1, "C")
    pdf.set_text_color(200, 200, 210)
    pdf.cell(0, 6, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", 0, 1, "C")
    pdf.cell(0, 6, "CLASSIFICATION: CONFIDENTIAL - TIER 1 INSTITUTIONAL", 0, 1, "C")

    # ============================================================ TOC
    pdf.add_page()
    pdf.section_title("", "Table of Contents")
    toc = [
        ("PART A", "INTEGRATION ARCHITECTURE", True),
        ("A1", "Bank Profile & Identity", False),
        ("A2", "Integration Topology & Edge Routing", False),
        ("A3", "ISO 20022 Host-to-Host (H2H) API", False),
        ("A4", "OAuth2 Authentication & LICK Sealing", False),
        ("A5", "Payment Rails & Settlement Types", False),
        ("A6", "Ledger Synchronisation", False),
        ("PART B", "OPERATIONS MANUAL", True),
        ("B1", "Settlement Windows & Cut-off Times", False),
        ("B2", "Posting SLAs & Approval Thresholds", False),
        ("B3", "Sentinel Risk Controls", False),
        ("B4", "Reconciliation & Ops Packs", False),
        ("B5", "Runbooks & Confirmation Gate", False),
        ("B6", "Escalation & Error Routing", False),
        ("PART C", "TECHNICIANS HANDBOOK", True),
        ("C1", "Configuration Files Reference", False),
        ("C2", "Environment Variables & Secrets", False),
        ("C3", "Deployment & Health Verification", False),
        ("C4", "Troubleshooting Playbook", False),
        ("C5", "Artefact Templates & Branding", False),
        ("C6", "Compliance & Prohibited Routes", False),
    ]
    pdf.ln(2)
    for ref, title, is_part in toc:
        if is_part:
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(*SB_BLUE)
            pdf.cell(0, 7, f"{ref}   {title}", 0, 1)
        else:
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(*KORE_DARK)
            pdf.cell(18, 6, ref, 0, 0)
            pdf.cell(0, 6, title, 0, 1)

    # ============================================================ PART A
    pdf.part_divider("A", "Integration Architecture", "ISO 20022 H2H  -  Edge Routing  -  Ledger Sync")

    pdf.add_page()
    pdf.section_title("A1", "Bank Profile & Identity")
    pdf.body(
        "Standard Bank of South Africa Limited is integrated into the KoreNet sovereign settlement "
        "stack as a Tier-1 institutional counterparty using a config-only architecture. No code "
        "changes are required to onboard or amend this bank profile - all behaviour is driven by "
        "the YAML bank profile and settlement configuration."
    )
    pdf.table(
        ["Attribute", "Value"],
        [
            ["Bank Code", "STANDARD_BANK"],
            ["Legal Name", "The Standard Bank of South Africa Limited"],
            ["Registration", "1962/000738/06"],
            ["SWIFT / BIC", "SBZAZAJJ"],
            ["Onboarding BIC route", "GET /api/v1/onboarding/SBZAZAJJ"],
            ["Branch Code (default)", "051001"],
            ["Jurisdiction / Regulator", "ZA / SARB"],
            ["Base Currency", "ZAR"],
            ["Ledger Model", "NOSTRO_VOSTRO (IFRS)"],
            ["Compliance Tier", "TIER_1_INSTITUTIONAL"],
            ["LICK Variant", "sovereign"],
            ["Operational Treasury Acct", "051001645723"],
        ],
        [70, 120],
    )
    pdf.info_box(
        "Config-Only Onboarding",
        "Source of truth: config/banks/standard-bank.yaml and "
        "config/settlement/bank-install-package/examples/za/standard-bank-settlement.yaml. "
        "Adding currencies, rails, or thresholds is a YAML edit + redeploy - never a code change.",
    )

    pdf.section_title("A2", "Integration Topology & Edge Routing")
    pdf.body(
        "Outbound payment instructions flow from the KoreNet API (korenet-api) through the sovereign "
        "stack to the Standard Bank edge gateway. Inbound credit notifications and acknowledgements "
        "return via the same edge for UETR correlation and ledger posting."
    )
    pdf.code_box(
        "Edge & API routing",
        [
            "KoreNet API base    : https://api.korenet.cloud",
            "SB Edge base        : https://standardbank.edge.korenet.cloud",
            "Edge nginx config   : config/edge-routing/nginx-edge-standardbank-sa.conf",
            "Dispatch channel    : STANDARD_BANK_H2H (FOURONE7_DISPATCH_CHANNEL)",
            "Sovereign stack     : StandardBankApi__UseSovereignStack = true",
            "SwiftNet endpoint    : http://koreswiftnet.korenet.svc.cluster.local:8080",
        ],
    )
    pdf.body(
        "Flow: korenet-api -> sovereign stack (LICK auth) -> SB edge gateway -> Standard Bank "
        "Host-to-Host ISO 20022 endpoint -> SARB SAMOS / PASA RTC -> ACK + UETR status callback "
        "-> ULL / UBL / CoreLedger posting."
    )

    pdf.section_title("A3", "ISO 20022 Host-to-Host (H2H) API")
    pdf.body(
        "Standard Bank live ISO 20022 H2H is enabled (StandardBankApi__Iso20022Live=true). Payment "
        "initiation uses pain.001 messages; status is polled by UETR. Multi-leg intra-company "
        "liquidity batches are dispatched via the KoreNet H2H liquidity-batch route."
    )
    pdf.table(
        ["Function", "Endpoint / Path"],
        [
            ["Auth (token)", "https://identity.standardbank.co.za/oauth2/token"],
            ["H2H initiate (pain.001)", "/host-to-host/iso20022/pain001"],
            ["H2H status (by UETR)", "/host-to-host/iso20022/status/{uetr}"],
            ["Scopes", "payments accounts host_to_host"],
            ["Liquidity batch (KoreNet)", "/api/v1/standardbank/iso20022/h2h/liquidity-batch"],
        ],
        [60, 130],
    )
    pdf.code_box(
        "H2H liquidity-batch payload (illustrative)",
        [
            "POST /api/v1/standardbank/iso20022/h2h/liquidity-batch",
            "{",
            '  "runbookId": "RB-STANDARD-BANK-OP-TREASURY-H2H-...",',
            '  "correlationId": "<uuid>",',
            '  "sourceAccount": "051001645723",',
            '  "sourceAccountName": "Kore Collective Pty Ltd",',
            '  "feeBearer": "OUR",',
            '  "transfers": [ { "sequence": 1, "beneficiaryName": "...",',
            '     "accountNumber": "...", "amount": "...", "currency": "ZAR",',
            '     "accountType": "Cheque", "branchCode": "051001" } ],',
            '  "waitForAcks": true, "ackTimeoutSeconds": 300',
            "}",
        ],
    )
    pdf.info_box(
        "Fail-Closed Guard",
        "Live H2H dispatch requires STANDARD_BANK_ISO20022_LIVE=1. If unset, the orchestrator "
        "raises and refuses to transmit - there is no silent simulation fallback.",
        color=SB_BLUE,
    )

    pdf.section_title("A4", "OAuth2 Authentication & LICK Sealing")
    pdf.body(
        "Every H2H call carries two layers of trust: (1) Standard Bank OAuth2 client-credentials "
        "token from the identity endpoint with the host_to_host scope, and (2) KoreNet LICK "
        "sovereign HMAC sealing of the request body with a per-correlation key and X-Correlation-Id "
        "header. Evidence is sealed per phase for the audit trail."
    )
    pdf.bullet("OAuth2: client-credentials grant, scopes = payments accounts host_to_host.")
    pdf.bullet("LICK: warmup_sovereign_api_auth() returns the HMAC key; use_lick=true on dispatch.")
    pdf.bullet("Headers: X-Correlation-Id propagated end-to-end for reconciliation.")
    pdf.bullet("Secrets resolved via Workload Identity + Key Vault - never hardcoded.")
    pdf.ln(2)

    pdf.section_title("A5", "Payment Rails & Settlement Types")
    pdf.table(
        ["Rail", "Settlement", "Cut-off", "Max Amount (ZAR)", "Fee"],
        [
            ["REAL_TIME / RTC", "Real-time", "23:59", "5,000,000", "0"],
            ["EFT", "Same-day", "16:00", "100,000,000", "R25"],
            ["RTGS", "Real-time", "17:00", "999,999,999,999", "R600 + 0.001%"],
            ["SWIFT", "T+1", "14:00", "999,999,999,999", "R450 + 0.0015%"],
            ["SWIFT gpi", "Same-day", "16:00", "-", "tracked UETR"],
        ],
        [40, 32, 22, 56, 40],
    )

    pdf.section_title("A6", "Ledger Synchronisation")
    pdf.body(
        "Posting events fan out to all sovereign ledgers in real time. Both debit and credit "
        "visibility are enabled with UETR tracking on the hub node."
    )
    pdf.bullet("Ledger sync targets: ULL, UBL, CoreLedger, KoreLedger, TreasuryLedger, "
               "ComplianceLedger, BeneficiaryLedger.")
    pdf.bullet("Reconciliation mode: REAL_TIME (NOSTRO_VOSTRO, IFRS).")
    pdf.bullet("Hub node: uetrTracking=true, creditVisibility=true, debitVisibility=true.")
    pdf.bullet("Sync flags: ullSync, balkSync, masterVaultSync, ledgerInventoryRouting.")

    # ============================================================ PART B
    pdf.part_divider("B", "Operations Manual", "SLAs  -  Reconciliation  -  Runbooks  -  Escalation")

    pdf.add_page()
    pdf.section_title("B1", "Settlement Windows & Cut-off Times")
    pdf.table(
        ["Window", "Start", "End", "Days"],
        [
            ["SARB_SAMOS", "07:00", "17:00", "Mon-Fri"],
            ["REAL_TIME_CLEARING", "00:00", "23:59", "Mon-Sun"],
            ["AFRICA_CORRESPONDENT", "08:00", "16:00", "Mon-Fri"],
            ["ICBC_CHANNEL", "02:00", "14:00", "Mon-Fri"],
        ],
        [70, 30, 30, 60],
    )
    pdf.info_box(
        "Timezone",
        "All windows are Africa/Johannesburg (SAST, UTC+2). Domestic standard SLA PT2H / express "
        "PT30M (cut-off 16:30); international standard P1D / express PT4H (cut-off 14:30).",
    )

    pdf.section_title("B2", "Posting SLAs & Approval Thresholds")
    pdf.body("Credit GL posting rules gate high-value flows behind approval thresholds:")
    pdf.table(
        ["Transaction Type", "GL Code", "Approval", "Threshold (ZAR)"],
        [
            ["SWIFT_INCOMING", "GL-STD-CR-SWIFT", "Required", "20,000,000"],
            ["EFT_INCOMING", "GL-STD-CR-EFT", "No", "0"],
            ["RTGS_INCOMING", "GL-STD-CR-RTGS", "Required", "10,000,000"],
            ["CORRESPONDENT", "GL-STD-CR-CORR", "Required", "30,000,000"],
            ["ICBC_CHANNEL", "GL-STD-CR-ICBC", "Required", "50,000,000"],
        ],
        [50, 45, 30, 65],
    )
    pdf.table(
        ["Settlement guard", "Limit (ZAR)"],
        [
            ["Auto-posting limit", "150,000,000"],
            ["Manual review threshold", "300,000,000"],
            ["Dual-approval threshold", "750,000,000"],
        ],
        [95, 95],
    )

    pdf.section_title("B3", "Sentinel Risk Controls")
    pdf.body("Sentinel enforces transaction, velocity and alert tier limits with KRPT triggers.")
    pdf.table(
        ["Control", "Value (ZAR / count)"],
        [
            ["Single transaction limit", "1,000,000,000"],
            ["Daily aggregate", "5,000,000,000"],
            ["Weekly aggregate", "25,000,000,000"],
            ["Monthly aggregate", "100,000,000,000"],
            ["Max txns / hour", "150"],
            ["Max txns / day", "750"],
            ["Max unique recipients", "75"],
        ],
        [95, 95],
    )
    pdf.body("Alert tiers: T1 R2m, T2 R20m, T3 R100m, T4 R250m.")
    pdf.body(
        "KRPT triggers: AMOUNT_EXCEEDS_TIER4, VELOCITY_BREACH, NEW_BENEFICIARY_HIGH_VALUE, "
        "CROSS_BORDER_HIGH_VALUE, SANCTIONS_NEAR_MATCH, CORRESPONDENT_UNUSUAL_PATTERN, "
        "ICBC_CHANNEL_HIGH_VALUE."
    )

    pdf.section_title("B4", "Reconciliation & Ops Packs")
    pdf.body(
        "Reconciliation runs in REAL_TIME. Where transactions require counterparty confirmation, an "
        "Ops Pack is staged (DRAFT_ONLY / STAGED_NOT_SENT) for Standard Bank Treasury Operations."
    )
    pdf.bullet("Ops Pack ID format: OPS-PACK-SBZA-YYYYMMDD-NNN.")
    pdf.bullet("Attachments: ReconciliationReport_SBZA.pdf, RemediationMatrix_SBZA.csv, "
               "TransactionList_SBZA.xlsx.")
    pdf.bullet("Required actions: CONFIRM_TRANSACTIONS, PROVIDE_MISSING_REFS, APPROVE_REMEDIATION.")
    pdf.bullet("Acknowledgement SLA: 24 hours from notification.")
    pdf.info_box(
        "Read-Only by Default",
        "MCP observability tools provide READ access to settlement totals, pending queue, "
        "reconciliation and exception summaries. No write to payment/ledger state occurs without "
        "an explicit confirmed runbook.",
    )

    pdf.section_title("B5", "Runbooks & Confirmation Gate")
    pdf.body(
        "All state-changing operations run through the runbook executor. The exact confirmation "
        "phrase must match or the call is rejected and an audit event is published."
    )
    pdf.code_box(
        "Confirmation gate",
        [
            "CONFIRM RUNBOOK EXECUTION: <runbookId>",
            "",
            "Example registered runbook:",
            "RB-STANDARD-BANK-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603",
            "  title : Standard Bank Operational Treasury H2H Intra-company Liquidity",
            "  channel: STANDARD_BANK_H2H   feeBearer: OUR",
        ],
    )
    pdf.bullet("Disable switch env: RUNBOOK_DISABLE_STANDARD_BANK_OP_TREASURY_H2H_... = true.")
    pdf.bullet("Evidence: deployments/sovereign_evidence/kip_standard_bank/KIP-STD-...")

    pdf.section_title("B6", "Escalation & Error Routing")
    pdf.body("Every caught error is logged as structured JSON and published to its mapped topic.")
    pdf.table(
        ["Error Category", "Service Bus Topic"],
        [
            ["Payment-related", "korenet-payment-errors"],
            ["Settlement-related", "korenet-settlement-errors"],
            ["Compliance", "korenet-compliance-errors"],
            ["Infrastructure / network", "korenet-infrastructure-errors"],
            ["Vault / auth / token", "korenet-vault-errors"],
        ],
        [95, 95],
    )
    pdf.bullet("Events carry correlationId, severity, source, timestamp.")
    pdf.bullet("Operational alerts post to Teams via Graph; uncertainty -> human review.")

    # ============================================================ PART C
    pdf.part_divider("C", "Technicians Handbook", "Config  -  Env Vars  -  Deploy  -  Troubleshoot")

    pdf.add_page()
    pdf.section_title("C1", "Configuration Files Reference")
    pdf.table(
        ["Purpose", "Path"],
        [
            ["Bank profile", "config/banks/standard-bank.yaml"],
            ["Settlement config", "config/settlement/.../za/standard-bank-settlement.yaml"],
            ["Account config", "config/accounts/standard-bank.yaml"],
            ["Edge routing", "config/edge-routing/nginx-edge-standardbank-sa.conf"],
            ["Sovereign config", "deployments/sovereign_configs/sov-standard-bank.json"],
            ["Vault pairing", "config/vaults/bryan-maiden-standard-treasury-pairing.yaml"],
            ["Ops pack draft", "artifacts/.../ops_pack_standard_bank.json"],
        ],
        [55, 135],
    )

    pdf.section_title("C2", "Environment Variables & Secrets")
    pdf.code_box(
        "Standard Bank API env (korenet-api deployment)",
        [
            "STANDARD_BANK_ISO20022_LIVE          = true",
            "StandardBankApi__Iso20022Live        = true",
            "StandardBankApi__AuthUrl             = https://identity.standardbank.co.za/oauth2/token",
            "StandardBankApi__EdgeBaseUrl         = https://standardbank.edge.korenet.cloud",
            "StandardBankApi__Iso20022Scope       = payments accounts host_to_host",
            "StandardBankApi__Iso20022InitiatePath= /host-to-host/iso20022/pain001",
            "StandardBankApi__Iso20022StatusPath  = /host-to-host/iso20022/status/{uetr}",
            "StandardBankApi__UseSovereignStack   = true",
            "STANDARD_BANK_OPERATIONAL_TREASURY_ACCOUNT = 051001645723",
            "FOURONE7_DISPATCH_CHANNEL            = STANDARD_BANK_H2H",
            "FOURONE7_REQUIRE_SOVEREIGN_STACK     = true",
        ],
    )
    pdf.info_box(
        "Secrets via Key Vault only",
        "STANDARD_BANK_PORTAL_CREDENTIALS_UPLOAD_TOKEN is read from secret "
        "korenet-secrets/standard-bank-portal-credentials-upload-token via the CSI driver / "
        "Workload Identity. Never echo secrets in workflows or logs.",
        color=SB_BLUE,
    )

    pdf.section_title("C3", "Deployment & Health Verification")
    pdf.code_box(
        "Verification commands",
        [
            "# Onboarding record by BIC",
            "GET /api/v1/onboarding/SBZAZAJJ",
            "",
            "# Pod / rollout health",
            "kubectl get pods -n korenet | findstr korenet-api",
            "kubectl rollout status deploy/korenet-api -n korenet",
            "",
            "# Endpoint wiring (service has ready addresses)",
            "kubectl get endpoints korenet-api -n korenet",
        ],
    )
    pdf.bullet("Confirm StandardBankApi__* env present on the running korenet-api pod.")
    pdf.bullet("Confirm SB edge host resolves and TLS terminates at the edge gateway.")
    pdf.bullet("Confirm koreswiftnet service reachable for SWIFT lanes.")

    pdf.section_title("C4", "Troubleshooting Playbook")
    pdf.table(
        ["Symptom", "Likely Cause", "Action"],
        [
            ["H2H dispatch refuses", "LIVE flag unset", "Set STANDARD_BANK_ISO20022_LIVE=1"],
            ["401 from SB identity", "OAuth scope/secret", "Check scope + Key Vault token"],
            ["UETR status not found", "Status path/UETR", "Verify status path + UETR value"],
            ["Posting stuck pending", "Approval threshold", "Action approval per B2 table"],
            ["Recon mismatch", "Missing refs/UETR", "Stage Ops Pack, request refs"],
            ["Runbook rejected", "Phrase mismatch", "Use exact CONFIRM phrase"],
            ["Edge 502", "Edge gateway down", "Check nginx-edge config + pod"],
        ],
        [42, 48, 100],
    )
    pdf.info_box(
        "Golden Rule",
        "Never auto-correct or round money values. On validation error, fail explicitly and route "
        "the error to the mapped Service Bus topic with correlationId + severity.",
    )

    pdf.section_title("C5", "Artefact Templates & Branding")
    pdf.table(
        ["Artefact", "Template"],
        [
            ["Letterhead", "/templates/letterheads/standard_bank_letterhead.html"],
            ["Payment confirmation", "/templates/confirmations/standard_bank_payment_confirmation.html"],
            ["MT103", "/templates/swift/standard_bank_mt103.html"],
            ["Compliance certificate", "/templates/compliance/standard_bank_compliance_cert.html"],
            ["Logo", "/assets/logos/standard_bank_logo.svg"],
        ],
        [55, 135],
    )
    pdf.body("Brand: primary #0033A0, secondary #FFFFFF, font 'Standard Bank Sans, Arial'.")
    pdf.info_box(
        "Legal Disclaimer (artefact footer)",
        "The Standard Bank of South Africa Limited is a registered bank in South Africa "
        "(Reg. No. 1962/000738/06), an authorised financial services and registered credit "
        "provider. Documents are confidential and intended solely for the addressee. "
        "Non-SEPA source - artefacts must not be labelled SEPA.",
    )

    pdf.section_title("C6", "Compliance & Prohibited Routes")
    pdf.bullet("Frameworks: FATF, Basel III, FICA, POPIA, NCA.")
    pdf.bullet("Sanctions lists: OFAC_SDN, UN_CONSOLIDATED, EU_SANCTIONS, SARB_SANCTIONS, "
               "UK_SANCTIONS.")
    pdf.bullet("Blocked countries: KP, IR, SY, CU, VE, BY, RU.")
    pdf.bullet("Blocked transaction types: CRYPTO_DIRECT.")
    pdf.bullet("High-risk jurisdictions: AF, MM, YE, LY, SO, SS, CF.")
    pdf.ln(2)
    pdf.info_box(
        "Document Control",
        f"Ref {DOC_REF} | Version {VERSION} | Classification CONFIDENTIAL - TIER 1 INSTITUTIONAL. "
        "Derived from live KoreNet configuration. Review on any change to the bank profile, "
        "settlement config, or H2H endpoints.",
        color=SB_BLUE,
    )

    out_path = os.path.join(OUTPUT_DIR, "Standard_Bank_Integration_Ops_Technicians_Manual.pdf")
    pdf.output(out_path)
    return out_path


if __name__ == "__main__":
    path = build()
    size_kb = os.path.getsize(path) / 1024
    print(f"Generated: {path}")
    print(f"Size: {size_kb:.1f} KB")
