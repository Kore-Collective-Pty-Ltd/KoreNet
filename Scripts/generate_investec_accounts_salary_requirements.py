#!/usr/bin/env python3
"""
Investec Account Schedule & Salary-Run Requirements Pack
=========================================================

Generates:

  deliverables/investec-accounts-salary-requirements-<ts>/
    - Investec_Account_Schedule_Salary_Requirements_<ts>.pdf
    - execution_summary_<ts>.json

Contents:
  1. Investec Bank Limited (IVESZAJJ) account schedule - account number,
     name, type, ledger balance and credit line.
  2. Vault reconciliation - every vault bound to Investec, config-declared
     state vs live korenet_fabric balances, with findings.
  3. Requirements to run salaries (payroll) from the Investec corridor.

Canonical sources of truth:
  - config/accounts/_bank_accounts_investec.yaml      (bank-side accounts, credit lines)
  - config/accounts/investec.yaml                     (ledger accounts, limits, API channel)
  - config/accounts/_bank_accounts_standard-bank.yaml (SB bank-side accounts, credit lines)
  - config/accounts/standard-bank.yaml                (SB ledger accounts, limits)
  - config/vaults/investec-vault-pairing.yaml         (IVESZAJJ corridor pairing, rails)
  - config/vaults/emergency-payroll-sovereign-vault-pairing.yaml
                                                    (payroll hub/corridor chain, waypoints, fail-closed gates)
  - config/vaults/omega777-sa-nostro-estate.v1.yaml   (seeded balance, authority model)
  - config/runbooks/rb-payroll-settlement-dispatch-001.yaml
  - config/runbooks/rb-payroll-dual-signoff-batch-001.yaml
  - config/runbooks/rb-payroll-vault-prefund-multi-001.yaml
  - config/runbooks/rb-payroll-statutory-remittance-sars-labour-v1.yaml
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO = Path(__file__).resolve().parent.parent
TS = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = REPO / "deliverables" / f"investec-accounts-reconciled-{TS}"

BANK = {
    "bank_name": "Investec Bank Limited",
    "bank_reg": "1969/004763/06",
    "swift_bic": "IVESZAJJ",
    "swift_bic_11": "IVESZAJJXXX",
    "branch_code": "580105",
    "branch_name": "Sandton Corporate",
    "bank_address": "100 Grayston Drive, Sandton, Johannesburg, 2196, South Africa",
    "account_holder": "Kore Collective (Pty) Ltd - Investec Sovereign Corridor",
    "holder_reg": "2020/118214/07",
    "corridor_vault": "IVESZAJJ_CORRIDOR",
    "liquidity_pool": "POOL-IVESZAJJ",
}

# Bank-side accounts - config/accounts/_bank_accounts_investec.yaml
BANK_ACCOUNTS = [
    {
        "number": "50023258486",
        "name": "Investec Sovereign Treasury (FNB nostro held at Investec)",
        "account_id": "SOV-IVESZAJJ-50023258486",
        "type": "TREASURY (sovereign_treasury)",
        "balance": "10,000,000,000.00",
        "credit": "OVERDRAFT ZAR 500,000,000 (OD limit ZAR 50,000,000)",
    },
    {
        "number": "5002325848601",
        "name": "Investec Settlement ZAR",
        "account_id": "SOV-IVESZAJJ-SETTLEMENT-ZAR",
        "type": "SETTLEMENT",
        "balance": "-",
        "credit": "-",
    },
    {
        "number": "5002325848602",
        "name": "Investec Posting ZAR",
        "account_id": "SOV-IVESZAJJ-POSTING-ZAR",
        "type": "OPERATING (posting)",
        "balance": "-",
        "credit": "-",
    },
    {
        "number": "5002325848603",
        "name": "Investec Queue ZAR",
        "account_id": "SOV-IVESZAJJ-QUEUE-ZAR",
        "type": "OPERATING (queue)",
        "balance": "-",
        "credit": "-",
    },
    {
        "number": "50023258486",
        "name": "Investec Nostro ZAR",
        "account_id": "SOV-IVESZAJJ-NOSTRO-ZAR",
        "type": "OPERATING (nostro)",
        "balance": "shared position",
        "credit": "-",
    },
    {
        "number": "50023258486",
        "name": "Investec Vostro ZAR",
        "account_id": "SOV-IVESZAJJ-VOSTRO-ZAR",
        "type": "OPERATING (vostro)",
        "balance": "shared position",
        "credit": "-",
    },
    {
        "number": "50023258486",
        "name": "Investec Suspense ZAR",
        "account_id": "SOV-IVESZAJJ-SUSPENSE-ZAR",
        "type": "SUSPENSE",
        "balance": "shared position",
        "credit": "-",
    },
    {
        "number": "50023258486",
        "name": "Investec Corresponding ZAR",
        "account_id": "SOV-IVESZAJJ-CORRESPONDING-ZAR",
        "type": "CUSTODY (corresponding)",
        "balance": "shared position",
        "credit": "-",
    },
]

# Ledger accounts - config/accounts/investec.yaml
LEDGER_ACCOUNTS = [
    ["INV-TREASURY-ZAR", "Investec Bank Limited Treasury Account", "ASSET / TREASURY",
     "250,000", "25,000,000,000", "ZAR 500,000,000"],
    ["INV-SETTLEMENT-ZAR", "Investec Bank Limited Settlement Account", "ASSET / SETTLEMENT",
     "0", "25,000,000,000", "-"],
    ["INV-NOSTRO-ZAR", "Investec Bank Limited Nostro Account", "NOSTRO / OPERATING",
     "250,000", "25,000,000,000", "ZAR 500,000,000"],
    ["INV-ESCROW-ZAR", "Investec Bank Limited Escrow Account", "LIABILITY / ESCROW",
     "0", "5,000,000,000", "-"],
]

# Vault reconciliation — config-declared vaults vs live korenet_fabric
# (queried 2026-10-21: public.vaults / public."Vaults" / public.vault_balances).
VAULT_RECON = [
    {
        "vault": "IVESZAJJ_CORRIDOR",
        "config": "settlement_corridor ACTIVE (investec-vault-pairing / emergency-payroll / activated-corridor)",
        "account": "50023258486",
        "live": "ZAR 0.00 | fabric.Vaults: LOCKED + QUARANTINED; public.vaults: unlocked TIER_A",
        "finding": "MIRROR CONFLICT + UNFUNDED — corridor locked/quarantined in EF mirror; "
                   "registry amendment v1.28 (100m corridor floor, 2026-10-21) not yet reflected",
    },
    {
        "vault": "kcsa_vault (KCSA Institutional Vault)",
        "config": "master_vault_nostro PAIRED, moved StdBank->Investec 2026-09-26",
        "account": "50023258486",
        "live": "ZAR 0.00 | fabric.Vaults: LOCKED + QUARANTINED, custodian Investec; "
                "VaultBalances mirror currency EUR (drift)",
        "finding": "LOCKED + CURRENCY DRIFT — mirror row EUR vs ZAR declared (2026-09-03 canonical import)",
    },
    {
        "vault": "OMEGA777-NOSTRO-IVESZAJJ-ZAR",
        "config": "nostro_vault PAIRED, OMEGA777 class, initial_balance ZAR 10B (owner instr. 2026-10-06)",
        "account": "50023258486",
        "live": "ZAR 10,000,000,000.00 | consistent across public.vaults, fabric.Vaults, vault_balances",
        "finding": "RECONCILED — SOVEREIGN_ASSERTED; live limits daily ZAR 1bn / perTx ZAR 400m / weekly ZAR 5bn",
    },
    {
        "vault": "OMEGA777-NOSTRO-IVESZAJJ-OWN-ZAR",
        "config": "memberVaults: Investec own-book (omega777-sa-nostro-estate)",
        "account": "-",
        "live": "ZAR 175,000,000.00 | in public.vaults + vault_balances; ABSENT from fabric.Vaults EF mirror",
        "finding": "MIRROR GAP — balance exists in sovereign vaults but not in the EF Vaults table",
    },
    {
        "vault": "OMEGA777-NOSTRO-IVESZAJJ-ZAR-NOMFC",
        "config": "wave2 nostro_vault REGISTERED, NOSTRO-INV-ZAR-002, OBSERVE_ONLY (no account asserted)",
        "account": "-",
        "live": "ZAR 0.00 | consistent; owner_id investec-bank-limited",
        "finding": "UNVERIFIED_AT_BANK by design — second NOMFC nostro ref, nothing asserted",
    },
    {
        "vault": "INVESTEC-NOSTRO-ZAR-POOL",
        "config": "POOL-IVESZAJJ liquidity pool (treasuryAccountId SOV-IVESZAJJ-50023258486)",
        "account": "50023258486",
        "live": "ZAR 10,000,000,000.00 | consistent",
        "finding": "RECONCILED",
    },
    {
        "vault": "INVESTEC-NOSTRO-ZAR-001",
        "config": "nostro_ref NOSTRO-INV-ZAR-001 (emergency-payroll / activated-corridor naming)",
        "account": "50023258486",
        "live": "ZAR 10,000,000,000.00 | consistent",
        "finding": "RECONCILED — duplicate position vs OMEGA777/ZAR-POOL on same account (see findings)",
    },
    {
        "vault": "INVESTEC-NOSTRO-50023258486",
        "config": "account-number-bound nostro vault",
        "account": "50023258486",
        "live": "ZAR 5,000,000,000.00 | consistent",
        "finding": "RECONCILED — third ZAR nostro position asserted on the same account",
    },
    {
        "vault": "INVESTEC-NOSTRO-MARJORIE-20B",
        "config": "Marjorie Bingham sweep nostro (referenced in KCSA move note 2026-09-26)",
        "account": "50023258486",
        "live": "ZAR 20,000,000,000.00 | consistent; compliance level blank in public.vaults",
        "finding": "RECONCILED — largest single position on the account; missing compliance tier in one table",
    },
    {
        "vault": "INVESTEC-NOSTRO-USD-001 / INVESTEC-NOSTRO-EUR-39",
        "config": "not in config registries",
        "account": "-",
        "live": "USD 5,000,000,000 / EUR 5,000,000,000 | in both vault tables",
        "finding": "UNDECLARED IN CONFIG — live multi-currency nostro vaults with no config source entry",
    },
    {
        "vault": "INVESTEC-SOVEREIGN-PERPETUAL-20251203",
        "config": "not in config registries",
        "account": "-",
        "live": "ZAR 1,000,000,000 | fabric.Vaults only; custodian korenet-treasury",
        "finding": "UNDECLARED IN CONFIG — live sovereign vault missing from config sources",
    },
    {
        "vault": "VAULT-INV-0001 … VAULT-INV-0033",
        "config": "not in config registries",
        "account": "-",
        "live": "33 x ZAR 0.00, TIER_A, KoreNet Custody",
        "finding": "EMPTY INVENTORY SHELLS — registered, unfunded",
    },
]

CSRB_RECON = {
    "paired_funded": 110,
    "revoked": 2,
    "revoked_ids": ["ALLOC-148 (Dr Nela)", "ALLOC-149 (Tyga)"],
    "declared_total_zar": "16,328,478,647,508",
    "finding": (
        "CSRB register claims PAIRED-FUNDED allocations totalling ~ZAR 16.33 TRILLION routed via the "
        "Investec corridor, basis 'fabric.Vaults live ledger balance covers award'. Live Investec-tagged "
        "positions are ~ZAR 58.18bn across 19 vaults - the register is a claims/allocation ledger, not a "
        "corridor balance, and the corridor position covers a small fraction of declared awards. "
        "Treat as beneficiary entitlement records, not spendable corridor liquidity."
    ),
}

RECON_FINDINGS = [
    "IVESZAJJ_CORRIDOR (the payroll settlement leg) is LOCKED + QUARANTINED with ZAR 0 in fabric.Vaults, "
    "vs unlocked TIER_A in public.vaults - mirror conflict; the 2026-10-21 corridor-seed-100m amendment "
    "(v1.28) is not reflected in live balances.",
    "kcsa_vault: LOCKED + QUARANTINED, ZAR 0; VaultBalances mirror currency EUR vs ZAR declared - the "
    "2026-09-03 canonical import currency drift noted in the payroll pairing comments.",
    "Seven distinct vaults assert ZAR positions on the single bank account 50023258486 "
    "(OMEGA777 10bn, ZAR-POOL 10bn, ZAR-001 10bn, MARJORIE-20B 20bn, 50023258486 5bn, corridor 0, kcsa 0) "
    "- ZAR ~55.18bn asserted against one FNB-nostro account. Vault-level positions are internal "
    "designations, not separate bank balances.",
    "OMEGA777-NOSTRO-IVESZAJJ-OWN-ZAR (ZAR 175m) is absent from the fabric.Vaults EF mirror - mirror gap.",
    "Live USD 5bn and EUR 5bn nostro vaults (INVESTEC-NOSTRO-USD-001 / -EUR-39) plus "
    "INVESTEC-SOVEREIGN-PERPETUAL-20251203 (ZAR 1bn) have no config registry entries - undeclared in config.",
    "Credit line figures differ across sources: facility ZAR 500m (creditLines.creditLineAmount) vs "
    "overdraft limit ZAR 50m (bank-side file + pairing) vs ledger overdraftAllowed ZAR 500m "
    "(config/accounts/investec.yaml). Bank-side file treats 500m as facility, 50m as drawable limit.",
    "Nostro reference naming drift: NOSTRO-INV-ZAR-001 (payroll + activated-corridor configs) vs "
    "FNB-NOSTRO-AT-INVESTEC-50023258486 (pairing + OMEGA777 configs) vs NOSTRO-INV-ZAR-002 (NOMFC wave2).",
    "Bank API channel: OAuth2 credentials issued into Key Vault but NOT activated by Investec "
    "(HTTP 401, probe 2026-09-28) - ledger puller fetch_statement path remains the only sync.",
    "CSRB: 110 PAIRED-FUNDED allocations ~ZAR 16.33T vs ~ZAR 58.18bn live Investec positions; "
    "2 allocations REVOKED-OWNER-DIRECTIVE-20260929 (ALLOC-148, ALLOC-149).",
    "FNB_ZAR_NOMFC_PRIMARY (payroll origin hub) live fabric balance ZAR 0 - any payroll prefund leg "
    "fails closed on insufficient_payroll_funds until the hub is funded.",
]

INVESTEC_REQUIREMENTS = [
    ("Funding / prefund",
     "Salaries are funded hub-to-corridor: FNB_ZAR_NOMFC_PRIMARY (FNB 62792142095, sole signatory "
     "Bryan Wayne Maiden) -> IVESZAJJ_CORRIDOR (account 50023258486), T+0, prefund_mode PAYROLL_TOTAL. "
     "Runbook RB-PAYROLL-VAULT-PREFUND-MULTI-001 prefunds the payroll vault set; insufficient_payroll_funds fails closed."),
    ("Corridor state",
     "IVESZAJJ_CORRIDOR must be ACTIVE and provisioned (pairing INVESTEC-VAULT-PAIRING-001 / "
     "EMERGENCY-PAYROLL-SOVEREIGN-VAULT-001). Gates require_hub_active and require_corridor_provisioned; "
     "corridor_not_provisioned / hub_not_active fail closed. Liquidity pool POOL-IVESZAJJ; overdraft headroom ZAR 50,000,000."),
    ("Instruction rails",
     "KoreNet holds no direct SAMOS/RTGS access on this account. Instructions execute via FNB: "
     "FNB_BOOK_TRANSFER or SAMOS_RTGS on FNB's instruction (account owner FIRNZAJJ, venue IVESZAJJ), or SWIFT. "
     "Investec venue rails RTGS/EFT apply downstream only."),
    ("Bank API channel",
     "Open-banking channel https://openapi.investec.com/za/pb/v1 uses OAuth2 client credentials held in "
     "Key Vault koreconfigsa (investec-client-id / -secret / -api-key). Probe 2026-09-28: endpoint live, "
     "credentials issued but NOT yet activated by Investec (HTTP 401). Until activation, dispatch is via the "
     "FNB channel with prepared instruction packs executed by an authorised human at the bank."),
    ("Payroll roster",
     "Roster from CRM via EmergencyPayrollCrmClient.fetch_payroll_roster_from_crm(payable_only=true), or an "
     "owner-approved roster file (PAYROLL_TRIAL_ROSTER_FILE). Payable rule: destinationAccountNumber present "
     "AND amount > 0. employee_account_mismatch fails closed. Current approved set: "
     "deployments/payroll_settlement/approved-resend-roster-2026-10.json."),
    ("Governance gate",
     "Money movement is gated: runbook confirmation phrase + PNR preflight + execution intent envelope + "
     "kill-switch disarmed. Dispatch runbook RB-PAYROLL-SETTLEMENT-DISPATCH-001 (movesMoney=true) creates "
     "per-employee escrow locks (OmniversalEscrowGlobal, chainId 7777) and stops at "
     "INITIATED_AWAITING_BANK_CONFIRMATION."),
    ("Dual sign-off",
     "Release requires Treasury_Signer + Legal_Signer via RB-PAYROLL-DUAL-SIGNOFF-BATCH-001 - distinct human "
     "identities, AutoApprove=false hard-enforced server-side, LICK HMAC-SHA256 signatures, per-escrow "
     "idempotency markers. missing_quorum_approval fails closed."),
    ("Authorisers",
     "CEO Bryan Maiden and CFO Zaheer Sheikh (investec-vault-pairing.yaml authorisers). Sole signatory on "
     "the FNB payroll origin account: Bryan Wayne Maiden."),
    ("Bank acknowledgement",
     "Waypoint chain requires BANK_CHANNEL_ACK (KIP.Agent ack-chain-validate) and MT199 advice before/after "
     "dispatch; missing_bank_ack and standard_bank_not_reconciled fail closed. Final credit is never "
     "auto-confirmed by an agent."),
    ("Statutory remittance",
     "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1: live EMP201 PRN from SARS eFiling, UIF employer "
     "reference from DoL uFiling, maker-bound approved approval requests per leg, CEO+CFO approval. "
     "PAYE/UIF/SDL legs dispatch by EFT/eFiling from the funding vault."),
    ("Audit / evidence",
     "Per-employee UETR + MT103 composition, ledger fan-out (KORELEDGER, VAULTLEDGER, SETTLEMENTLEDGER, "
     "BANKLEDGER, REGULATORYLEDGER, BALKC), per-ledger reconciliation, KoreChain audit anchor "
     "(WP-AUDIT), evidence packs under deployments/payroll_settlement/, RUNBOOK_EXECUTION audit event + "
     "Teams alert (CRITICAL)."),
    ("Execution posture",
     "Payroll orchestration is AUTOMATED, PARALLEL_250 with failFast. Fail-closed conditions: "
     "insufficient_payroll_funds, employee_account_mismatch, missing_quorum_approval, "
     "standard_bank_not_reconciled, missing_bank_ack, kip_handshake_failed, ledger_drift_detected, "
     "missing_account_attestation, corridor_not_provisioned, hub_not_active."),
]

def section_header(text: str, bg="#1f4788") -> Table:
    t = Table([[text]], colWidths=[6.5 * inch])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def kv_table(rows, col_widths=(2.5 * inch, 4.0 * inch)):
    t = Table(rows, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ecf0f1")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2c3e50")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#bdc3c7")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return t


def cell(text, size=8, bold=False):
    return Paragraph(
        text,
        ParagraphStyle(
            "c", fontName="Helvetica-Bold" if bold else "Helvetica",
            fontSize=size, leading=size + 2,
            textColor=colors.HexColor("#2c3e50"),
        ),
    )


def schedule_table():
    header = [
        cell("Account Number", bold=True), cell("Account Name", bold=True),
        cell("Account ID", bold=True), cell("Type", bold=True),
        cell("Balance (ZAR)", bold=True), cell("Credit Line", bold=True),
    ]
    rows = [header] + [
        [
            cell(a["number"]), cell(a["name"]), cell(a["account_id"], size=7),
            cell(a["type"]), cell(a["balance"]), cell(a["credit"], size=7),
        ]
        for a in BANK_ACCOUNTS
    ]
    t = Table(rows, colWidths=[0.95 * inch, 1.35 * inch, 1.35 * inch, 1.0 * inch, 0.85 * inch, 1.0 * inch])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4788")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#bdc3c7")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f6f7")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    # white text for header row paragraphs
    for c in t._cellvalues[0]:
        c.style.textColor = colors.white
    return t


def ledger_table():
    header = [
        cell("Account ID", bold=True), cell("Account Name", bold=True),
        cell("Type / Class", bold=True), cell("Min Balance (ZAR)", bold=True),
        cell("Daily Limit (ZAR)", bold=True), cell("Overdraft", bold=True),
    ]
    rows = [header] + [[cell(x) for x in r] for r in LEDGER_ACCOUNTS]
    t = Table(rows, colWidths=[1.15 * inch, 1.7 * inch, 1.15 * inch, 0.85 * inch, 0.9 * inch, 0.75 * inch])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4788")),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#bdc3c7")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f6f7")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    for c in t._cellvalues[0]:
        c.style.textColor = colors.white
    return t


def recon_table():
    header = [
        cell("Vault", bold=True), cell("Config-declared state", bold=True),
        cell("Acct ref", bold=True), cell("Live fabric position", bold=True),
        cell("Reconciliation", bold=True),
    ]
    rows = [header] + [
        [
            cell(v["vault"], size=7), cell(v["config"], size=7),
            cell(v["account"], size=7), cell(v["live"], size=7),
            cell(v["finding"], size=7),
        ]
        for v in VAULT_RECON
    ]
    t = Table(
        rows,
        colWidths=[1.15 * inch, 1.5 * inch, 0.7 * inch, 1.6 * inch, 1.55 * inch],
        repeatRows=1,
    )
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4788")),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#bdc3c7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f6f7")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    for c in t._cellvalues[0]:
        c.style.textColor = colors.white
    return t


def findings_table(items):
    data = [[cell(f"{i}.", bold=True), Paragraph(t, ParagraphStyle(
        "f", fontName="Helvetica", fontSize=8.5, leading=11,
        textColor=colors.HexColor("#2c3e50")))] for i, t in enumerate(items, 1)]
    t = Table(data, colWidths=[0.3 * inch, 6.2 * inch])
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#bdc3c7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#fdf2e9")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return t


def requirement_block(title, items, body_style):
    elements = [section_header(title)]
    data = [
        [cell(f"{i}. {name}", bold=True), Paragraph(desc, body_style)]
        for i, (name, desc) in enumerate(items, 1)
    ]
    t = Table(data, colWidths=[1.5 * inch, 5.0 * inch])
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#bdc3c7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#f4f6f7")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(t)
    return elements


def generate_pdf(pdf_path: Path, kore_id: str) -> None:
    styles = getSampleStyleSheet()

    letterhead = ParagraphStyle(
        "Letterhead", parent=styles["Normal"], fontSize=16,
        textColor=colors.HexColor("#1f4788"), alignment=TA_CENTER,
        fontName="Helvetica-Bold", spaceAfter=5,
    )
    address = ParagraphStyle(
        "Address", parent=styles["Normal"], fontSize=9,
        textColor=colors.HexColor("#2c3e50"), alignment=TA_CENTER,
        fontName="Helvetica", spaceAfter=20,
    )
    title = ParagraphStyle(
        "DocTitle", parent=styles["Heading1"], fontSize=13,
        textColor=colors.HexColor("#c0392b"), alignment=TA_CENTER,
        fontName="Helvetica-Bold", spaceAfter=16, spaceBefore=16,
        borderWidth=1, borderColor=colors.HexColor("#c0392b"),
        borderPadding=8, backColor=colors.HexColor("#fadbd8"),
    )
    body = ParagraphStyle(
        "BodyText", parent=styles["Normal"], fontSize=9.5,
        textColor=colors.HexColor("#2c3e50"), alignment=TA_JUSTIFY,
        fontName="Helvetica", leading=13, spaceAfter=8,
    )
    note = ParagraphStyle(
        "Note", parent=body, fontSize=8.5, fontName="Helvetica-Oblique",
        textColor=colors.HexColor("#7f8c8d"),
    )
    disclaimer = ParagraphStyle(
        "Disclaimer", parent=styles["Normal"], fontSize=7,
        textColor=colors.HexColor("#7f8c8d"), alignment=TA_JUSTIFY,
        fontName="Helvetica-Oblique", borderWidth=1,
        borderColor=colors.HexColor("#bdc3c7"), borderPadding=8,
        backColor=colors.HexColor("#f8f9fa"),
    )

    elements = [
        Spacer(1, 0.2 * inch),
        Paragraph("KORENET SOVEREIGN STACK - TREASURY OPERATIONS", letterhead),
        Paragraph(
            "Kore Collective (Pty) Ltd | Reg 2020/118214/07<br/>"
            "Internal schedule generated from repository sources of truth<br/>"
            "Classification: INTERNAL - CONFIDENTIAL",
            address,
        ),
    ]

    ref = Table(
        [
            ["Date:", datetime.now(timezone.utc).strftime("%d %B %Y")],
            ["Reference:", f"INV-ACCT-SCHED-{datetime.now(timezone.utc).strftime('%Y%m%d')}"],
            ["KoreID:", kore_id],
        ],
        colWidths=[1.5 * inch, 5.0 * inch],
    )
    ref.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2c3e50")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements += [ref, Spacer(1, 0.2 * inch)]
    elements.append(Paragraph("INVESTEC ACCOUNTS - VAULT RECONCILIATION & SALARY-RUN REQUIREMENTS", title))

    # ---- Section 1: bank details + account schedule ----
    elements.append(section_header("1. INVESTEC BANK LIMITED (IVESZAJJ) - ACCOUNT SCHEDULE"))
    elements.append(
        kv_table(
            [
                ["Bank:", f"{BANK['bank_name']} (Reg {BANK['bank_reg']})"],
                ["SWIFT BIC:", f"{BANK['swift_bic']} / {BANK['swift_bic_11']}"],
                ["Branch:", f"{BANK['branch_code']} - {BANK['branch_name']}"],
                ["Address:", BANK["bank_address"]],
                ["Account Holder:", f"{BANK['account_holder']} (Reg {BANK['holder_reg']})"],
                ["Corridor Vault:", f"{BANK['corridor_vault']} | Pool: {BANK['liquidity_pool']}"],
            ]
        )
    )
    elements.append(Spacer(1, 0.15 * inch))
    elements.append(schedule_table())
    elements.append(Spacer(1, 0.1 * inch))
    elements.append(
        Paragraph(
            "Ownership note (owner instruction 2026-10-06): account 50023258486 is an FNB nostro held AT "
            "Investec - owning institution First National Bank (FIRNZAJJ); Investec is the account-holding "
            "venue only. Legs sharing account number 50023258486 are ledger views of the same bank position. "
            "Balance basis: KoreNet sovereign ledger (SOVEREIGN_ASSERTED - bank systems authority revoked by "
            "MT199 dissolution 2025-12-24; internal ledger is the record).",
            note,
        )
    )
    elements.append(Spacer(1, 0.15 * inch))

    elements.append(section_header("1a. LEDGER ACCOUNTS - config/accounts/investec.yaml", bg="#5d6d7e"))
    elements.append(ledger_table())
    elements.append(Spacer(1, 0.1 * inch))
    elements.append(
        Paragraph(
            "API channel state (probe 2026-09-28): oauth2 client credentials issued into Key Vault "
            "koreconfigsa but not yet activated/authorised by Investec - endpoint live, HTTP 401.",
            note,
        )
    )
    elements.append(Spacer(1, 0.2 * inch))

    # ---- Section 2: requirements - Investec ----
    # ---- Section 2: vault reconciliation ----
    elements.append(section_header("2. VAULT RECONCILIATION - CONFIG vs LIVE korenet_fabric (queried 2026-10-21)"))
    elements.append(recon_table())
    elements.append(Spacer(1, 0.15 * inch))

    elements.append(section_header("2a. CSRB ALLOCATIONS ROUTED VIA INVESTEC", bg="#5d6d7e"))
    elements.append(
        kv_table(
            [
                ["PAIRED-FUNDED allocations:", str(CSRB_RECON["paired_funded"])],
                ["Declared funded total:", f"ZAR {CSRB_RECON['declared_total_zar']}"],
                ["Revoked:", f"{CSRB_RECON['revoked']} - {', '.join(CSRB_RECON['revoked_ids'])} (owner directive 2026-09-29)"],
                ["Live Investec positions:", "~ZAR 58.18bn across 19 vaults (public.vaults aggregate)"],
            ]
        )
    )
    elements.append(
        Paragraph(CSRB_RECON["finding"], note)
    )
    elements.append(Spacer(1, 0.15 * inch))

    elements.append(section_header("2b. RECONCILIATION FINDINGS", bg="#c0392b"))
    elements.append(findings_table(RECON_FINDINGS))
    elements.append(Spacer(1, 0.2 * inch))

    # ---- Section 3: requirements - Investec ----
    elements += requirement_block(
        "3. REQUIREMENTS - RUN SALARIES FROM INVESTEC (IVESZAJJ_CORRIDOR)",
        INVESTEC_REQUIREMENTS,
        body,
    )
    elements.append(Spacer(1, 0.25 * inch))

    elements.append(
        Paragraph(
            "<b>Governance note:</b> All payroll runbooks are movesMoney=true, CRITICAL risk, gated by "
            "confirmation phrase + PNR preflight + strict execution-intent envelope; the owner kill-switch "
            "is supreme. No agent supplies the confirmation phrase, mints the approval envelope, arms PNR, "
            "or performs Treasury/Legal sign-off - human operator authority at every gate. Bank-side "
            "placement is an authorised human action at the bank.",
            body,
        )
    )
    elements.append(Spacer(1, 0.15 * inch))
    elements.append(
        Paragraph(
            "<b>Disclaimer:</b> This schedule is generated from KoreNet repository sources of truth "
            "(config/accounts, config/vaults, config/runbooks). Balances reflect the sovereign ledger "
            "position; Investec-side positions are SOVEREIGN_ASSERTED following the 2025-12-24 MT199 "
            "dissolution of bank systems authority. This document is for internal treasury and payroll "
            "operations use. Investec Bank Limited is an authorised FSP (no. 11750) and registered credit "
            "provider (NCRCP 9). Confidential.",
            disclaimer,
        )
    )

    doc = SimpleDocTemplate(
        str(pdf_path), pagesize=A4,
        rightMargin=inch, leftMargin=inch, topMargin=0.75 * inch, bottomMargin=0.75 * inch,
    )
    doc.build(elements)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    kore_id = f"KORE-INV-ACCTSCHED-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    pdf_path = OUTPUT_DIR / f"Investec_Accounts_Reconciled_Salary_Requirements_{TS}.pdf"
    summary_path = OUTPUT_DIR / f"execution_summary_{TS}.json"

    generate_pdf(pdf_path, kore_id)

    summary = {
        "pack": "INVESTEC_ACCOUNTS_VAULT_RECON_AND_SALARY_REQUIREMENTS",
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "koreId": kore_id,
        "bank": BANK,
        "accounts": BANK_ACCOUNTS,
        "ledgerAccounts": [
            {
                "accountId": r[0], "accountName": r[1], "typeClass": r[2],
                "minimumBalanceZar": r[3], "dailyLimitZar": r[4], "overdraft": r[5],
            }
            for r in LEDGER_ACCOUNTS
        ],
        "vaultReconciliation": VAULT_RECON,
        "csrbReconciliation": CSRB_RECON,
        "reconciliationFindings": RECON_FINDINGS,
        "requirements": {
            "investec": [name for name, _ in INVESTEC_REQUIREMENTS],
        },
        "sources": [
            "config/accounts/_bank_accounts_investec.yaml",
            "config/accounts/investec.yaml",
            "config/accounts/_bank_accounts_standard-bank.yaml",
            "config/accounts/standard-bank.yaml",
            "config/vaults/investec-vault-pairing.yaml",
            "config/vaults/emergency-payroll-sovereign-vault-pairing.yaml",
            "config/vaults/omega777-sa-nostro-estate.v1.yaml",
            "config/runbooks/rb-payroll-settlement-dispatch-001.yaml",
            "config/runbooks/rb-payroll-dual-signoff-batch-001.yaml",
            "config/runbooks/rb-payroll-vault-prefund-multi-001.yaml",
            "config/runbooks/rb-payroll-statutory-remittance-sars-labour-v1.yaml",
            "deployments/payroll_settlement/approved-resend-roster-2026-10.json",
        ],
        "outputs": {"schedulePdf": pdf_path.name},
    }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"Generated: {pdf_path}")
    print(f"Generated: {summary_path}")


if __name__ == "__main__":
    main()
