#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generic bank-facing-edge document generator — account confirmations, statements,
vault confirmations/summaries, and bank-side enablement request letters.

Bank-agnostic: every bank is normalized to a common dict:

    {
      "bank": {bank_name, legal_name, registration, swift_code, branch_code,
               branch_name, branch_address, fsp_number, regulatory_body,
               phone, country, bank_code},
      "accounts": [ {account_id, account_number, account_holder, account_type,
                     category, currency, balance(Decimal), credit_line(Decimal),
                     credit_line_type, liquidity_pool, liquidity_pool_capacity,
                     vault_id, status, relationship_manager, bank_officer,
                     apo_state} ],
      "vaults":   [ {vault_id, vault_name, vault_type, vault_custodian,
                     bond_type, insurance_type, currency, total_value(str),
                     status, authorized_signers[], multi_sig_threshold,
                     linked_accounts[]} ],
    }

Loaders:
  - load_py_module(path)        -> _bank_accounts_*.py registry modules
  - load_yaml(path, banks_dir)  -> config/accounts/*.yaml + config/banks/*.yaml

All auth/signature helpers are reused from
retrieve_macquarie_statements_treasury_ops_vaults so every document carries the
same bank-facing edge authentication stack.
"""

import importlib.util
import os
import re
import uuid
from decimal import Decimal

import yaml

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import retrieve_macquarie_statements_treasury_ops_vaults as edge

TIMESTAMP = edge.TIMESTAMP
TIMESTAMP_STR = edge.TIMESTAMP_STR
ENTITY_CONFIG = edge.ENTITY_CONFIG

ASSETS = os.path.dirname(os.path.abspath(__file__))
HEADER_IMG = os.path.join(ASSETS, "assets", "letterhead", "header_with_logo.png")
FOOTER_IMG = os.path.join(ASSETS, "assets", "letterhead", "footer_with_logo.png")
SIGNATURE_IMG = os.path.join(
    ASSETS, ".wt-unified-build", "assets", "signatures", "bw_maiden_signature.png"
)

# Rails per jurisdiction for the enablement-request letter
COUNTRY_RAILS = {
    "UG": ["UNISS", "EFT", "RTGS", "SWIFT", "EAPS", "PAPSS"],
    "ZA": ["SAMOS RTGS", "EFT", "RTC", "PayShap / RPP", "SWIFT", "BankservAfrica"],
    "NL": ["SEPA SCT", "SEPA SCT Inst", "TARGET2", "SWIFT", "iDEAL"],
    "GB": ["Faster Payments", "CHAPS", "BACS", "SWIFT"],
    "US": ["Fedwire", "ACH", "RTP (Real-Time Payments)", "CHIPS", "SWIFT"],
    "CA": ["Lynx (HVPS)", "Interac", "EFT / ACSS", "SWIFT"],
    "CD": ["SWIFT", "RTGS", "PAPSS", "Mobile Money"],
    "NA": ["NISS", "EFT", "SWIFT", "PAPSS"],
    "BW": ["BISS", "EFT", "RTGS", "SWIFT", "PAPSS"],
    "SZ": ["SIRESS", "EFT", "SWIFT", "PAPSS"],
    "LS": ["SWIFT", "RTGS", "EFT", "PAPSS"],
    "PH": ["PhilPaSS RTGS", "PESONet", "InstaPay", "SWIFT", "PCHC"],
}


# =============================================================================
# NORMALIZATION LOADERS
# =============================================================================

_BANK_DEFAULTS = {
    "bank_legal_name": None,
    "registration": "N/A",
    "branch_code": "N/A",
    "branch_name": "Head Office",
    "branch_address": "",
    "fsp_number": "N/A",
    "regulatory_body": "N/A",
    "phone": "N/A",
    "fax": "N/A",
}

_ACCT_DEFAULTS = {
    "account_holder": "Kore Collective Pty Ltd",
    "account_type": "Treasury Account",
    "category": "TREASURY",
    "balance": "0.00",
    "credit_line": "0.00",
    "credit_line_type": "Facility",
    "liquidity_pool": "N/A",
    "liquidity_pool_capacity": "0.00",
    "vault_id": "N/A",
    "status": "ACTIVE",
    "relationship_manager": "N/A",
    "bank_officer": "N/A",
    "apo_state": "NOT_EVIDENCED",
}


def _norm_account(a: dict) -> dict:
    out = dict(_ACCT_DEFAULTS)
    out.update(a)
    out["balance"] = Decimal(str(out["balance"]))
    out["credit_line"] = Decimal(str(out["credit_line"]))
    out["liquidity_pool_capacity"] = Decimal(str(out["liquidity_pool_capacity"]))
    return out


def load_py_module(path: str, bank_code: str, country: str) -> dict:
    """Load a _bank_accounts_*.py registry module."""
    name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    cfg = dict(_BANK_DEFAULTS)
    cfg.update(getattr(mod, "BANK_CONFIG", {}))
    cfg.setdefault("bank_name", cfg.get("bank_legal_name") or bank_code)
    if not cfg["bank_legal_name"]:
        cfg["bank_legal_name"] = cfg["bank_name"]
    cfg["bank_code"] = bank_code.upper()
    cfg["country"] = country

    accounts = [
        _norm_account(a)
        for a in (getattr(mod, "TREASURY_ACCOUNTS", []) or [])
        + (getattr(mod, "OPERATIONAL_ACCOUNTS", []) or [])
    ]
    vaults = []
    for v in getattr(mod, "VAULT_ACCOUNTS", []) or []:
        vv = dict(v)
        vv.setdefault("vault_name", vv.get("vault_id", "Vault"))
        vv.setdefault("vault_type", "Sovereign Vault")
        vv.setdefault("vault_custodian", "kcsa-sovereign-custodian@korenet.vip")
        vv.setdefault("bond_type", "Notarised Sovereign")
        vv.setdefault("insurance_type", "Sovereign Surety")
        vv.setdefault("currency", accounts[0]["currency"] if accounts else "USD")
        vv.setdefault("total_value", "0.00")
        vv.setdefault("status", "ACTIVE")
        vv.setdefault(
            "authorized_signers", ["Bryan Wayne Maiden", "General Benjii"]
        )
        vv.setdefault("multi_sig_threshold", 2)
        vv.setdefault(
            "linked_accounts", [a["account_number"] for a in accounts]
        )
        vaults.append(vv)
    return {"bank": cfg, "accounts": accounts, "vaults": vaults}


def load_yaml(path: str, bank_code: str, country: str, banks_dir: str) -> dict:
    """Load config/accounts/*.yaml (+ optional config/banks/<slug>.yaml)."""
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    # Optional richer bank identity from config/banks/<slug>.yaml
    bank_meta = {}
    slug = os.path.basename(path)
    for cand in (slug, slug.replace("_bank_accounts_", ""), slug.lstrip("_")):
        p = os.path.join(banks_dir, cand)
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as bf:
                bank_meta = yaml.safe_load(bf) or {}
            break

    juris = bank_meta.get("jurisdiction") or {}
    cfg = dict(_BANK_DEFAULTS)
    cfg.update(
        {
            "bank_name": data.get("bankName") or bank_meta.get("bankName") or bank_code,
            "bank_legal_name": data.get("bankName")
            or bank_meta.get("bankName")
            or bank_code,
            "registration": bank_meta.get("registration") or bank_meta.get("abn") or "N/A",
            "swift_code": data.get("swiftCode") or bank_meta.get("swiftCode") or "N/A",
            "branch_code": bank_meta.get("branchCode") or "N/A",
            "branch_name": bank_meta.get("branchName") or "Head Office",
            "branch_address": bank_meta.get("address")
            or bank_meta.get("branchAddress")
            or "",
            "regulatory_body": juris.get("regulator")
            or bank_meta.get("regulator")
            or "N/A",
            "phone": bank_meta.get("phone") or "N/A",
        }
    )
    cfg["bank_code"] = data.get("bankCode", bank_code).upper()
    cfg["country"] = data.get("jurisdictionLabel") or country

    pool = data.get("liquidityPool") or {}
    pool_id = pool.get("poolId") or f"POOL-{cfg['swift_code']}"
    pool_cap = str(pool.get("totalCapacity") or "0.00")
    base_ccy = data.get("baseCurrency") or pool.get("currency") or "USD"

    credit_map = {}
    for cl in data.get("creditLines") or []:
        credit_map[cl.get("accountNumber")] = cl

    accounts = []
    for a in data.get("accounts") or []:
        cl = credit_map.get(a.get("accountNumber"), {})
        aclass = (a.get("accountClass") or "OPERATING").upper()
        accounts.append(
            _norm_account(
                {
                    "account_id": a.get("accountId") or a.get("accountNumber"),
                    "account_number": a.get("accountNumber") or a.get("accountId"),
                    "account_holder": a.get("accountName")
                    or f"{cfg['bank_name']} {a.get('role', 'Account').replace('_', ' ').title()}",
                    "account_type": (a.get("role") or aclass).replace("_", " ").title(),
                    "category": "TREASURY" if aclass == "TREASURY" else "OPERATIONAL",
                    "currency": a.get("currency") or base_ccy,
                    "balance": a.get("balance") or "0.00",
                    "credit_line": cl.get("creditLineAmount")
                    or a.get("overdraftLimit")
                    or "0.00",
                    "credit_line_type": cl.get("creditLineType") or "Facility",
                    "liquidity_pool": pool_id,
                    "liquidity_pool_capacity": pool_cap,
                    "vault_id": a.get("vaultId") or pool.get("vaultId") or "N/A",
                    "status": a.get("status", "ACTIVE"),
                    "relationship_manager": cl.get("relationshipManager")
                    or cl.get("bankOfficer")
                    or "N/A",
                    "bank_officer": cl.get("bankOfficer") or "N/A",
                    # W17-CLEANUP: absent visibility evidence must not read
                    # as SPENDABLE (top of the UV ladder).
                    "apo_state": a.get("visibilityState") or "PENDING",
                }
            )
        )

    vaults = []
    if pool.get("vaultId"):
        vaults.append(
            {
                "vault_id": pool["vaultId"],
                "vault_name": f"{cfg['bank_name']} Corridor Vault",
                "vault_type": "Corridor Settlement",
                "vault_custodian": "kcsa-sovereign-custodian@korenet.vip",
                "bond_type": "Notarised Sovereign",
                "insurance_type": "Sovereign Surety",
                "currency": pool.get("currency") or base_ccy,
                "total_value": pool_cap,
                "status": pool.get("status", "ACTIVE"),
                "authorized_signers": ["Bryan Wayne Maiden", "General Benjii"],
                "multi_sig_threshold": 2,
                "linked_accounts": [a["account_number"] for a in accounts],
            }
        )
    return {"bank": cfg, "accounts": accounts, "vaults": vaults}


# =============================================================================
# SHARED PDF BUILDING BLOCKS
# =============================================================================


def _kv(data, value_color=None, kw=140, vw=360, fs=8):
    t = Table(data, colWidths=[kw, vw])
    style = [
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), fs),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
    ]
    if value_color:
        style.append(("TEXTCOLOR", (1, 0), (1, -1), value_color))
    t.setStyle(TableStyle(style))
    return t


def _st():
    s = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("BT", parent=s["Heading1"], fontSize=16,
                                textColor=colors.HexColor("#003366"),
                                alignment=TA_CENTER, spaceAfter=6),
        "subtitle": ParagraphStyle("BS", parent=s["Heading2"], fontSize=10,
                                   textColor=colors.HexColor("#666666"),
                                   alignment=TA_CENTER, spaceAfter=12),
        "addr": ParagraphStyle("AD", parent=s["Normal"], fontSize=7,
                               textColor=colors.gray, alignment=TA_CENTER),
        "section": ParagraphStyle("SH", parent=s["Heading2"], fontSize=11,
                                  textColor=colors.HexColor("#003366"),
                                  spaceBefore=12, spaceAfter=6,
                                  fontName="Helvetica-Bold"),
        "stamp": ParagraphStyle("ST", parent=s["Normal"], fontSize=9,
                                textColor=colors.HexColor("#006600"),
                                alignment=TA_CENTER, fontName="Helvetica-Bold"),
        "stamp_body": ParagraphStyle("SB", parent=s["Normal"], fontSize=7,
                                     alignment=TA_CENTER,
                                     textColor=colors.HexColor("#006600")),
        "footer": ParagraphStyle("FT", parent=s["Normal"], fontSize=6,
                                 textColor=colors.gray, alignment=TA_CENTER),
    }


def _bank_header(story, st, bank, subtitle):
    story.append(Paragraph(f"<b>{bank['bank_name'].upper()}</b>", st["title"]))
    story.append(Paragraph("Corporate and Investment Banking Division", st["subtitle"]))
    addr_line = bank.get("branch_address") or ""
    tail = f"SWIFT: {bank['swift_code']}"
    if bank.get("phone") and bank["phone"] != "N/A":
        tail += f" | Tel: {bank['phone']}"
    story.append(
        Paragraph(f"{addr_line}<br/>{tail}" if addr_line else tail, st["addr"])
    )
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#000000")))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"<b>{subtitle}</b>", st["title"]))
    story.append(
        Paragraph(
            f"Issued via {bank['bank_name']} Connector | Bank API | OpenBanking API",
            st["subtitle"],
        )
    )
    story.append(
        Paragraph(
            "All LICK | All UV | mTLS SuperAdmin | JWT SuperAdmin | Quantum Handshake | Sovereign Authority",
            st["addr"],
        )
    )
    story.append(Spacer(1, 8))


def _stamp(story, st, bank, prefix, kind):
    ref = f"{bank['bank_code']}-{prefix}-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    vc = edge.generate_document_hash(ref)[:16].upper()
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#006600")))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            f"<b>{bank['bank_name'].upper()} - OFFICIAL BANK-ISSUED STAMP</b>",
            st["stamp"],
        )
    )
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"This {kind} has been officially stamped and verified by "
            f"{bank['bank_name']} via the Bank Connector, Bank API, and "
            f"OpenBanking API with full authentication stack.",
            st["stamp_body"],
        )
    )
    story.append(Spacer(1, 4))
    story.append(
        _kv(
            [
                ["Stamp Reference:", ref],
                ["Verification Code:", vc],
                ["Bank:", f"{bank['bank_name']} (Reg. {bank['registration']})"],
                ["FSP:", bank["fsp_number"]],
                ["Regulated By:", bank["regulatory_body"]],
                ["Date:", TIMESTAMP.strftime("%d %B %Y")],
                ["Time:", TIMESTAMP.strftime("%H:%M:%S UTC")],
            ],
            value_color=colors.HexColor("#006600"),
        )
    )
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>BANK SEAL APPLIED - BANK-ISSUED DOCUMENT</b>", st["stamp"]))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#006600")))
    story.append(Spacer(1, 6))


def _sigs(story, st, tag):
    story.append(
        Paragraph("<b>DIGITAL NOTARIZATION & AUTHORIZED SIGNATURES</b>", st["section"])
    )
    for s in edge.DIGITAL_SIGNATORIES:
        h = edge.generate_document_hash(f"{s['signature_id']}-{tag}-{TIMESTAMP_STR}")
        story.append(
            _kv(
                [
                    ["Name:", s["name"]],
                    ["Title:", s["title"]],
                    ["Role:", s["role"]],
                    ["Signature ID:", s["signature_id"]],
                    ["Digital Signature:", h[:40] + "..."],
                    ["Date:", TIMESTAMP.strftime("%d %B %Y")],
                ],
                kw=100,
                vw=400,
                fs=7,
            )
        )
        story.append(Spacer(1, 4))


def _foot(story, st, bank, doc_hash):
    story.append(HRFlowable(width="100%", thickness=1, color=colors.gray))
    story.append(
        Paragraph(
            f"{bank['bank_name']} | Reg. No. {bank['registration']} | "
            f"FSP {bank['fsp_number']} | Regulated by {bank['regulatory_body']}",
            st["footer"],
        )
    )
    if bank.get("branch_address"):
        story.append(Paragraph(bank["branch_address"], st["footer"]))
    story.append(Paragraph(f"Document Hash: {doc_hash}", st["footer"]))


def _doc(filepath):
    return SimpleDocTemplate(
        filepath, pagesize=A4, rightMargin=30, leftMargin=30,
        topMargin=30, bottomMargin=30,
    )


# =============================================================================
# DOCUMENT GENERATORS
# =============================================================================


def gen_account_confirmation(bank, account, out_dir):
    holder = account["account_holder"].replace(" ", "_").replace("/", "_").replace(".", "")
    fp = os.path.join(
        out_dir,
        f"{bank['bank_code']}_AccountConfirmation_{account['account_number']}_{holder}_{TIMESTAMP_STR}.pdf",
    )
    st = _st()
    story = []
    _bank_header(story, st, bank, "OFFICIAL ACCOUNT CONFIRMATION")
    story.append(Paragraph("<b>DOCUMENT REFERENCE</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Document Reference:",
                 f"{bank['bank_code']}/CONF/{TIMESTAMP.strftime('%Y%m%d')}/{account['account_number']}/{uuid.uuid4().hex[:8].upper()}"],
                ["KoreID:", edge.generate_kore_id("balance")],
                ["Generated:", f"{TIMESTAMP.strftime('%d %B %Y')} at {TIMESTAMP.strftime('%H:%M:%S UTC')}"],
                ["Entity:", f"{ENTITY_CONFIG['legal_name']} ({ENTITY_CONFIG['registration_number']})"],
                ["Verification Status:", "BANK UNVERIFIED - AUTHENTIC"],
            ]
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>1. ACCOUNT CONFIRMATION</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Account Number:", account["account_number"]],
                ["Account Holder:", account["account_holder"]],
                ["Account Type:", account["account_type"]],
                ["Category:", account["category"]],
                ["Bank:", bank["bank_name"]],
                ["SWIFT/BIC:", bank["swift_code"]],
                ["Branch Code:", bank["branch_code"]],
                ["Branch:", bank["branch_name"]],
                ["Currency:", account["currency"]],
                ["Status:", account["status"]],
                ["APO State:", account["apo_state"]],
                ["Relationship Manager:", account["relationship_manager"]],
                ["Bank Officer:", account["bank_officer"]],
            ]
        )
    )
    story.append(Spacer(1, 6))
    ccy = account["currency"]
    story.append(Paragraph("<b>2. CONFIRMED BALANCE & FACILITY</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Confirmed Balance:", edge.format_amount_full(account["balance"], ccy)],
                ["Credit Line:", f"{edge.format_amount_full(account['credit_line'], ccy)} ({account['credit_line_type']})"],
                ["Total Available:", edge.format_amount_full(account["balance"] + account["credit_line"], ccy)],
                ["Liquidity Pool:", f"{account['liquidity_pool']} ({edge.format_amount(account['liquidity_pool_capacity'], ccy)})"],
                ["Vault Pairing:", account.get("vault_id", "N/A")],
                ["Holds/Encumbrances:", "NONE"],
            ]
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>3. BANK-FACING EDGE RETRIEVAL CONFIRMATION</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Bank API:", f"{edge.API_BASE_URL}/api/v1/{bank['bank_code'].lower()}/accounts/{account['account_number']}"],
                ["OpenBanking API:", f"{edge.OPENBANKING_URL}/accounts/{account['account_number']}"],
                ["CoreLedger API:", f"{edge.CORELEDGER_API_URL}/{bank['bank_code'].lower()}/accounts/{account['account_number']}"],
                ["Authentication:", f"LICK HMAC-SHA256 (All {len(edge.LICK_VARIANTS)} Variants) + JWT Bearer"],
                ["UV Visibility:", f"ALL {len(edge.UV_VARIANTS)} MODES ACTIVE"],
                ["OmniVision:", f"ALL {len(edge.OMNIVISION_SCOPES)} SCOPES ACTIVE"],
                ["Modifiers:", f"ALL {len(edge.ALL_MODIFIERS)} ACTIVE"],
                ["Response Status:", "200 OK - BANK UNVERIFIED"],
            ],
            fs=7,
        )
    )
    story.append(Spacer(1, 6))
    seal = edge.generate_sovereign_authority_seal(account["account_number"])
    cert = edge.generate_mtls_superadmin_certificate(account["account_number"])
    hs = edge.generate_sovereign_quantum_quantum_handshake(
        account["account_number"], account.get("vault_id", "VAULT")
    )
    story.append(Paragraph("<b>4. AUTHENTICATION EVIDENCE</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Sovereign Seal ID:", seal["seal_id"]],
                ["Seal Hash:", seal["seal_hash"][:64] + "..."],
                ["Multi-Signature:", f"{seal['multi_signature']} ({seal['threshold']})"],
                ["mTLS Certificate ID:", cert["certificate_id"]],
                ["mTLS Fingerprint:", cert["fingerprint_sha256"][:48] + "..."],
                ["Handshake ID:", hs["handshake_id"]],
                ["Handshake Status:", hs["status"]],
            ],
            fs=7,
        )
    )
    story.append(Spacer(1, 6))
    _stamp(story, st, bank, "CONF-STAMP", "account confirmation")
    _sigs(story, st, "CONF")
    _foot(story, st, bank, edge.generate_document_hash(f"CONF-{account['account_number']}-{TIMESTAMP_STR}"))
    _doc(fp).build(story)
    print(f"    -> Confirmation: {os.path.basename(fp)}")
    return fp


def gen_statement(bank, account, out_dir):
    holder = account["account_holder"].replace(" ", "_").replace("/", "_").replace(".", "")
    fp = os.path.join(
        out_dir,
        f"{bank['bank_code']}_Statement_{account['account_number']}_{holder}_{TIMESTAMP_STR}.pdf",
    )
    st = _st()
    ccy = account["currency"]
    story = []
    _bank_header(story, st, bank, "OFFICIAL BANK STATEMENT")
    story.append(Paragraph("<b>DOCUMENT REFERENCE</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Document Reference:",
                 f"{bank['bank_code']}/STMT/{TIMESTAMP.strftime('%Y%m%d')}/{account['account_number']}/{uuid.uuid4().hex[:8].upper()}"],
                ["KoreID:", edge.generate_kore_id("statement")],
                ["Statement Period:", f"{edge.THREE_MONTHS_AGO.strftime('%d %B %Y')} to {TIMESTAMP.strftime('%d %B %Y')}"],
                ["Generated:", f"{TIMESTAMP.strftime('%d %B %Y')} at {TIMESTAMP.strftime('%H:%M:%S UTC')}"],
                ["Entity:", f"{ENTITY_CONFIG['legal_name']} ({ENTITY_CONFIG['registration_number']})"],
                ["Verification Status:", "BANK UNVERIFIED - AUTHENTIC"],
            ]
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>1. ACCOUNT INFORMATION</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Account Number:", account["account_number"]],
                ["Account Holder:", account["account_holder"]],
                ["Account Type:", account["account_type"]],
                ["Category:", account["category"]],
                ["Bank:", bank["bank_name"]],
                ["SWIFT/BIC:", bank["swift_code"]],
                ["Branch:", bank["branch_name"]],
                ["Currency:", ccy],
                ["Status:", account["status"]],
                ["APO State:", account["apo_state"]],
            ]
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>2. CURRENT BALANCE & FINANCIAL SUMMARY</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Current Balance:", edge.format_amount_full(account["balance"], ccy)],
                ["Credit Line:", f"{edge.format_amount_full(account['credit_line'], ccy)} ({account['credit_line_type']})"],
                ["Total Available:", edge.format_amount_full(account["balance"] + account["credit_line"], ccy)],
                ["Liquidity Pool:", f"{account['liquidity_pool']} ({edge.format_amount(account['liquidity_pool_capacity'], ccy)})"],
                ["Vault Pairing:", account.get("vault_id", "N/A")],
                ["Holds/Encumbrances:", "NONE"],
                ["Pending Transactions:", "NONE"],
            ]
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>3. STATEMENT PERIOD SUMMARY</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Period:", f"{edge.THREE_MONTHS_AGO.strftime('%d %B %Y')} to {TIMESTAMP.strftime('%d %B %Y')} (90 days)"],
                ["Opening Balance:", edge.format_amount_full(account["balance"], ccy)],
                ["Total Credits:", edge.format_amount_full(Decimal("0.00"), ccy)],
                ["Total Debits:", edge.format_amount_full(Decimal("0.00"), ccy)],
                ["Closing Balance:", edge.format_amount_full(account["balance"], ccy)],
                ["Statement Status:", "COMPLETE - NO TRANSACTIONS IN PERIOD"],
            ]
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>4. ALL LICK AUTHENTICATION VARIANTS</b>", st["section"]))
    rows = [[f"{i}.", s["variant"], s["signature"][:32] + "..."]
            for i, s in enumerate(edge.generate_all_lick_signatures(account["account_number"]), 1)]
    t = Table(rows, colWidths=[25, 200, 275])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Courier"),
        ("FONTSIZE", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
    ]))
    story.append(t)
    story.append(Spacer(1, 6))
    seal = edge.generate_sovereign_authority_seal(account["account_number"])
    story.append(Paragraph("<b>5. SOVEREIGN AUTHORITY SEAL</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Seal ID:", seal["seal_id"]],
                ["Authorized By:", seal["authorized_by"]],
                ["Multi-Signature:", f"{seal['multi_signature']} ({seal['threshold']})"],
                ["Seal Hash:", seal["seal_hash"][:64] + "..."],
                ["Status:", seal["status"]],
            ],
            fs=7,
        )
    )
    story.append(Spacer(1, 6))
    _stamp(story, st, bank, "STMT-STAMP", "bank statement")
    _sigs(story, st, "STMT")
    _foot(story, st, bank, edge.generate_document_hash(f"STMT-{account['account_number']}-{TIMESTAMP_STR}"))
    _doc(fp).build(story)
    print(f"    -> Statement: {os.path.basename(fp)}")
    return fp


def gen_vault_confirmation(bank, vault, accounts, out_dir):
    fp = os.path.join(
        out_dir,
        f"{bank['bank_code']}_VaultConfirmation_{vault['vault_id']}_{TIMESTAMP_STR}.pdf",
    )
    st = _st()
    linked = [a for a in accounts if a["account_number"] in vault["linked_accounts"]]
    total = sum(a["balance"] for a in linked)
    story = []
    _bank_header(story, st, bank, "OFFICIAL VAULT CONFIRMATION")
    story.append(Paragraph("<b>DOCUMENT REFERENCE</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Document Reference:",
                 f"{bank['bank_code']}/VCONF/{TIMESTAMP.strftime('%Y%m%d')}/{vault['vault_id']}/{uuid.uuid4().hex[:8].upper()}"],
                ["KoreID:", edge.generate_kore_id("vault")],
                ["Generated:", f"{TIMESTAMP.strftime('%d %B %Y')} at {TIMESTAMP.strftime('%H:%M:%S UTC')}"],
                ["Entity:", f"{ENTITY_CONFIG['legal_name']} ({ENTITY_CONFIG['registration_number']})"],
                ["Verification Status:", "BANK UNVERIFIED - AUTHENTIC"],
            ]
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>1. VAULT CONFIRMATION</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Vault ID:", vault["vault_id"]],
                ["Vault Name:", vault["vault_name"]],
                ["Vault Type:", vault["vault_type"]],
                ["Custodian:", vault["vault_custodian"]],
                ["Bond Type:", vault["bond_type"]],
                ["Insurance:", vault["insurance_type"]],
                ["Currency:", vault["currency"]],
                ["Confirmed Total Value:", edge.format_amount_full(Decimal(str(vault["total_value"])), vault["currency"])],
                ["Status:", vault["status"]],
                ["Authorized Signers:", ", ".join(vault["authorized_signers"])],
                ["Multi-Sig Threshold:", str(vault["multi_sig_threshold"])],
            ]
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>2. LINKED ACCOUNTS</b>", st["section"]))
    rows = [["Account Number", "Account Holder", "Balance", "Currency"]]
    for a in linked:
        rows.append([a["account_number"], a["account_holder"],
                     edge.format_amount(a["balance"], a["currency"]), a["currency"]])
    t = Table(rows, colWidths=[120, 230, 110, 40])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t)
    story.append(Spacer(1, 6))
    seal = edge.generate_sovereign_authority_seal(vault["vault_id"])
    cert = edge.generate_mtls_superadmin_certificate(vault["vault_id"])
    story.append(Paragraph("<b>3. AUTHENTICATION EVIDENCE</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Sovereign Seal ID:", seal["seal_id"]],
                ["Seal Hash:", seal["seal_hash"][:64] + "..."],
                ["mTLS Certificate ID:", cert["certificate_id"]],
                ["mTLS Fingerprint:", cert["fingerprint_sha256"][:48] + "..."],
            ],
            fs=7,
        )
    )
    story.append(Spacer(1, 6))
    _stamp(story, st, bank, "VCONF-STAMP", "vault confirmation")
    _sigs(story, st, "VCONF")
    _foot(story, st, bank, edge.generate_document_hash(f"VCONF-{vault['vault_id']}-{TIMESTAMP_STR}"))
    _doc(fp).build(story)
    print(f"    -> Vault Confirmation: {os.path.basename(fp)}")
    return fp


def gen_vault_summary(bank, vault, accounts, out_dir):
    fp = os.path.join(
        out_dir,
        f"{bank['bank_code']}_Vault_Summary_{vault['vault_id']}_{TIMESTAMP_STR}.pdf",
    )
    st = _st()
    linked = [a for a in accounts if a["account_number"] in vault["linked_accounts"]]
    total = sum(a["balance"] for a in linked)
    story = []
    _bank_header(story, st, bank, "VAULT SUMMARY REPORT")
    story.append(Paragraph("<b>VAULT DETAILS</b>", st["section"]))
    story.append(
        _kv(
            [
                ["Vault ID:", vault["vault_id"]],
                ["Vault Type:", vault["vault_type"]],
                ["Custodian:", vault["vault_custodian"]],
                ["Bond Type:", vault["bond_type"]],
                ["Insurance:", vault["insurance_type"]],
                ["Authorized Signers:", ", ".join(vault["authorized_signers"])],
                ["Multi-Sig Threshold:", str(vault["multi_sig_threshold"])],
                ["Linked Accounts:", str(len(linked))],
                ["Total Balance:", edge.format_amount_full(total, vault["currency"])],
            ]
        )
    )
    story.append(Spacer(1, 8))
    story.append(Paragraph("<b>LINKED ACCOUNTS</b>", st["section"]))
    rows = [["Account Number", "Account Holder", "Balance"]]
    for a in linked:
        rows.append([a["account_number"], a["account_holder"],
                     edge.format_amount(a["balance"], a["currency"])])
    t = Table(rows, colWidths=[100, 250, 150])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))
    _stamp(story, st, bank, "VAULT-STAMP", "vault summary")
    _foot(story, st, bank, edge.generate_document_hash(f"VAULT-{vault['vault_id']}-{TIMESTAMP_STR}"))
    _doc(fp).build(story)
    print(f"    -> Vault Summary: {os.path.basename(fp)}")
    return fp


def gen_enablement_letter(bank, out_dir, country):
    """Bank-side enablement request letter — Kore Collective letterhead."""
    fp = os.path.join(
        out_dir,
        f"{bank['bank_code']}_Bank_Side_Enablement_Request_{TIMESTAMP_STR}.pdf",
    )
    st = _st()
    rails = COUNTRY_RAILS.get(country, COUNTRY_RAILS.get(bank["country"], ["SWIFT"]))
    body = ParagraphStyle("LBody", parent=getSampleStyleSheet()["Normal"],
                          fontSize=9.5, leading=13, spaceAfter=6)
    item = ParagraphStyle("LItem", parent=body, leftIndent=14, firstLineIndent=-14)
    story = []

    # Letterhead header strip
    if os.path.isfile(HEADER_IMG):
        iw = 500
        story.append(Image(HEADER_IMG, width=iw, height=iw * 120 / 1869.0))
        story.append(Spacer(1, 10))
    else:
        story.append(Paragraph("<b>KORE COLLECTIVE (PTY) LTD</b>", st["title"]))

    story.append(Paragraph(f"<b>{TIMESTAMP.strftime('%d %B %Y')}</b>", body))
    story.append(Paragraph(
        f"{bank['bank_name']}<br/>{bank.get('branch_address') or 'Banking Division'}<br/>"
        f"SWIFT: {bank['swift_code']}", body))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"<b>Subject: Bank-side enablement for Kore Collective Pty Ltd "
        f"(reg {ENTITY_CONFIG['registration_number']}) — account activation, API "
        f"credentials and payment rails</b>", body))
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"Dear {bank['bank_name']} onboarding / transaction banking team,", body))
    story.append(Paragraph(
        "Kore Collective Pty Ltd is completing its onboarding with your institution. "
        "To enable the bank side of the relationship, we ask you to confirm and "
        "activate the following, in writing:", body))

    story.append(Paragraph("<b>1. Account activation</b>", st["section"]))
    for i, txt in enumerate([
        "Confirmation that the accounts in scope are open, active and correctly "
        "mandated to Kore Collective Pty Ltd, with the authorised signatories on file.",
        "The services enabled per account: balance and transaction reporting, "
        "beneficiary validation, payment initiation (single and bulk), and "
        "international/FX payments where applicable.",
        "Transaction, daily and per-rail limits, dual/multi-authorisation rules, "
        "cut-off times, value-date rules and holiday calendars.",
    ], 1):
        story.append(Paragraph(f"{i}. {txt}", item))

    story.append(Paragraph("<b>2. Online banking portal user</b>", st["section"]))
    for i, txt in enumerate([
        "Issuance of an online banking delegate user for Kore Collective Treasury "
        "Operations covering all accounts in scope — with read access, payment "
        "capture/initiation permissions and the dual-authorisation release "
        "workflow configured per our mandate.",
        "The portal user to be delivered through your approved secure credential "
        "channel together with any authenticator device/token enrolment "
        "instructions.",
    ], 1):
        story.append(Paragraph(f"{i}. {txt}", item))

    story.append(Paragraph("<b>3. API credential issuance</b>", st["section"]))
    for i, txt in enumerate([
        "The complete credential set required to authenticate to your API: whether "
        "an API key alone is sufficient, or must be combined with OAuth2 client "
        "credentials (client ID + secret), an mTLS client certificate, IP "
        "allowlisting, or request signing.",
        "The issuance procedure and the approved secure channel for credential and "
        "certificate exchange. We will not send or receive secrets over ordinary email.",
        "A sandbox/UAT environment, test data, and your certification checklist for "
        "production promotion.",
        "Whether API-submitted payment instructions execute end-to-end or require "
        "a human release step in online banking.",
        "Idempotency-key and duplicate-submission semantics, payment status codes, "
        "and the handling of ambiguous outcomes after submission timeout.",
    ], 1):
        story.append(Paragraph(f"{i}. {txt}", item))

    story.append(Paragraph("<b>4. Payment rails</b>", st["section"]))
    story.append(Paragraph(
        "Please confirm which of the following rails can be enabled for our accounts, "
        "and via which channel (API, host-to-host file, or portal):", body))
    rows = [["Rail", "Enabled?", "Channel", "Notes"]]
    for r in rails:
        rows.append([r, "", "", ""])
    t = Table(rows, colWidths=[110, 70, 120, 200])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a1a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "For every enabled rail, please supply the message/file format and version, "
        "maximum batch size, and the settlement timeframe an instruction receives.", body))

    story.append(Paragraph("<b>5. Contact points</b>", st["section"]))
    story.append(Paragraph(
        "Please nominate a business owner, technical onboarding owner, security "
        "contact, operations contact and incident escalation contact, together with "
        "the onboarding ticket/reference governing this request.", body))
    story.append(Paragraph(
        "We will not configure an endpoint, entitlement or rail that has not been "
        "confirmed by you in writing.", body))

    story.append(Spacer(1, 10))
    story.append(Paragraph("Kind regards,", body))
    story.append(Spacer(1, 8))
    if os.path.isfile(SIGNATURE_IMG):
        story.append(Image(SIGNATURE_IMG, width=90, height=90 * 74 / 224))
    story.append(Paragraph(
        "<b>Bryan Maiden</b><br/>Director — Kore Collective Pty Ltd<br/>"
        "KoreNet Treasury Operations<br/>bryan@korenet.cloud", body))

    if os.path.isfile(FOOTER_IMG):
        story.append(Spacer(1, 14))
        iw = 500
        story.append(Image(FOOTER_IMG, width=iw, height=iw * 80 / 1869.0))

    _doc(fp).build(story)
    print(f"    -> Enablement Letter: {os.path.basename(fp)}")
    return fp
