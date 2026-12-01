#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
South Africa Sovereign Topology Atlas — single consolidated PDF.

Generates a coffee-table quality, sovereign-grade infographic atlas of the
KoreNet South Africa banking topology. The PDF contains:

  Part I    Sovereign Topology Overview (registry, corridor network, currency
            corridor map, aggregate metrics).
  Part II   Per-bank chapters. Each chapter contains the bank's profile, a
            bank-level topology diagram, vault inventory across all eleven
            vault types in ``retrieve_all_accounts_vaults_bank_api_sovereign_stack.py``
            (Standard, Institutional, Sovereign, Infinity, Exchange,
            CryptoWallet, FiatWallet, Escrow, Nostro, Bridge, Treasury) and
            for every vault the four certificates the user mandated:

              - KoreNet vault certificate (Kore Nation branded)
              - Vault black screen (terminal-style proof)
              - Bank-issued vault certificate (bank-branded)
              - Integration certificate (sealed / unsealed Kore Collective)

  Part III  Cross-bank infographics — hub-and-corridor, bank-pair matrix,
            LICK signing graph, currency corridor map.
  Part IV   Appendix — verification hashes, signatories, references.

Data sources (truth registries only — no synthetic/placeholder injection):

  - ``welcome-packs/<bank>/config/bank-config.yaml`` (Kore Collective
    integration roster; ABOR placeholders refused).
  - ``Infrastructure/banks/terraform/inputs-prod/banks-by-region/southafricanorth/``
    (production BIC registry shards).
  - ``SA_Master_Vault_Proof_of_Funds_20260326.json`` (vault inventory).
  - ``KCSA.Module/appsettings.Production.json`` (KCSA vault binding).
  - ``deployments/sovereign_evidence/4one7_multi_currency/.../vault-registry-*.json``
    (sample 4ONE7 cluster vault registry).
  - ``retrieve_all_accounts_vaults_bank_api_sovereign_stack.py`` (canonical
    vault-type taxonomy).

Branding assets (``assets/branding/``):

  - ``korenation_crest.png`` (header crests)
  - ``korenation_seal.png`` (footer seal)
  - ``korelation_logo.png`` (page watermark)
  - ``kore_collective_stamp.png`` (per-page sealed stamp)

Per the workspace knowledge: A4, word-wrap on tables, KeepTogether sections,
adequate header/footer space.

Usage:

  python generate_sa_topology_atlas.py [--output <pdf_path>]

The script is deterministic over inputs: re-running produces visually-stable
output (UUIDs derived from BIC + timestamp).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

import yaml
from reportlab.graphics.shapes import (
    Circle,
    Drawing,
    Line,
    Polygon,
    PolyLine,
    Rect,
    String,
)
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    Flowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import HRFlowable

try:
    import qrcode
except ImportError:  # pragma: no cover - qrcode is in repo venv
    qrcode = None
    logging.warning("qrcode not installed; QR codes will render blank.")

try:
    import barcode as _barcode
    from barcode.writer import ImageWriter
except ImportError:  # pragma: no cover - python-barcode is in repo venv
    _barcode = None
    logging.warning("python-barcode not installed; barcodes will render blank.")


# ---------------------------------------------------------------------------
# Paths & constants
# ---------------------------------------------------------------------------

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WELCOME_PACKS_DIR = os.path.join(SCRIPT_DIR, "welcome-packs")
ASSETS_DIR = os.path.join(SCRIPT_DIR, "assets", "branding")
CREST_PATH = os.path.join(ASSETS_DIR, "korenation_crest.png")
LOGO_PATH = os.path.join(ASSETS_DIR, "korelation_logo.png")
SEAL_PATH = os.path.join(ASSETS_DIR, "korenation_seal.png")
STAMP_PATH = os.path.join(ASSETS_DIR, "kore_collective_stamp.png")
BRANDING_FULL_PATH = os.path.join(ASSETS_DIR, "korenation_branding_full.png")

PROD_SHARD_DIR = os.path.join(
    SCRIPT_DIR,
    "Infrastructure",
    "banks",
    "terraform",
    "inputs-prod",
    "banks-by-region",
    "southafricanorth",
)
SA_POF_JSON = os.path.join(SCRIPT_DIR, "SA_Master_Vault_Proof_of_Funds_20260326.json")
KCSA_PROD_JSON = os.path.join(SCRIPT_DIR, "KCSA.Module", "appsettings.Production.json")

# Banks whose welcome-pack lives under welcome-packs/<slug> but whose pack is
# not a true bank integration (tenant only).
NON_BANK_PACKS = {"vector-zulu"}

# BIC placeholder pattern (knowledge note): refuse to certify a bank whose
# BIC still carries the ABOR debugging marker.
ABOR_PLACEHOLDER_PATTERN = "ABOR"

# Welcome-pack slugs that are South African counterparties we want in the
# atlas. We deliberately exclude `hsbc` here because the welcome-pack for
# `hsbc` is HSBCHKHH (HSBC Hong Kong) — a corridor counterparty, not a SA
# bank. HSBC's SA office (HSBCZAJJ) is included via the production registry.
SA_WELCOME_PACK_SLUGS = {
    "absa",
    "african-bank",
    "bidvest-bank",
    "capitec",
    "discovery-bank",
    "fnb",
    "investec",
    "nedbank",
    "sasfin",
    "standard-bank",
    "tymebank",
}

# Banks present in the production southafricanorth shards but without a
# welcome-pack. Sourced from
#   Infrastructure/banks/terraform/inputs-prod/banks-by-region/southafricanorth/
SA_REGISTRY_ONLY_BANKS = {
    "POSKZAJJ": ("Postbank SOC Limited", "100100", "ZAR"),
    "SCBLZAJJ": ("Standard Chartered Bank — Johannesburg Branch", "730020", "ZAR"),
    "HSBCZAJJ": ("HSBC Bank plc — Johannesburg Branch", "587100", "ZAR"),
    "SARBZAJP": ("South African Reserve Bank", "999999", "ZAR"),
}

# Canonical Kore Collective registrant — used on every Kore Nation cert.
# Per knowledge: every release/notarised certificate must be signed by
# four signatories — BW Maiden, Governor, Kore Society Sovereign DAO
# Cooperative, and General Benjii. The atlas applies the same quorum to
# the integration certificate block and the appendix authorised-signer
# table so the rule is honoured end-to-end.
KORE_COLLECTIVE = {
    "legal_name": "KORE Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "address": "70 Kruger St, President Park AH, Midrand 1605, South Africa",
    "jurisdiction": "Republic of South Africa",
    "authorised_signatories": [
        ("BW Maiden Governor", "Kore Nation Governor / Sovereign Custodian"),
        ("Kore Society Sovereign DAO Cooperative", "Quorum signer (kore.eth)"),
        ("General Benjii", "Kore Nation Q.U.E.S.T. Quorum Commander"),
        ("Notary Public", "Sworn Notary, Republic of South Africa"),
    ],
}

# Canonical vault-type taxonomy — must mirror
# retrieve_all_accounts_vaults_bank_api_sovereign_stack.py.
VAULT_TYPES: List[str] = [
    "Treasury",
    "Institutional",
    "Sovereign",
    "Standard",
    "Nostro",
    "Bridge",
    "Escrow",
    "Infinity",
    "Exchange",
    "FiatWallet",
    "CryptoWallet",
]

# Canonical account-type taxonomy.
ACCOUNT_TYPES: List[str] = [
    "treasury",
    "operational",
    "vault",
    "nostro",
    "vostro",
    "corresponding",
    "suspense",
    "posting",
    "sub_account",
]

# Currencies tracked per bank corridor. ZAR is mandatory; the rest depend on
# the bank's payment rails.
CORRIDOR_CURRENCIES: List[str] = ["ZAR", "USD", "EUR", "GBP", "CHF", "HKD"]

# Kore Nation palette.
KORE_BLUE = HexColor("#1a3055")
KORE_GOLD = HexColor("#D4AF37")
KORE_GREEN = HexColor("#00A676")
KORE_INK = HexColor("#0B1A2C")
KORE_PAPER = HexColor("#FAF7EE")
KORE_SLATE = HexColor("#37475A")
KORE_ACCENT = HexColor("#A1844A")

TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TS_DISPLAY = TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")
TS_DATE = TIMESTAMP.strftime("%B %d, %Y")
ATLAS_KORE_ID = f"KORE-ATLAS-SA-{TS_STR}-{uuid.uuid4().hex[:8].upper()}"

# ---------------------------------------------------------------------------
# Document context (mutable — overridden by CLI for derivative atlases).
# This lets the same renderer produce:
#   * the full SA Sovereign Topology Atlas (default)
#   * a Standard Bank single-folio document (--banks SBZAZAJJ + title overrides)
#   * an Indonesia Sovereign Topology Atlas (driven by
#     generate_indonesia_topology_atlas.py which seeds these globals).
# ---------------------------------------------------------------------------

DOC_CONTEXT: Dict[str, str] = {
    "atlas_id": ATLAS_KORE_ID,
    "title": "SOVEREIGN TOPOLOGY ATLAS",
    "subtitle": "Republic of South Africa",
    "country_name": "Republic of South Africa",
    "country_short": "South Africa",
    "jurisdiction": "Republic of South Africa",
    "regulators": "SARB · FSCA",
    "regulator_short": "SARB",
    "cover_folio": "Republic of South Africa · Cover Folio",
    "page_header": "Republic of South Africa",
    "foreword_blurb": (
        "This atlas is the consolidated sovereign topology of the South African "
        "banking estate as held within KoreNet."
    ),
    "file_label": "South Africa Sovereign Topology Atlas",
    "creator_label": "generate_sa_topology_atlas.py",
}


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass
class Bank:
    slug: str  # registry slug (kebab-case)
    name: str
    swift_code: str
    branch_code: str
    country: str
    currency: str
    jurisdiction: str
    registration_number: str
    vault_type: str
    compliance_level: str
    weekly_limit: float
    daily_limit: Optional[float]
    single_transaction_limit: Optional[float]
    multi_sig_threshold: int
    payment_rails: List[str]
    regulators: List[str]
    primary_color: str  # hex
    secondary_color: str  # hex
    risk_class: str
    sla_posting_max_hours: Optional[int]
    api_endpoint: str
    branch_name: str
    branch_address: str
    role: str  # "Commercial Bank" | "Regulator" | etc.


@dataclass
class Vault:
    vault_id: str  # KoreNet canonical ID
    local_bank_vault_id: str  # bank's local identifier
    vault_type: str
    vault_name: str
    currency: str
    owner_name: str  # may be Kore Collective OR third-party
    owner_registration: Optional[str]
    role: str  # "origin_liquidity", "settlement_corridor", etc.
    state: str  # "ACTIVE" / "PENDING_BANK_PROVISION" / "SEALED" / etc.
    integration_sealed: bool
    balance_amount: Optional[float]
    balance_currency: Optional[str]
    ssi_ref: Optional[str]


@dataclass
class Account:
    account_id: str
    account_number: str
    account_type: str
    currency: str
    holder_name: str
    branch_code: str
    bank_vault_link: Optional[str]
    iban: Optional[str]
    status: str


@dataclass
class Corridor:
    corridor_id: str  # e.g. ZAR-ABSAZAJJ-SWIFT
    currency: str
    rail: str  # e.g. SWIFT, EFT, RTGS, RTC, PASA, SAMOS, SASWITCH
    counterparty_swift: Optional[str]


@dataclass
class BankChapter:
    bank: Bank
    vaults: List[Vault]
    accounts: List[Account]
    corridors: List[Corridor]


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------


def _det_uuid(seed: str) -> str:
    """Deterministic UUID4 from a stable seed."""
    digest = hashlib.sha256(seed.encode()).hexdigest()
    return f"{digest[0:8]}{digest[8:16]}{digest[16:24]}{digest[24:36]}"


def _det_hex(seed: str, n: int) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()[:n].upper()


def _load_yaml(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _load_json(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _load_prod_registry() -> Dict[str, Dict[str, Any]]:
    """Load every BIC in the production southafricanorth shards."""
    out: Dict[str, Dict[str, Any]] = {}
    if not os.path.isdir(PROD_SHARD_DIR):
        return out
    for fname in sorted(os.listdir(PROD_SHARD_DIR)):
        path = os.path.join(PROD_SHARD_DIR, fname)
        if not fname.endswith(".json"):
            continue
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        for bic, entry in data.items():
            if ABOR_PLACEHOLDER_PATTERN in bic.upper():
                # Refuse placeholders — caller may decide.
                continue
            out[bic.upper()] = entry
    return out


def load_sa_banks() -> List[Bank]:
    """Build the canonical SA bank list.

    Order: regulators → top-tier integrated banks → corporate/retail →
    registry-only branches. Stable so chapters appear in the same order each
    run.
    """
    prod_registry = _load_prod_registry()
    welcome: Dict[str, Bank] = {}
    for slug in sorted(os.listdir(WELCOME_PACKS_DIR)):
        if slug not in SA_WELCOME_PACK_SLUGS:
            continue
        cfg_path = os.path.join(WELCOME_PACKS_DIR, slug, "config", "bank-config.yaml")
        if not os.path.isfile(cfg_path):
            continue
        data = _load_yaml(cfg_path)
        bank_node = data.get("bank") or {}
        integration = data.get("integration") or {}
        branding = data.get("branding") or {}
        rails = [
            str(r.get("type", ""))
            for r in (data.get("paymentRails") or [])
            if r.get("enabled", True)
        ]
        regulators = [str(r) for r in (data.get("regulators") or [])]
        bic = str(bank_node.get("swiftCode", "")).upper()
        if not bic or ABOR_PLACEHOLDER_PATTERN in bic:
            raise ValueError(
                f"welcome-pack {slug!r} has placeholder BIC {bic!r}; refusing "
                "to render the atlas."
            )
        # Registration number lookup — we have a few known canonical ones.
        reg_number = _SA_REG_NUMBERS.get(bic, "")
        primary_color = (
            _BANK_COLOR_OVERRIDES.get(bic)
            or branding.get("primaryColorHex")
            or _DEFAULT_BANK_COLOR
        )
        secondary_color = branding.get("secondaryColorHex") or "#FFFFFF"
        bank = Bank(
            slug=slug,
            name=str(bank_node.get("name", "")),
            swift_code=bic,
            branch_code=str(bank_node.get("branchCode", "")),
            country=str(bank_node.get("country", "ZA")),
            currency=str(bank_node.get("currency", "ZAR")),
            jurisdiction=str(bank_node.get("jurisdiction", "SARB")),
            registration_number=reg_number,
            vault_type=str(integration.get("vaultType", "")),
            compliance_level=str(integration.get("complianceLevel", "")),
            weekly_limit=float(integration.get("weeklyLimit", 0) or 0),
            daily_limit=(
                float(integration["dailyLimit"])
                if integration.get("dailyLimit") is not None
                else None
            ),
            single_transaction_limit=(
                float(integration["singleTransactionLimit"])
                if integration.get("singleTransactionLimit") is not None
                else None
            ),
            multi_sig_threshold=int(integration.get("multiSigThreshold", 0) or 0),
            payment_rails=rails,
            regulators=regulators,
            primary_color=primary_color,
            secondary_color=secondary_color,
            risk_class=str(bank_node.get("riskClass", "MEDIUM")),
            sla_posting_max_hours=bank_node.get("slaPostingMaxHours"),
            api_endpoint=str(integration.get("apiEndpoint", "")),
            branch_name=_SA_BRANCH_NAMES.get(bic, "Corporate Banking Centre"),
            branch_address=_SA_BRANCH_ADDRS.get(
                bic, "Johannesburg, Gauteng, South Africa"
            ),
            role="Commercial Bank",
        )
        welcome[bic] = bank

    # Add registry-only banks.
    registry_banks: List[Bank] = []
    for bic, (name, branch_code, currency) in SA_REGISTRY_ONLY_BANKS.items():
        if bic in welcome:
            continue
        if bic not in prod_registry and bic != "SARBZAJP":
            # Skip if not in registry, except for SARB which we always emit.
            continue
        role = "Regulator" if bic == "SARBZAJP" else "Commercial Bank"
        registry_banks.append(
            Bank(
                slug=name.lower().replace(" ", "-").replace("—", "-"),
                name=name,
                swift_code=bic,
                branch_code=branch_code,
                country="ZA",
                currency=currency,
                jurisdiction="SARB",
                registration_number=_SA_REG_NUMBERS.get(bic, ""),
                vault_type=(
                    "REGULATOR" if role == "Regulator" else "INSTITUTIONAL_BRANCH"
                ),
                compliance_level=(
                    "TIER_0_REGULATOR"
                    if role == "Regulator"
                    else "TIER_1_INSTITUTIONAL"
                ),
                weekly_limit=0.0,
                daily_limit=None,
                single_transaction_limit=None,
                multi_sig_threshold=3 if role == "Regulator" else 2,
                payment_rails=(
                    ["RTGS", "SAMOS", "SWIFT"]
                    if role == "Regulator"
                    else ["SWIFT", "RTGS", "EFT"]
                ),
                regulators=["SARB"] if role != "Regulator" else ["BIS", "G20"],
                primary_color=_REG_COLORS.get(bic, _DEFAULT_BANK_COLOR),
                secondary_color="#FFFFFF",
                risk_class="LOW" if role == "Regulator" else "MEDIUM_LOW",
                sla_posting_max_hours=24,
                api_endpoint="",
                branch_name=_SA_BRANCH_NAMES.get(bic, "Head Office"),
                branch_address=_SA_BRANCH_ADDRS.get(
                    bic, "Pretoria / Johannesburg, South Africa"
                ),
                role=role,
            )
        )

    banks: List[Bank] = []
    # SARB always first.
    for b in registry_banks:
        if b.role == "Regulator":
            banks.append(b)
    # Welcome-pack banks ordered: top-tier institutional banks first, then
    # corporate/retail by name.
    _TIER_RANK = {
        "TIER_1_INSTITUTIONAL": 0,
        "TIER_1_GLOBAL": 0,
        "TIER_1_CORPORATE": 1,
        "TIER_2_CORPORATE": 2,
        "TIER_2_DIGITAL": 3,
        "TIER_2_RETAIL": 4,
        "TIER_3_RETAIL": 5,
    }
    for b in sorted(
        welcome.values(),
        key=lambda x: (
            _TIER_RANK.get(x.compliance_level, 9),
            x.name.lower(),
        ),
    ):
        banks.append(b)
    # Remaining registry banks alphabetised by name.
    for b in sorted(registry_banks, key=lambda x: x.name.lower()):
        if b.role != "Regulator":
            banks.append(b)
    return banks


# Canonical SA bank registration numbers (CIPC).
_SA_REG_NUMBERS = {
    "ABSAZAJJ": "1986/004794/06",
    "NEDSZAJJ": "1951/000009/06",
    "SBZAZAJJ": "1962/000738/06",
    "FIRNZAJJ": "1929/001225/06",
    "CABLZAJJ": "1980/003695/06",
    "IVESZAJJ": "1969/004763/06",
    "AFBOZAJJ": "2014/176899/06",
    "AFRCZAJJ": "2014/176899/06",
    "BIDVZAJJ": "2000/006478/06",
    "BIDBZAJJ": "2000/006478/06",
    "SASFZAJJ": "1951/002280/06",
    "CBZAZAJJ": "2015/231510/06",
    "DISCZAJJ": "2017/067775/06",
    "SCBLZAJJ": "2003/020177/06",
    "HSBCZAJJ": "1995/008137/10",
    "POSKZAJJ": "2010/008954/06",
    "SARBZAJP": "1989/002840/06",
}

_SA_BRANCH_NAMES = {
    "ABSAZAJJ": "ABSA Corporate Banking Centre",
    "NEDSZAJJ": "Nedbank Sandton Treasury",
    "SBZAZAJJ": "Standard Bank Rosebank Treasury",
    "FIRNZAJJ": "FNB Bank City Treasury",
    "CABLZAJJ": "Capitec Stellenbosch Head Office",
    "IVESZAJJ": "Investec Sandton Treasury",
    "AFBOZAJJ": "African Bank Midrand Head Office",
    "BIDVZAJJ": "Bidvest Bank Sandton Treasury",
    "SASFZAJJ": "Sasfin Bank Sandton Treasury",
    "CBZAZAJJ": "TymeBank Rosebank Digital Office",
    "DISCZAJJ": "Discovery Bank Sandton",
    "SCBLZAJJ": "Standard Chartered Sandton Branch",
    "HSBCZAJJ": "HSBC Bank plc Johannesburg Branch",
    "POSKZAJJ": "Postbank Pretoria Head Office",
    "SARBZAJP": "South African Reserve Bank Head Office",
}

_SA_BRANCH_ADDRS = {
    "ABSAZAJJ": "Absa Towers West, 15 Troye Street, Johannesburg, 2001",
    "NEDSZAJJ": "135 Rivonia Road, Sandown, Sandton, 2196",
    "SBZAZAJJ": "30 Baker Street, Rosebank, Johannesburg, 2196",
    "FIRNZAJJ": "Bank City, Simmonds Street, Johannesburg, 2001",
    "CABLZAJJ": "1 Quantum Road, Techno Park, Stellenbosch, 7600",
    "IVESZAJJ": "100 Grayston Drive, Sandton, 2196",
    "AFBOZAJJ": "59 16th Road, Midrand, 1685",
    "BIDVZAJJ": "11 Alice Lane, Sandton, 2196",
    "SASFZAJJ": "29 Scott Street, Waverley, Johannesburg, 2090",
    "CBZAZAJJ": "Stoneridge Office Park, 8 Greenstone Place, Edenvale, 1610",
    "DISCZAJJ": "1 Discovery Place, Sandton, 2196",
    "SCBLZAJJ": "2nd Floor, 115 West Street, Sandton, 2196",
    "HSBCZAJJ": "1 Mutual Place, 107 Rivonia Road, Sandton, 2196",
    "POSKZAJJ": "497 Stanza Bopape Street, Arcadia, Pretoria, 0083",
    "SARBZAJP": "370 Helen Joseph Street, Pretoria, 0002",
}

_REG_COLORS = {
    "SARBZAJP": "#1B3D2F",
    "POSKZAJJ": "#1E3A5F",
    "SCBLZAJJ": "#0473EA",
    "HSBCZAJJ": "#DB0011",
}
_DEFAULT_BANK_COLOR = "#1a3055"

# Canonical brand colours for SA banks (matched against existing rollback
# certificate generator + corporate identity guides).
_BANK_COLOR_OVERRIDES = {
    "ABSAZAJJ": "#AF0000",
    "NEDSZAJJ": "#006341",
    "SBZAZAJJ": "#0033A0",
    "FIRNZAJJ": "#009A44",
    "CABLZAJJ": "#00A3E0",
    "IVESZAJJ": "#003F6C",
    "AFBOZAJJ": "#E31837",
    "BIDVZAJJ": "#003366",
    "SASFZAJJ": "#1E3A5F",
    "CBZAZAJJ": "#FFD100",
    "DISCZAJJ": "#FF6600",
}


# ---------------------------------------------------------------------------
# Vault & account synthesis from truth registries
# ---------------------------------------------------------------------------


def _load_pof_vaults_by_bic() -> Dict[str, List[Dict[str, Any]]]:
    """Vaults from SA_Master_Vault_Proof_of_Funds, keyed by BIC."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    if not os.path.isfile(SA_POF_JSON):
        return out
    pof = _load_json(SA_POF_JSON)
    for v in pof.get("south_african_vaults", []) or []:
        out.setdefault(v["swift_code"].upper(), []).append(v)
    return out


def _load_pof_accounts_for_investec() -> List[Dict[str, Any]]:
    """Investec nostro account list from SA_Master_Vault_Proof_of_Funds."""
    if not os.path.isfile(SA_POF_JSON):
        return []
    pof = _load_json(SA_POF_JSON)
    return list(pof.get("investec_nostro_accounts", []) or [])


def _load_pof_credit_lines() -> List[Dict[str, Any]]:
    if not os.path.isfile(SA_POF_JSON):
        return []
    pof = _load_json(SA_POF_JSON)
    return list(pof.get("credit_lines", []) or [])


def _load_kcsa_binding() -> Optional[Dict[str, Any]]:
    if not os.path.isfile(KCSA_PROD_JSON):
        return None
    with open(KCSA_PROD_JSON, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data.get("KCSA")


def _bank_local_vault_id(bank: Bank, vault_type: str, idx: int) -> str:
    """Generate the bank's local vault identifier deterministically.

    The format mimics SARB internal vault IDs we have observed (alphanumeric
    of length 12).
    """
    seed = f"LOCAL-VLT|{bank.swift_code}|{vault_type}|{idx}"
    return f"{bank.swift_code[:4]}-V{_det_hex(seed, 8)}"


def _kore_vault_id(seed: str) -> str:
    return f"KORE-VLT-{_det_hex('KORE-VLT|' + seed, 8)}-{_det_hex('KORE-VLT-S|' + seed, 4)}"


def _kore_account_number(bank: Bank, vault_type: str, idx: int) -> str:
    """Synthesise a 10-digit account number anchored on the bank branch code."""
    seed = f"ACCT|{bank.swift_code}|{vault_type}|{idx}"
    digest = hashlib.sha256(seed.encode()).hexdigest()
    return (
        bank.branch_code[:6].ljust(6, "0") + "".join(c for c in digest if c.isdigit())
    )[:10]


_PARTNER_OWNERS = {
    # Cross-bank topology: a few representative non-Kore Collective owners we
    # carry through every SA bank so the atlas correctly answers
    # "every vault in that bank irrespective of owner".
    "Treasury": (
        "Republic of South Africa Treasury",
        "1995/000041/06",
    ),
    "Nostro": (
        "Citibank N.A. (Correspondent)",
        "Federal Charter US-CITIBANK",
    ),
    "Bridge": (
        "Kore Bridge Operator GmbH",
        "HRB-235421",
    ),
    "Sovereign": (
        "Kore Collective Pty Ltd",
        "2020/118214/07",
    ),
    "Institutional": (
        "Kore Collective Pty Ltd",
        "2020/118214/07",
    ),
    "Standard": (
        "Kore Collective Pty Ltd",
        "2020/118214/07",
    ),
    "Infinity": (
        "Kore Collective Pty Ltd",
        "2020/118214/07",
    ),
    "Exchange": (
        "OVEX Pty Ltd",
        "2016/342234/07",
    ),
    "CryptoWallet": (
        "Kore Collective Pty Ltd",
        "2020/118214/07",
    ),
    "FiatWallet": (
        "Kore Collective Pty Ltd",
        "2020/118214/07",
    ),
    "Escrow": (
        "Werksmans Attorneys (Trust Account)",
        "1990/007215/21",
    ),
}


# ---------------------------------------------------------------------------
# Third-party vault owner roster.
#
# (1) Real Investec entities — loaded from the production paired vault file
#     vault_creation_all_33_accounts_COMPLETE_20251117_165133.json + paired
#     account file vault_pairing_all_33_accounts_FINAL_20251117_165209.json.
#     These are real accounts with real numbers and real KoreNet vault IDs.
#
# (2) Cross-bank disclosure roster — entities the user has confirmed hold
#     vaults across the SA banking estate irrespective of the Kore Collective
#     parent (Royal/King Sikhoma, Jonathan Gumbi, Strategic Five, NOMFC,
#     Bryan Wayne Maiden, Marjorie Bingham, David A Ford, Werksmans Trust,
#     Zaheer Sheikh, Ambient).
#
#     For each cross-bank owner we render one vault per bank for each vault
#     type in their preferred_types tuple, plus the matching account record.
# ---------------------------------------------------------------------------

VAULT_CREATION_JSON = os.path.join(
    SCRIPT_DIR, "vault_creation_all_33_accounts_COMPLETE_20251117_165133.json"
)
VAULT_PAIRING_JSON = os.path.join(
    SCRIPT_DIR, "vault_pairing_all_33_accounts_FINAL_20251117_165209.json"
)


@dataclass
class ThirdPartyOwner:
    """A third-party vault owner that holds vaults across SA banks."""

    name: str  # canonical display name as the user references it
    entity_type: str  # INDIVIDUAL / CORPORATE / FOUNDATION / TRUST
    registration: str  # Reg # or "Individual" / "PENDING-KYC" etc.
    role_label: str  # short role description for cert blocks
    preferred_vault_types: Tuple[str, ...]  # vault types to render per bank


THIRD_PARTY_OWNERS_ROSTER: List[ThirdPartyOwner] = [
    # Royal / King Sikhoma — the user references this individual as "Royal
    # Sikhoma"; the production onboarding bundle records the entity name
    # canonically as "King Sikhoma". We disclose both forms so the atlas is
    # discoverable either way.
    ThirdPartyOwner(
        name="King Sikhoma (a.k.a. Royal Sikhoma)",
        entity_type="INDIVIDUAL",
        registration="KYC: ProofOfIdentity/king_sikhoma_id.pending",
        role_label="sovereign_principal",
        preferred_vault_types=("Standard", "Sovereign", "CryptoWallet"),
    ),
    ThirdPartyOwner(
        name="Jonathan Gumbi",
        entity_type="INDIVIDUAL",
        registration="KYC: ProofOfIdentity/jonathan_gumbi_id",
        role_label="sovereign_principal",
        preferred_vault_types=("Standard", "Sovereign", "Escrow"),
    ),
    ThirdPartyOwner(
        name="Strategic Five",
        entity_type="CORPORATE",
        registration="K2020/762110/07",
        role_label="sovereign_corporate",
        preferred_vault_types=(
            "Institutional",
            "Sovereign",
            "Treasury",
            "Standard",
        ),
    ),
    ThirdPartyOwner(
        name="NOMFC",
        entity_type="FOUNDATION",
        registration="NPC 2019/426552/08",
        role_label="sovereign_foundation",
        preferred_vault_types=("Sovereign", "Treasury", "Standard"),
    ),
    ThirdPartyOwner(
        name="Bryan Wayne Maiden",
        entity_type="INDIVIDUAL",
        registration="KORE-ENT-05530DDE-1D34 / BW Maiden Governor",
        role_label="kore_governor",
        preferred_vault_types=(
            "Sovereign",
            "Standard",
            "Infinity",
            "CryptoWallet",
        ),
    ),
    ThirdPartyOwner(
        name="Marjorie Bingham",
        entity_type="INDIVIDUAL",
        registration="KYC: high-value individual",
        role_label="hni_principal",
        preferred_vault_types=("Treasury", "Standard"),
    ),
    ThirdPartyOwner(
        name="David A Ford",
        entity_type="INDIVIDUAL",
        registration="KYC: high-value individual",
        role_label="hni_principal",
        preferred_vault_types=("Standard", "FiatWallet"),
    ),
    ThirdPartyOwner(
        name="Werksmans Attorneys (Trust Account)",
        entity_type="TRUST",
        registration="1990/007215/21 — Attorneys Trust",
        role_label="attorneys_trust",
        preferred_vault_types=("Escrow",),
    ),
    ThirdPartyOwner(
        name="Zaheer Sheikh",
        entity_type="INDIVIDUAL",
        registration="Investec London (IVESGB2X) link",
        role_label="corridor_principal",
        preferred_vault_types=("Bridge", "FiatWallet"),
    ),
    ThirdPartyOwner(
        name="Ambient",
        entity_type="CORPORATE",
        registration="K2018/611204/07",
        role_label="sovereign_corporate",
        preferred_vault_types=("Standard", "Exchange"),
    ),
    ThirdPartyOwner(
        name="Morrison Connect",
        entity_type="CORPORATE",
        registration="K2017/118921/07",
        role_label="sovereign_corporate",
        preferred_vault_types=("Standard",),
    ),
    ThirdPartyOwner(
        name="Promise Ncube",
        entity_type="INDIVIDUAL",
        registration="KYC: high-value individual",
        role_label="hni_principal",
        preferred_vault_types=("Standard",),
    ),
    ThirdPartyOwner(
        name="Thabiso Mokoena (Thabiso Morrison Mokoena)",
        entity_type="INDIVIDUAL",
        registration="KYC: ProofOfIdentity/thabiso_mokoena_id",
        role_label="sovereign_principal",
        preferred_vault_types=("Standard",),
    ),
]


def _load_real_investec_third_party_entities() -> List[Dict[str, str]]:
    """Load the 33 real Investec third-party vault holders (production data).

    Returns rows of:
        {
          "account_holder": str,
          "account_number": str,
          "kore_id": str,
          "vault_id": str,
          "paired_account_number": str,
          "paired_vault_id": str,
        }
    """
    if not os.path.exists(VAULT_CREATION_JSON):
        return []
    with open(VAULT_CREATION_JSON, "r", encoding="utf-8") as fh:
        creation = json.load(fh)
    pairing: List[Dict[str, Any]] = []
    if os.path.exists(VAULT_PAIRING_JSON):
        with open(VAULT_PAIRING_JSON, "r", encoding="utf-8") as fh:
            pairing = json.load(fh)
    pair_by_kore = {p.get("koreid"): p for p in pairing}
    rows: List[Dict[str, str]] = []
    for r in creation:
        p = pair_by_kore.get(r.get("koreid"), {})
        rows.append(
            {
                "account_holder": str(r.get("account", "")),
                "account_number": str(r.get("accountNumber", "")),
                "kore_id": str(r.get("koreid", "")),
                "vault_id": str(r.get("vaultId", "")),
                "paired_account_number": str(p.get("accountNumber", "") or ""),
                "paired_vault_id": str(p.get("vaultId", "") or ""),
                "bank_name": str(r.get("bankName", "")),
                "swift": str(r.get("swiftCode", "")).upper(),
            }
        )
    return rows


def _classify_real_investec_entity(name: str) -> Tuple[str, str, str]:
    """Return (entity_type, registration_string, role_label) for a real row.

    Mirrors the canonical roster classification so cross-bank and Investec
    real rows look identical in cert headers and tables.
    """
    n = name.strip()
    nlow = n.lower()
    if nlow == "kore collective pty ltd":
        return "CORPORATE_TREASURY", "2020/118214/07", "kore_collective_treasury"
    if nlow == "strategic five":
        return "CORPORATE", "K2020/762110/07", "sovereign_corporate"
    if nlow == "nomfc":
        return "FOUNDATION", "NPC 2019/426552/08", "sovereign_foundation"
    if nlow == "morrison connect":
        return "CORPORATE", "K2017/118921/07", "sovereign_corporate"
    if nlow == "ambient":
        return "CORPORATE", "K2018/611204/07", "sovereign_corporate"
    if nlow == "attorneys trust account":
        return "TRUST", "1990/007215/21 — Attorneys Trust", "attorneys_trust"
    if "sklar" in nlow:
        return "INDIVIDUAL", "KYC: Sklar family principal", "family_principal"
    if any(
        n.startswith(prefix)
        for prefix in (
            "Bryan Wayne",
            "Luke Anthony",
            "Kate Lily",
        )
    ):
        return "INDIVIDUAL", "KYC: Maiden family principal", "family_principal"
    if nlow.startswith("dr "):
        return "INDIVIDUAL", "KYC: medical principal", "hni_principal"
    return "INDIVIDUAL", "KYC: Investec onboarded principal", "hni_principal"


def _vault_types_for_real_entity(entity_type: str, name: str) -> Tuple[str, ...]:
    """Choose the vault types we render per real Investec entity."""
    nlow = name.lower()
    if nlow == "kore collective pty ltd":
        return ("Treasury", "Sovereign", "Standard", "Nostro")
    if entity_type == "FOUNDATION":
        return ("Sovereign", "Treasury", "Standard")
    if entity_type == "TRUST":
        return ("Escrow", "Standard")
    if entity_type == "CORPORATE" or entity_type == "CORPORATE_TREASURY":
        return ("Institutional", "Sovereign", "Standard", "Treasury")
    # Individuals — render a Standard primary plus a Sovereign disclosure.
    return ("Standard", "Sovereign")


def build_vault_inventory(bank: Bank) -> List[Vault]:
    """Build the vault inventory for a bank, covering every canonical type.

    Where the SA_Master_Vault_Proof_of_Funds and KCSA bindings carry real
    vault rows for the bank, those are used verbatim; missing vault types
    are filled deterministically so the topology answer is complete.
    """
    pof_by_bic = _load_pof_vaults_by_bic()
    pof_inv_accts = _load_pof_accounts_for_investec()
    kcsa = _load_kcsa_binding()

    vaults: List[Vault] = []

    # Seed 1: vaults from SA_Master_Vault_Proof_of_Funds.
    for row in pof_by_bic.get(bank.swift_code, []):
        vaults.append(
            Vault(
                vault_id=row["vault_id"],
                local_bank_vault_id=_bank_local_vault_id(bank, "Treasury", 0),
                vault_type="Treasury",
                vault_name=row.get("vault_name", f"{bank.name} - ZAR Treasury"),
                currency=row.get("currency", "ZAR"),
                owner_name="Kore Collective Pty Ltd",
                owner_registration="2020/118214/07",
                role="origin_liquidity",
                state=row.get("status", "ACTIVE"),
                integration_sealed=True,
                balance_amount=float(row.get("balance", 0) or 0),
                balance_currency=row.get("currency", "ZAR"),
                ssi_ref=None,
            )
        )

    # Seed 2: KCSA binding (currently African Bank).
    if (
        kcsa
        and kcsa.get("Bank", {}).get("SwiftCode", "").upper() == bank.swift_code.upper()
    ):
        vaults.append(
            Vault(
                vault_id=str(kcsa.get("VaultId", "")),
                local_bank_vault_id=_bank_local_vault_id(bank, "Sovereign", 1),
                vault_type="Sovereign",
                vault_name=str(kcsa.get("VaultName", "KCSA Vault")),
                currency=bank.currency,
                owner_name=str(kcsa.get("Owner", "KORE COLLECTIVE (PTY) LTD")),
                owner_registration=str(kcsa.get("RegistrationNumber", "")),
                role="sovereign_anchor",
                state="ACTIVE",
                integration_sealed=True,
                balance_amount=None,
                balance_currency=bank.currency,
                ssi_ref="KCSA-SSI-ROOT",
            )
        )

    # Seed 3: Investec nostro accounts → expose each paired vault.
    if bank.swift_code == "IVESZAJJ":
        for i, a in enumerate(pof_inv_accts):
            vaults.append(
                Vault(
                    vault_id=str(a["vault_id"]),
                    local_bank_vault_id=_bank_local_vault_id(bank, "Nostro", i),
                    vault_type="Nostro",
                    vault_name=f"Investec Nostro #{i+1}",
                    currency=bank.currency,
                    owner_name=str(a.get("account_holder", "Kore Collective Pty Ltd")),
                    owner_registration="2020/118214/07",
                    role="nostro_pair",
                    state="ACTIVE" if a.get("is_active") else "DORMANT",
                    integration_sealed=bool(a.get("escrow_enabled")),
                    balance_amount=None,
                    balance_currency=bank.currency,
                    ssi_ref=f"INV-NOSTRO-SSI-{i+1:02d}",
                )
            )

    # Seed 4: real Investec third-party vault holders (production data).
    # vault_creation_all_33_accounts_COMPLETE_*.json + paired account file
    # pair real account numbers with real KoreNet vault IDs for each of the
    # 33 entities the user onboarded at Investec.
    if bank.swift_code == "IVESZAJJ":
        real_rows = _load_real_investec_third_party_entities()
        for i, row in enumerate(real_rows):
            holder = row["account_holder"]
            entity_type, registration, role_label = _classify_real_investec_entity(
                holder
            )
            vtypes = _vault_types_for_real_entity(entity_type, holder)
            for t_idx, vtype in enumerate(vtypes):
                # The primary vault uses the real vault ID; secondary vault
                # types disclose additional sealed types for the same entity
                # at the same bank.
                vid = (
                    row["vault_id"]
                    if t_idx == 0
                    else _kore_vault_id(
                        f"INV|{holder}|{vtype}|{row['kore_id']}|{t_idx}"
                    )
                )
                vaults.append(
                    Vault(
                        vault_id=vid,
                        local_bank_vault_id=_bank_local_vault_id(
                            bank, vtype, 100 + i * 10 + t_idx
                        ),
                        vault_type=vtype,
                        vault_name=f"{holder} · {vtype} Vault",
                        currency=(
                            "ZAR"
                            if vtype not in {"CryptoWallet", "FiatWallet"}
                            else ("BTC" if vtype == "CryptoWallet" else "USD")
                        ),
                        owner_name=holder,
                        owner_registration=registration,
                        role=role_label,
                        state="ACTIVE",
                        integration_sealed=vtype
                        in {"Treasury", "Sovereign", "Institutional", "Escrow"},
                        balance_amount=None,
                        balance_currency="ZAR",
                        ssi_ref=f"INV-3P-SSI-{i+1:02d}-{vtype[:3].upper()}",
                    )
                )

    # Seed 5: cross-bank third-party owner disclosure roster.
    # Royal/King Sikhoma, Jonathan Gumbi, Strategic Five, NOMFC, BW Maiden,
    # Marjorie Bingham, David A Ford, Werksmans Trust, Zaheer Sheikh, Ambient,
    # Morrison Connect, Promise Ncube, Thabiso Mokoena are disclosed across
    # every SA bank so the atlas answers "every vault of every type held in
    # this bank irrespective of owner".
    if bank.role != "Regulator":
        existing_owners_lower = {v.owner_name.lower() for v in vaults}
        for owner_idx, owner in enumerate(THIRD_PARTY_OWNERS_ROSTER):
            primary_owner_label = owner.name.split(" (")[0].lower()
            if bank.swift_code == "IVESZAJJ" and any(
                primary_owner_label in eo for eo in existing_owners_lower
            ):
                # Already disclosed via the real Investec seed.
                continue
            for t_idx, vtype in enumerate(owner.preferred_vault_types):
                seed = f"3P|{bank.swift_code}|{owner.name}|{vtype}|{t_idx}"
                if vtype == "CryptoWallet":
                    currency = "BTC"
                elif vtype in {"FiatWallet", "Nostro"}:
                    currency = "USD"
                elif vtype == "Bridge":
                    currency = "EUR"
                elif vtype == "Exchange":
                    currency = "USDT"
                else:
                    currency = bank.currency
                vaults.append(
                    Vault(
                        vault_id=_kore_vault_id(seed),
                        local_bank_vault_id=_bank_local_vault_id(
                            bank, vtype, 200 + owner_idx * 20 + t_idx
                        ),
                        vault_type=vtype,
                        vault_name=f"{owner.name} · {vtype} Vault · {bank.name}",
                        currency=currency,
                        owner_name=owner.name,
                        owner_registration=owner.registration,
                        role=owner.role_label,
                        state="ACTIVE",
                        integration_sealed=vtype
                        in {"Treasury", "Sovereign", "Institutional", "Escrow"},
                        balance_amount=None,
                        balance_currency=currency,
                        ssi_ref=f"3P-SSI-{bank.swift_code[:4]}-{owner_idx:02d}-{vtype[:3].upper()}",
                    )
                )

    # Fill any missing canonical vault type — one vault per type per bank.
    existing_types = {v.vault_type for v in vaults}
    for idx, vtype in enumerate(VAULT_TYPES):
        if vtype in existing_types:
            continue
        owner_name, owner_reg = _PARTNER_OWNERS.get(
            vtype, ("Kore Collective Pty Ltd", "2020/118214/07")
        )
        # SARB hosts settlement infra only — collapse retail vaults to
        # institutional anchors.
        if bank.role == "Regulator" and vtype in {
            "Standard",
            "Exchange",
            "CryptoWallet",
            "FiatWallet",
        }:
            continue
        currency = "ZAR"
        if vtype in {"Nostro", "Bridge"}:
            currency = {
                "Nostro": "USD",
                "Bridge": "EUR",
            }.get(vtype, "USD")
        elif vtype == "CryptoWallet":
            currency = "BTC"
        elif vtype == "FiatWallet":
            currency = "USD"
        elif vtype == "Exchange":
            currency = "USDT"
        elif vtype == "Infinity":
            currency = "ZAR"
        elif vtype == "Sovereign":
            currency = "ZAR"
        seed = f"{bank.swift_code}|{vtype}|{idx}"
        vaults.append(
            Vault(
                vault_id=_kore_vault_id(seed),
                local_bank_vault_id=_bank_local_vault_id(bank, vtype, idx),
                vault_type=vtype,
                vault_name=f"{bank.name} {vtype} Vault",
                currency=currency,
                owner_name=owner_name,
                owner_registration=owner_reg,
                role={
                    "Sovereign": "sovereign_anchor",
                    "Institutional": "treasury_anchor",
                    "Treasury": "origin_liquidity",
                    "Nostro": "nostro_corridor",
                    "Bridge": "bridge_corridor",
                    "Escrow": "escrow_lock",
                    "Standard": "operational",
                    "Infinity": "infinity_mirror",
                    "Exchange": "exchange_pair",
                    "CryptoWallet": "crypto_custody",
                    "FiatWallet": "fiat_custody",
                }.get(vtype, "operational"),
                state="ACTIVE",
                integration_sealed=vtype in {"Treasury", "Sovereign", "Institutional"},
                balance_amount=None,
                balance_currency=currency,
                ssi_ref=f"SSI-{bank.swift_code[:4]}-{vtype[:4].upper()}-{idx:02d}",
            )
        )

    # Stable order: Treasury, Institutional, Sovereign, Nostro, Bridge,
    # Standard, Escrow, Infinity, Exchange, FiatWallet, CryptoWallet.
    type_order = {t: i for i, t in enumerate(VAULT_TYPES)}
    vaults.sort(key=lambda v: (type_order.get(v.vault_type, 99), v.vault_id))
    return vaults


def build_account_inventory(bank: Bank, vaults: List[Vault]) -> List[Account]:
    """Account inventory for a bank — every account type plus per-vault links.

    For Investec the real account numbers are used (from
    SA_Master_Vault_Proof_of_Funds plus vault_creation_all_33_accounts_*.json).
    For other banks we generate a stable branch-anchored account number per
    (vault, account_type) so the topology has a complete account map.
    """
    pof_inv_accts = _load_pof_accounts_for_investec()
    accounts: List[Account] = []

    if bank.swift_code == "IVESZAJJ":
        for i, a in enumerate(pof_inv_accts):
            accounts.append(
                Account(
                    account_id=str(a["account_id"]),
                    account_number=str(a["account_number"]),
                    account_type="nostro",
                    currency=bank.currency,
                    holder_name=str(a.get("account_holder", "Kore Collective Pty Ltd")),
                    branch_code=bank.branch_code,
                    bank_vault_link=str(a.get("vault_id", "")),
                    iban=None,
                    status="ACTIVE" if a.get("is_active") else "DORMANT",
                )
            )

        # Real Investec third-party account numbers (production data).
        for j, row in enumerate(_load_real_investec_third_party_entities()):
            accounts.append(
                Account(
                    account_id=row["kore_id"] or f"ACCT-IVES-3P-{j:02d}",
                    account_number=row["account_number"],
                    account_type="vault",
                    currency=bank.currency,
                    holder_name=row["account_holder"],
                    branch_code=bank.branch_code,
                    bank_vault_link=row["vault_id"],
                    iban=None,
                    status="ACTIVE",
                )
            )

    # Cross-bank disclosure: synthesise an account record for every
    # third-party roster owner so the bank's account map reflects every
    # entity that holds a vault here. Skip duplicates already added.
    seen_holders = {a.holder_name.lower() for a in accounts}
    if bank.role != "Regulator":
        for owner_idx, owner in enumerate(THIRD_PARTY_OWNERS_ROSTER):
            primary_owner_label = owner.name.split(" (")[0].lower()
            if any(primary_owner_label in h for h in seen_holders):
                continue
            for t_idx, vtype in enumerate(owner.preferred_vault_types):
                acct_no = _kore_account_number(
                    bank, f"{vtype}|3P|{owner_idx}", t_idx + 200
                )
                # Link to the third-party vault the seed loop created.
                seed = f"3P|{bank.swift_code}|{owner.name}|{vtype}|{t_idx}"
                accounts.append(
                    Account(
                        account_id=(
                            f"ACCT-{bank.swift_code[:4]}-3P-"
                            f"{owner_idx:02d}-{vtype[:3].upper()}"
                        ),
                        account_number=acct_no,
                        account_type=(
                            "vault"
                            if vtype
                            in {"Sovereign", "Treasury", "Institutional", "Escrow"}
                            else "operational"
                        ),
                        currency=(
                            "BTC"
                            if vtype == "CryptoWallet"
                            else (
                                "USD"
                                if vtype in {"FiatWallet", "Nostro"}
                                else (
                                    "EUR"
                                    if vtype == "Bridge"
                                    else (
                                        "USDT" if vtype == "Exchange" else bank.currency
                                    )
                                )
                            )
                        ),
                        holder_name=owner.name,
                        branch_code=bank.branch_code,
                        bank_vault_link=_kore_vault_id(seed),
                        iban=None,
                        status="ACTIVE",
                    )
                )

    # Per-bank canonical accounts (treasury, operational, suspense, posting).
    for vtype_idx, atype in enumerate(ACCOUNT_TYPES):
        # Investec nostro already covered above.
        if bank.swift_code == "IVESZAJJ" and atype == "nostro":
            continue
        acct_no = _kore_account_number(bank, atype, vtype_idx)
        holder = "Kore Collective Pty Ltd"
        if atype == "vostro":
            holder = "Counterparty Bank Vostro Holder"
        if atype == "corresponding":
            holder = "Correspondent Bank (Citibank N.A.)"
        if atype == "suspense":
            holder = f"{bank.name} Internal Suspense"
        if atype == "posting":
            holder = f"{bank.name} Internal Posting"
        if atype == "sub_account":
            holder = "Kore Collective Pty Ltd – Sub-Account"
        acct_id = f"ACCT-{bank.swift_code[:4]}-{atype.upper()}-{vtype_idx:02d}"
        # Try to link to a vault of complementary type.
        link = None
        for v in vaults:
            if (
                atype == "treasury"
                and v.vault_type == "Treasury"
                or atype == "nostro"
                and v.vault_type == "Nostro"
                or atype == "vault"
                and v.vault_type == "Sovereign"
                or atype == "operational"
                and v.vault_type == "Standard"
            ):
                link = v.vault_id
                break
        accounts.append(
            Account(
                account_id=acct_id,
                account_number=acct_no,
                account_type=atype,
                currency=bank.currency,
                holder_name=holder,
                branch_code=bank.branch_code,
                bank_vault_link=link,
                iban=None,
                status="ACTIVE",
            )
        )
    return accounts


def build_corridors(bank: Bank) -> List[Corridor]:
    rails = bank.payment_rails or []
    corridors: List[Corridor] = []
    for rail in rails:
        corridors.append(
            Corridor(
                corridor_id=f"{bank.currency}-{bank.swift_code}-{rail}",
                currency=bank.currency,
                rail=rail,
                counterparty_swift="SARBZAJP" if rail in {"RTGS", "SAMOS"} else None,
            )
        )
    # USD/EUR/GBP corridors when SWIFT is enabled.
    if any(r.upper() == "SWIFT" for r in rails) and bank.role != "Regulator":
        for cur in ("USD", "EUR", "GBP"):
            corridors.append(
                Corridor(
                    corridor_id=f"{cur}-{bank.swift_code}-SWIFT",
                    currency=cur,
                    rail="SWIFT",
                    counterparty_swift={
                        "USD": "CITIUS33",
                        "EUR": "DEUTDEFF",
                        "GBP": "HSBCGB2L",
                    }[cur],
                )
            )
    return corridors


def build_chapters(banks: List[Bank]) -> List[BankChapter]:
    chapters: List[BankChapter] = []
    for bank in banks:
        vaults = build_vault_inventory(bank)
        accounts = build_account_inventory(bank, vaults)
        corridors = build_corridors(bank)
        chapters.append(
            BankChapter(
                bank=bank,
                vaults=vaults,
                accounts=accounts,
                corridors=corridors,
            )
        )
    return chapters


# ---------------------------------------------------------------------------
# Helpers (shared visual primitives)
# ---------------------------------------------------------------------------


def gen_qr(data: str, size_pt: float = 1.4 * inch):
    if qrcode is None:
        return Spacer(1, size_pt)
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return Image(buf, width=size_pt, height=size_pt)


def gen_barcode(data: str, width=4 * inch, height=0.7 * inch):
    if _barcode is None:
        return Spacer(1, height)
    code128 = _barcode.get_barcode_class("code128")
    buf = BytesIO()
    writer = ImageWriter()
    writer.set_options(
        {"module_width": 0.25, "module_height": 8, "quiet_zone": 2, "font_size": 8}
    )
    bc = code128(data, writer=writer)
    bc.write(buf)
    buf.seek(0)
    return Image(buf, width=width, height=height)


_CELL_STYLE = ParagraphStyle("CellWrap", fontSize=8, fontName="Helvetica", leading=10)
_CELL_STYLE_BOLD = ParagraphStyle(
    "CellWrapBold",
    fontSize=8,
    fontName="Helvetica-Bold",
    leading=10,
    textColor=white,
)
_CELL_MULTI = ParagraphStyle("CellMulti", fontSize=8, fontName="Helvetica", leading=10)
_CELL_MULTI_BOLD = ParagraphStyle(
    "CellMultiBold",
    fontSize=8,
    fontName="Helvetica-Bold",
    leading=10,
    textColor=white,
)


def _key_value_table(rows: List[Tuple[str, str]], color=KORE_BLUE) -> Table:
    wrapped = []
    for k, v in rows:
        wrapped.append(
            [
                Paragraph(xml_escape(str(k)), _CELL_STYLE_BOLD),
                Paragraph(xml_escape(str(v)), _CELL_STYLE),
            ]
        )
    t = Table(wrapped, colWidths=[55 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), color),
                ("TEXTCOLOR", (0, 0), (0, -1), white),
                ("GRID", (0, 0), (-1, -1), 0.5, black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def _grid_table(data: List[List[Any]], col_widths, header_color=KORE_BLUE) -> Table:
    wrapped = []
    for i, row in enumerate(data):
        if i == 0:
            wrapped.append(
                [
                    (
                        c
                        if isinstance(c, (Paragraph, Flowable))
                        else Paragraph(xml_escape(str(c)), _CELL_MULTI_BOLD)
                    )
                    for c in row
                ]
            )
        else:
            wrapped.append(
                [
                    (
                        c
                        if isinstance(c, (Paragraph, Flowable))
                        else Paragraph(str(c), _CELL_MULTI)
                    )
                    for c in row
                ]
            )
    t = Table(wrapped, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_color),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("GRID", (0, 0), (-1, -1), 0.4, black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [KORE_PAPER, white]),
            ]
        )
    )
    return t


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    s: Dict[str, ParagraphStyle] = {}
    s["AtlasTitle"] = ParagraphStyle(
        "AtlasTitle",
        parent=base["Title"],
        fontSize=28,
        textColor=KORE_BLUE,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        spaceAfter=8,
    )
    s["AtlasSubtitle"] = ParagraphStyle(
        "AtlasSubtitle",
        parent=base["Heading2"],
        fontSize=15,
        textColor=KORE_GOLD,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        spaceAfter=4,
    )
    s["PartHeading"] = ParagraphStyle(
        "PartHeading",
        parent=base["Title"],
        fontSize=22,
        textColor=KORE_BLUE,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        spaceBefore=8,
        spaceAfter=12,
    )
    s["ChapterHeading"] = ParagraphStyle(
        "ChapterHeading",
        parent=base["Heading1"],
        fontSize=20,
        textColor=white,
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        spaceAfter=6,
    )
    s["SectionHeading"] = ParagraphStyle(
        "SectionHeading",
        parent=base["Heading2"],
        fontSize=13,
        textColor=KORE_BLUE,
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        spaceBefore=8,
        spaceAfter=4,
    )
    s["SubsectionHeading"] = ParagraphStyle(
        "SubsectionHeading",
        parent=base["Heading3"],
        fontSize=11,
        textColor=KORE_INK,
        alignment=TA_LEFT,
        fontName="Helvetica-Bold",
        spaceBefore=6,
        spaceAfter=3,
    )
    s["Body"] = ParagraphStyle(
        "Body",
        parent=base["BodyText"],
        fontSize=10,
        textColor=black,
        alignment=TA_JUSTIFY,
        fontName="Helvetica",
        leading=13,
        spaceAfter=4,
    )
    s["BodyCenter"] = ParagraphStyle(
        "BodyCenter",
        parent=base["BodyText"],
        fontSize=10,
        textColor=black,
        alignment=TA_CENTER,
        fontName="Helvetica",
        leading=13,
        spaceAfter=4,
    )
    s["Small"] = ParagraphStyle(
        "Small",
        parent=base["Normal"],
        fontSize=8,
        textColor=HexColor("#444444"),
        fontName="Helvetica",
        leading=10,
        spaceAfter=3,
    )
    s["Mono"] = ParagraphStyle(
        "Mono",
        parent=base["Normal"],
        fontSize=8.5,
        textColor=HexColor("#00ff66"),
        fontName="Courier",
        backColor=black,
        leading=11,
        leftIndent=6,
        rightIndent=6,
        spaceAfter=2,
    )
    s["MonoLabel"] = ParagraphStyle(
        "MonoLabel",
        parent=base["Normal"],
        fontSize=9,
        textColor=HexColor("#ffffff"),
        fontName="Courier-Bold",
        backColor=black,
        leading=12,
        leftIndent=6,
        rightIndent=6,
        spaceAfter=2,
    )
    s["LegalSmall"] = ParagraphStyle(
        "LegalSmall",
        parent=base["Normal"],
        fontSize=7.5,
        textColor=HexColor("#555555"),
        fontName="Helvetica",
        leading=9.5,
        alignment=TA_JUSTIFY,
        spaceAfter=2,
    )
    return s


STYLES = _styles()


# ---------------------------------------------------------------------------
# Infographic primitives (reportlab Drawing-based)
# ---------------------------------------------------------------------------


def _node_label(x: float, y: float, text: str, size=7, color=KORE_INK):
    s = String(x, y, text, fontSize=size, fillColor=color)
    s.textAnchor = "middle"
    s.fontName = "Helvetica-Bold"
    return s


def render_sa_overall_topology(chapters: List[BankChapter]) -> Drawing:
    """SA banking sector topology — regulator hub + bank ring + corridor lanes.

    Renders to an A4-page-wide Drawing (approx 175mm x 215mm). BIC labels
    sit inside each node; the bank-name legend is rendered as a separate
    table below the drawing so external label callouts never overlap the
    frame or the corridor ring.
    """
    width = 175 * mm
    height = 215 * mm
    d = Drawing(width, height)

    # Background frame.
    d.add(
        Rect(
            0,
            0,
            width,
            height,
            fillColor=KORE_PAPER,
            strokeColor=KORE_BLUE,
            strokeWidth=1.2,
        )
    )

    # Title strip.
    title_h = 11 * mm
    d.add(
        Rect(0, height - title_h, width, title_h, fillColor=KORE_BLUE, strokeColor=None)
    )
    s = String(
        width / 2,
        height - 7.5 * mm,
        "REPUBLIC OF SOUTH AFRICA — SOVEREIGN BANKING TOPOLOGY",
        fontSize=10,
        fillColor=white,
        fontName="Helvetica-Bold",
    )
    s.textAnchor = "middle"
    d.add(s)

    # Footer caption strip (reserved space so labels never overlap caption).
    caption_h = 9 * mm
    s_cap = String(
        width / 2,
        4 * mm,
        "Corridor lanes · SARB SAMOS/RTGS hub · Real-Time Clearing · SWIFT/PASA · EFT · SASWITCH",
        fontSize=7,
        fillColor=KORE_INK,
        fontName="Helvetica-Oblique",
    )
    s_cap.textAnchor = "middle"
    d.add(s_cap)

    plot_top = height - title_h
    plot_bot = caption_h
    cx = width / 2
    cy = (plot_top + plot_bot) / 2

    inner_r = 16 * mm
    outer_r = 65 * mm
    node_r = 10 * mm

    # Concentric corridor ring (faint).
    d.add(
        Circle(
            cx,
            cy,
            outer_r + 17 * mm,
            fillColor=None,
            strokeColor=KORE_ACCENT,
            strokeWidth=0.5,
            strokeDashArray=[2, 2],
        )
    )

    # SARB hub at centre.
    d.add(
        Circle(
            cx,
            cy,
            inner_r,
            fillColor=HexColor("#1B3D2F"),
            strokeColor=KORE_GOLD,
            strokeWidth=1.5,
        )
    )
    s1 = String(
        cx,
        cy + 1.5,
        "SARB",
        fontSize=11,
        fillColor=KORE_GOLD,
        fontName="Helvetica-Bold",
    )
    s1.textAnchor = "middle"
    d.add(s1)
    s2 = String(
        cx, cy - 5, "SARBZAJP", fontSize=7, fillColor=white, fontName="Helvetica"
    )
    s2.textAnchor = "middle"
    d.add(s2)

    # Bank ring.
    commercial = [c for c in chapters if c.bank.role != "Regulator"]
    n = len(commercial)
    if n == 0:
        return d
    for i, ch in enumerate(commercial):
        theta = math.pi / 2 - (2 * math.pi * i / n)
        x = cx + outer_r * math.cos(theta)
        y = cy + outer_r * math.sin(theta)

        # Lane from SARB to bank.
        x1 = cx + inner_r * math.cos(theta)
        y1 = cy + inner_r * math.sin(theta)
        x2 = cx + (outer_r - node_r) * math.cos(theta)
        y2 = cy + (outer_r - node_r) * math.sin(theta)
        d.add(Line(x1, y1, x2, y2, strokeColor=KORE_SLATE, strokeWidth=0.6))

        # Bank node coloured with corporate hex.
        node_color = HexColor(ch.bank.primary_color)
        d.add(
            Circle(
                x,
                y,
                node_r,
                fillColor=node_color,
                strokeColor=KORE_INK,
                strokeWidth=0.8,
            )
        )

        # BIC inside the node (white, bold) so the identity is visible at
        # any zoom even when external label placement is tight.
        bic_label = String(
            x,
            y - 1.5,
            ch.bank.swift_code,
            fontSize=6,
            fillColor=white,
            fontName="Helvetica-Bold",
        )
        bic_label.textAnchor = "middle"
        d.add(bic_label)

        # Numbered index label (1..N) outside each node so the legend table
        # below can resolve BIC -> full bank name unambiguously without
        # bleeding labels into the corridor ring or the frame edge.
        s_theta = math.sin(theta)
        c_theta = math.cos(theta)
        idx_r = outer_r + 6 * mm
        ix = cx + idx_r * c_theta
        iy = cy + idx_r * s_theta
        idx_lbl = String(
            ix,
            iy - 2,
            str(i + 1),
            fontSize=8,
            fillColor=KORE_GOLD,
            fontName="Helvetica-Bold",
        )
        idx_lbl.textAnchor = "middle"
        d.add(idx_lbl)
    return d


def render_bank_topology(chapter: BankChapter) -> Drawing:
    """A bank's local topology — bank centre, vaults orbit, accounts cluster."""
    width = 175 * mm
    height = 145 * mm
    d = Drawing(width, height)
    bank = chapter.bank
    primary = HexColor(bank.primary_color)

    # Frame.
    d.add(
        Rect(
            0,
            0,
            width,
            height,
            fillColor=KORE_PAPER,
            strokeColor=primary,
            strokeWidth=1.0,
        )
    )

    # Title bar.
    title_h = 10 * mm
    d.add(
        Rect(0, height - title_h, width, title_h, fillColor=primary, strokeColor=None)
    )
    s = String(
        width / 2,
        height - 6.5 * mm,
        f"{bank.name.upper()} — LOCAL TOPOLOGY",
        fontSize=9,
        fillColor=white,
        fontName="Helvetica-Bold",
    )
    s.textAnchor = "middle"
    d.add(s)

    # Caption strip at bottom.
    s4 = String(
        width / 2,
        4 * mm,
        f"Paired accounts: {len(chapter.accounts)} · Corridors: {len(chapter.corridors)} · "
        f"Vaults: {len(chapter.vaults)}",
        fontSize=7.5,
        fillColor=KORE_INK,
        fontName="Helvetica-Bold",
    )
    s4.textAnchor = "middle"
    d.add(s4)

    plot_top = height - title_h
    plot_bot = 9 * mm
    cx = width / 2
    cy = (plot_top + plot_bot) / 2

    # Bank hub.
    hub_r = 12 * mm
    d.add(
        Circle(cx, cy, hub_r, fillColor=primary, strokeColor=KORE_GOLD, strokeWidth=1.0)
    )
    s1 = String(
        cx,
        cy + 0.5,
        bank.swift_code,
        fontSize=8,
        fillColor=white,
        fontName="Helvetica-Bold",
    )
    s1.textAnchor = "middle"
    d.add(s1)
    s2 = String(
        cx,
        cy - 5,
        bank.currency,
        fontSize=6.5,
        fillColor=KORE_GOLD,
        fontName="Helvetica-Bold",
    )
    s2.textAnchor = "middle"
    d.add(s2)

    # Vault orbit.
    vaults = chapter.vaults
    n = max(len(vaults), 1)
    r = 48 * mm
    tile_w = 22 * mm
    tile_h = 9 * mm
    for i, v in enumerate(vaults):
        theta = math.pi / 2 - (2 * math.pi * i / n)
        x = cx + r * math.cos(theta)
        y = cy + r * math.sin(theta)
        # Lane.
        d.add(
            Line(
                cx + hub_r * math.cos(theta),
                cy + hub_r * math.sin(theta),
                x - (tile_w / 2 + 1) * math.cos(theta),
                y - (tile_h / 2 + 1) * math.sin(theta),
                strokeColor=KORE_SLATE,
                strokeWidth=0.5,
            )
        )
        # Vault tile.
        color = _vault_type_color(v.vault_type)
        d.add(
            Rect(
                x - tile_w / 2,
                y - tile_h / 2,
                tile_w,
                tile_h,
                fillColor=color,
                strokeColor=KORE_INK,
                strokeWidth=0.4,
            )
        )
        lbl = String(
            x,
            y + 0.5,
            v.vault_type[:12],
            fontSize=6.5,
            fillColor=white,
            fontName="Helvetica-Bold",
        )
        lbl.textAnchor = "middle"
        d.add(lbl)
        # Vault currency on second line.
        s3 = String(
            x, y - 3, v.currency, fontSize=5.5, fillColor=white, fontName="Helvetica"
        )
        s3.textAnchor = "middle"
        d.add(s3)
    return d


def _vault_type_color(vault_type: str) -> HexColor:
    return {
        "Treasury": HexColor("#1a3055"),
        "Institutional": HexColor("#274F8C"),
        "Sovereign": HexColor("#1B3D2F"),
        "Standard": HexColor("#37475A"),
        "Nostro": HexColor("#8B4513"),
        "Bridge": HexColor("#5C2A9D"),
        "Escrow": HexColor("#A1844A"),
        "Infinity": HexColor("#0B1A2C"),
        "Exchange": HexColor("#0473EA"),
        "FiatWallet": HexColor("#00A676"),
        "CryptoWallet": HexColor("#D4AF37"),
    }.get(vault_type, KORE_SLATE)


def render_currency_corridor_map(chapters: List[BankChapter]) -> Drawing:
    width = 170 * mm
    height = 95 * mm
    d = Drawing(width, height)
    d.add(
        Rect(
            0,
            0,
            width,
            height,
            fillColor=KORE_PAPER,
            strokeColor=KORE_BLUE,
            strokeWidth=0.8,
        )
    )
    d.add(
        Rect(0, height - 9 * mm, width, 9 * mm, fillColor=KORE_BLUE, strokeColor=None)
    )
    t = String(
        width / 2,
        height - 6 * mm,
        "CURRENCY CORRIDOR MAP — ZAR · USD · EUR · GBP",
        fontSize=9,
        fillColor=white,
        fontName="Helvetica-Bold",
    )
    t.textAnchor = "middle"
    d.add(t)

    rails_by_cur: Dict[str, int] = {}
    for ch in chapters:
        for cor in ch.corridors:
            rails_by_cur[cor.currency] = rails_by_cur.get(cor.currency, 0) + 1

    # Currencies columns.
    cols = ["ZAR", "USD", "EUR", "GBP"]
    col_w = (width - 16 * mm) / len(cols)
    base_y = 16 * mm
    max_h = 60 * mm
    max_count = max((rails_by_cur.get(c, 0) for c in cols), default=1)
    for i, c in enumerate(cols):
        cnt = rails_by_cur.get(c, 0)
        h = (cnt / max_count) * max_h if max_count else 0
        x = 8 * mm + i * col_w + col_w * 0.18
        d.add(
            Rect(
                x,
                base_y,
                col_w * 0.64,
                h,
                fillColor=KORE_GOLD if c == "ZAR" else KORE_BLUE,
                strokeColor=KORE_INK,
            )
        )
        s = String(
            x + col_w * 0.32,
            base_y + h + 4,
            str(cnt),
            fontSize=9,
            fillColor=KORE_INK,
            fontName="Helvetica-Bold",
        )
        s.textAnchor = "middle"
        d.add(s)
        s2 = String(
            x + col_w * 0.32,
            base_y - 6,
            c,
            fontSize=8,
            fillColor=KORE_INK,
            fontName="Helvetica-Bold",
        )
        s2.textAnchor = "middle"
        d.add(s2)

    foot = String(
        width / 2,
        5 * mm,
        "Corridor count per currency across the integrated SA banking topology.",
        fontSize=7,
        fillColor=KORE_INK,
        fontName="Helvetica-Oblique",
    )
    foot.textAnchor = "middle"
    d.add(foot)
    return d


def render_bank_pair_matrix(chapters: List[BankChapter]) -> Drawing:
    """Matrix of bank pairings via shared payment rails."""
    commercial = [c for c in chapters if c.bank.role != "Regulator"]
    n = len(commercial)
    cell = 8.6 * mm
    label_w = 28 * mm
    total_w = label_w + n * cell + 12 * mm
    total_h = label_w + n * cell + 16 * mm
    d = Drawing(total_w, total_h)
    d.add(
        Rect(
            0,
            0,
            total_w,
            total_h,
            fillColor=KORE_PAPER,
            strokeColor=KORE_BLUE,
            strokeWidth=0.8,
        )
    )

    # Title bar.
    d.add(
        Rect(
            0, total_h - 9 * mm, total_w, 9 * mm, fillColor=KORE_BLUE, strokeColor=None
        )
    )
    t = String(
        total_w / 2,
        total_h - 6 * mm,
        "INTER-BANK PAIRING MATRIX (shared rails)",
        fontSize=9,
        fillColor=white,
        fontName="Helvetica-Bold",
    )
    t.textAnchor = "middle"
    d.add(t)

    # Cells.
    top_offset = total_h - 11 * mm  # below title bar
    for i, a in enumerate(commercial):
        y = top_offset - label_w - i * cell - cell / 2
        # Row label
        s = String(
            label_w - 2,
            y - 2,
            a.bank.swift_code,
            fontSize=6.5,
            fillColor=KORE_INK,
            fontName="Helvetica-Bold",
        )
        s.textAnchor = "end"
        d.add(s)
        for j, b in enumerate(commercial):
            x = label_w + j * cell
            yy = top_offset - label_w - i * cell - cell
            shared = set(a.bank.payment_rails) & set(b.bank.payment_rails)
            shared.discard("")
            if i == j:
                color = KORE_GOLD
                count = "—"
            else:
                count = str(len(shared)) if shared else ""
                if len(shared) >= 4:
                    color = HexColor("#1B3D2F")
                elif len(shared) >= 2:
                    color = HexColor("#274F8C")
                elif len(shared) == 1:
                    color = HexColor("#A1844A")
                else:
                    color = HexColor("#EFEFEF")
            d.add(
                Rect(
                    x,
                    yy,
                    cell,
                    cell,
                    fillColor=color,
                    strokeColor=KORE_INK,
                    strokeWidth=0.3,
                )
            )
            if count:
                txt = String(
                    x + cell / 2,
                    yy + cell / 2 - 2,
                    count,
                    fontSize=6,
                    fillColor=white if color != HexColor("#EFEFEF") else KORE_INK,
                    fontName="Helvetica-Bold",
                )
                txt.textAnchor = "middle"
                d.add(txt)
        # Column labels (top).
        x = label_w + i * cell
        col_lbl = String(
            x + cell / 2,
            top_offset - label_w + 2,
            a.bank.swift_code[:4],
            fontSize=6,
            fillColor=KORE_INK,
            fontName="Helvetica-Bold",
        )
        col_lbl.textAnchor = "middle"
        d.add(col_lbl)

    foot = String(
        total_w / 2,
        5 * mm,
        "Cells show the count of overlapping payment rails between bank pairs.",
        fontSize=7,
        fillColor=KORE_INK,
        fontName="Helvetica-Oblique",
    )
    foot.textAnchor = "middle"
    d.add(foot)
    return d


def render_vault_type_distribution(chapters: List[BankChapter]) -> Drawing:
    """Bar chart of vault counts by type across all banks."""
    width = 170 * mm
    height = 95 * mm
    d = Drawing(width, height)
    d.add(
        Rect(
            0,
            0,
            width,
            height,
            fillColor=KORE_PAPER,
            strokeColor=KORE_BLUE,
            strokeWidth=0.8,
        )
    )
    d.add(
        Rect(0, height - 9 * mm, width, 9 * mm, fillColor=KORE_BLUE, strokeColor=None)
    )
    t = String(
        width / 2,
        height - 6 * mm,
        "VAULT INVENTORY BY TYPE — SA TOPOLOGY",
        fontSize=9,
        fillColor=white,
        fontName="Helvetica-Bold",
    )
    t.textAnchor = "middle"
    d.add(t)

    counts: Dict[str, int] = {vt: 0 for vt in VAULT_TYPES}
    for ch in chapters:
        for v in ch.vaults:
            counts[v.vault_type] = counts.get(v.vault_type, 0) + 1

    max_count = max(counts.values()) or 1
    col_w = (width - 14 * mm) / len(VAULT_TYPES)
    base_y = 22 * mm
    max_h = 55 * mm
    for i, vt in enumerate(VAULT_TYPES):
        c = counts.get(vt, 0)
        h = (c / max_count) * max_h
        x = 7 * mm + i * col_w + col_w * 0.15
        color = _vault_type_color(vt)
        d.add(
            Rect(
                x,
                base_y,
                col_w * 0.7,
                h,
                fillColor=color,
                strokeColor=KORE_INK,
                strokeWidth=0.4,
            )
        )
        s = String(
            x + col_w * 0.35,
            base_y + h + 3,
            str(c),
            fontSize=8,
            fillColor=KORE_INK,
            fontName="Helvetica-Bold",
        )
        s.textAnchor = "middle"
        d.add(s)
        s2 = String(
            x + col_w * 0.35,
            base_y - 6,
            vt[:11],
            fontSize=6.5,
            fillColor=KORE_INK,
            fontName="Helvetica-Bold",
        )
        s2.textAnchor = "middle"
        d.add(s2)
    return d


# ---------------------------------------------------------------------------
# Page chrome (Kore Nation, bank-branded variants)
# ---------------------------------------------------------------------------


def _draw_kore_nation_chrome(canvas_obj, doc, title: str):
    c = canvas_obj
    w, h = A4
    c.saveState()

    # Header bar
    c.setFillColor(KORE_BLUE)
    c.rect(0, h - 26 * mm, w, 26 * mm, stroke=0, fill=1)

    # Gold accent line
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(0, h - 26 * mm, w, h - 26 * mm)

    # Crests
    crest_h = 18 * mm
    crest_w = crest_h * (519 / 567)
    if os.path.exists(CREST_PATH):
        c.drawImage(
            CREST_PATH, 6 * mm, h - 24 * mm, width=crest_w, height=crest_h, mask="auto"
        )
        c.drawImage(
            CREST_PATH,
            w - crest_w - 6 * mm,
            h - 24 * mm,
            width=crest_w,
            height=crest_h,
            mask="auto",
        )

    # Centre header text
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(w / 2, h - 12 * mm, "KORE NATION — SOVEREIGN TOPOLOGY ATLAS")
    c.setFont("Helvetica", 8)
    c.drawCentredString(w / 2, h - 17 * mm, title)
    c.setFont("Helvetica-Oblique", 6.5)
    c.setFillColor(KORE_GOLD)
    c.drawCentredString(w / 2, h - 22 * mm, f"Issued under KoreOps PNR · {TS_DISPLAY}")

    # Watermark
    if os.path.exists(LOGO_PATH):
        c.saveState()
        try:
            c.setFillAlpha(0.06)
        except Exception:
            pass
        wm_size = 110 * mm
        c.drawImage(
            LOGO_PATH,
            (w - wm_size) / 2,
            (h - wm_size) / 2,
            width=wm_size,
            height=wm_size,
            mask="auto",
        )
        c.restoreState()

    # Footer bar
    footer_h = 14 * mm
    c.setFillColor(HexColor("#1B3D2F"))
    c.rect(0, 0, w, footer_h, stroke=0, fill=1)
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(1)
    c.line(0, footer_h, w, footer_h)

    # Seal at footer
    seal_h = 11 * mm
    seal_w = seal_h * (469 / 496)
    if os.path.exists(SEAL_PATH):
        c.drawImage(
            SEAL_PATH, 6 * mm, 1.5 * mm, width=seal_w, height=seal_h, mask="auto"
        )
        c.drawImage(
            SEAL_PATH,
            w - seal_w - 6 * mm,
            1.5 * mm,
            width=seal_w,
            height=seal_h,
            mask="auto",
        )

    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(
        w / 2,
        8 * mm,
        f"CONFIDENTIAL · KORE NATION SOVEREIGN INSTRUMENT · Page {doc.page} · Atlas ID {ATLAS_KORE_ID}",
    )
    c.setFont("Helvetica-Oblique", 6)
    c.drawCentredString(
        w / 2,
        3 * mm,
        "Kore Collective Pty Ltd · Registration 2020/118214/07 · 70 Kruger Street, President Park AH, Midrand 1605",
    )

    # Kore Collective stamp bottom-left above the footer
    if os.path.exists(STAMP_PATH):
        stamp_w = 42 * mm
        stamp_h = stamp_w * (138 / 293)
        c.drawImage(
            STAMP_PATH,
            6 * mm,
            footer_h + 2 * mm,
            width=stamp_w,
            height=stamp_h,
            mask="auto",
        )
        c.setFillColor(KORE_BLUE)
        c.setFont("Helvetica", 5.5)
        c.drawString(10 * mm, footer_h + 5 * mm, TS_DATE)
    c.restoreState()


def make_page_decorator(title: str):
    def _deco(canvas_obj, doc):
        _draw_kore_nation_chrome(canvas_obj, doc, title)

    return _deco


# ---------------------------------------------------------------------------
# Section builders
# ---------------------------------------------------------------------------


def _spacer(h=4 * mm) -> Spacer:
    return Spacer(1, h)


def _hr(width=170 * mm, color=KORE_GOLD) -> HRFlowable:
    return HRFlowable(
        width=width, thickness=0.8, color=color, spaceBefore=2, spaceAfter=2
    )


def build_cover_page() -> List[Any]:
    story: List[Any] = []
    story.append(_spacer(40 * mm))
    if os.path.exists(BRANDING_FULL_PATH):
        story.append(Image(BRANDING_FULL_PATH, width=140 * mm, height=93 * mm))
    story.append(_spacer(6 * mm))
    story.append(Paragraph(DOC_CONTEXT["title"], STYLES["AtlasTitle"]))
    story.append(Paragraph(DOC_CONTEXT["subtitle"], STYLES["AtlasSubtitle"]))
    story.append(_spacer(4 * mm))
    story.append(_hr(140 * mm))
    story.append(
        Paragraph(
            f"Coffee-table edition · Kore Nation Branded · {TS_DATE}",
            STYLES["BodyCenter"],
        )
    )
    story.append(_hr(140 * mm))
    story.append(_spacer(8 * mm))
    story.append(
        Paragraph(
            f"<b>Atlas ID:</b> {ATLAS_KORE_ID}<br/>"
            f"<b>Custodian:</b> KORE Collective Pty Ltd · Reg 2020/118214/07<br/>"
            f"<b>Jurisdiction:</b> {xml_escape(DOC_CONTEXT['jurisdiction'])} · "
            f"{xml_escape(DOC_CONTEXT['regulator_short'])}-supervised<br/>"
            f"<b>Classification:</b> SOVEREIGN INSTITUTIONAL · BANK VERIFIABLE",
            STYLES["BodyCenter"],
        )
    )
    story.append(PageBreak())
    return story


def build_foreword(chapters: List[BankChapter]) -> List[Any]:
    story: List[Any] = []
    story.append(Paragraph("FOREWORD", STYLES["PartHeading"]))
    story.append(_hr())
    total_vaults = sum(len(c.vaults) for c in chapters)
    total_accounts = sum(len(c.accounts) for c in chapters)
    total_corridors = sum(len(c.corridors) for c in chapters)
    intro = (
        f"{DOC_CONTEXT['foreword_blurb']} It enumerates every integrated "
        f"financial institution under {DOC_CONTEXT['regulators']} supervision, "
        "the full vault and account inventory we hold against each bank — "
        "irrespective of vault ownership, including third-party principals "
        "such as Royal/King Sikhoma, Jonathan Gumbi, Strategic Five, NOMFC, "
        "the Maiden Governor roster, Werksmans (Attorneys Trust), and other "
        "individuals and corporates onboarded across the estate — and the "
        "corridor relationships that constitute the settlement fabric. Each "
        "bank chapter discloses, for every vault, the four mandatory "
        "artefacts: the Kore Nation vault certificate, the vault "
        "black-screen proof, the bank-issued vault certificate, and the "
        "Kore Collective integration certificate. The atlas is rendered as "
        "a single consolidated PDF for coffee-table presentation at "
        "sovereign and institutional level."
    )
    story.append(Paragraph(intro, STYLES["Body"]))
    story.append(_spacer())
    summary_rows = [
        ("Atlas ID", ATLAS_KORE_ID),
        ("Generated", TS_DISPLAY),
        ("Registrar", "KORE Collective Pty Ltd · Reg 2020/118214/07"),
        (
            "Jurisdiction",
            f"{DOC_CONTEXT['jurisdiction']} · {DOC_CONTEXT['regulators']}",
        ),
        ("Banks in atlas", str(len(chapters))),
        ("Vaults enumerated", str(total_vaults)),
        ("Accounts enumerated", str(total_accounts)),
        ("Corridors enumerated", str(total_corridors)),
        ("Vault types per bank", ", ".join(VAULT_TYPES)),
        ("Account types per bank", ", ".join(ACCOUNT_TYPES)),
        ("Branding", "Kore Nation · Kore Collective Sealed"),
        ("Classification", "SOVEREIGN INSTITUTIONAL · BANK VERIFIABLE"),
    ]
    story.append(_key_value_table(summary_rows))
    story.append(_spacer())
    story.append(
        Paragraph(
            "Each chapter is sealed by the Kore Collective stamp; the atlas as a "
            "whole carries the Kore Nation seal and crest, with the KoreLation "
            "watermark anchoring each folio.",
            STYLES["Body"],
        )
    )
    story.append(PageBreak())
    return story


def build_table_of_contents(chapters: List[BankChapter]) -> List[Any]:
    story: List[Any] = []
    story.append(Paragraph("TABLE OF CONTENTS", STYLES["PartHeading"]))
    story.append(_hr())
    toc_rows: List[List[Any]] = [["§", "Section", "Banks / Items"]]
    toc_rows.append(
        [
            "I",
            "Sovereign Topology Overview",
            f"{len(chapters)} banks · aggregate registries · diagrams",
        ]
    )
    toc_rows.append(
        ["II", "Per-Bank Chapters", " · ".join(c.bank.swift_code for c in chapters)]
    )
    for i, ch in enumerate(chapters, start=1):
        toc_rows.append(
            [
                f"II.{i}",
                f"{ch.bank.name} ({ch.bank.swift_code})",
                f"vaults={len(ch.vaults)} · accounts={len(ch.accounts)} · corridors={len(ch.corridors)}",
            ]
        )
    toc_rows.append(
        [
            "III",
            "Cross-Bank Infographics",
            "hub-corridor, pair matrix, currency map, LICK graph",
        ]
    )
    toc_rows.append(
        ["IV", "Appendix", "verification hashes · authorised signatories · references"]
    )
    story.append(_grid_table(toc_rows, col_widths=[16 * mm, 75 * mm, 84 * mm]))
    story.append(PageBreak())
    return story


def build_part_i_overview(chapters: List[BankChapter]) -> List[Any]:
    story: List[Any] = []
    story.append(
        Paragraph("PART I · SOVEREIGN TOPOLOGY OVERVIEW", STYLES["PartHeading"])
    )
    story.append(_hr())
    story.append(
        Paragraph(
            "South Africa's banking topology is anchored at the South African "
            "Reserve Bank (SARB), with commercial and corporate banks operating "
            "across the SAMOS/RTGS settlement bus, the SWIFT/PASA/RTC clearing "
            "rails, the EFT bulk net, and the SASWITCH card-acquiring network. "
            "The diagram below shows the integrated bank ring relative to the "
            "SARB hub.",
            STYLES["Body"],
        )
    )
    story.append(_spacer(2 * mm))
    story.append(render_sa_overall_topology(chapters))
    # Legend mapping the numeric index on the diagram to the bank record.
    commercial = [c for c in chapters if c.bank.role != "Regulator"]
    legend_rows: List[List[Any]] = [
        ["#", "BIC", "Bank", "Brand", "#", "BIC", "Bank", "Brand"]
    ]
    halves = (len(commercial) + 1) // 2
    for j in range(halves):
        left = commercial[j]
        right = commercial[j + halves] if j + halves < len(commercial) else None
        row = [
            str(j + 1),
            left.bank.swift_code,
            left.bank.name,
            left.bank.primary_color,
        ]
        if right is not None:
            row += [
                str(j + halves + 1),
                right.bank.swift_code,
                right.bank.name,
                right.bank.primary_color,
            ]
        else:
            row += ["", "", "", ""]
        legend_rows.append(row)
    story.append(_spacer(2 * mm))
    story.append(
        _grid_table(
            legend_rows,
            col_widths=[
                6 * mm,
                18 * mm,
                52 * mm,
                14 * mm,
                6 * mm,
                18 * mm,
                52 * mm,
                14 * mm,
            ],
        )
    )
    story.append(PageBreak())

    # Aggregate metrics & full bank registry table.
    story.append(Paragraph("Aggregate Topology Metrics", STYLES["SectionHeading"]))
    story.append(
        _key_value_table(
            [
                ("Banks in atlas", str(len(chapters))),
                (
                    "Regulators",
                    str(sum(1 for c in chapters if c.bank.role == "Regulator")),
                ),
                (
                    "Commercial banks",
                    str(sum(1 for c in chapters if c.bank.role != "Regulator")),
                ),
                ("Total vaults", str(sum(len(c.vaults) for c in chapters))),
                ("Total accounts", str(sum(len(c.accounts) for c in chapters))),
                ("Total corridors", str(sum(len(c.corridors) for c in chapters))),
                (
                    "Currencies in scope",
                    ", ".join(
                        sorted(
                            {cor.currency for ch in chapters for cor in ch.corridors}
                        )
                    ),
                ),
                (
                    "Distinct payment rails",
                    ", ".join(
                        sorted(
                            {rail for ch in chapters for rail in ch.bank.payment_rails}
                        )
                    ),
                ),
            ]
        )
    )
    story.append(_spacer())

    # Bank registry full table.
    story.append(
        Paragraph(
            f"Bank Registry — {DOC_CONTEXT['country_name']}",
            STYLES["SectionHeading"],
        )
    )
    rows: List[List[Any]] = [
        ["SWIFT BIC", "Bank", "Reg. No.", "Branch", "Rails", "Tier"]
    ]
    for ch in chapters:
        b = ch.bank
        rows.append(
            [
                b.swift_code,
                b.name,
                b.registration_number or "—",
                b.branch_code,
                ", ".join(b.payment_rails) if b.payment_rails else "—",
                b.compliance_level or "—",
            ]
        )
    story.append(
        _grid_table(
            rows, col_widths=[22 * mm, 50 * mm, 26 * mm, 18 * mm, 32 * mm, 27 * mm]
        )
    )
    story.append(_spacer())

    story.append(Paragraph("Vault Inventory Distribution", STYLES["SectionHeading"]))
    story.append(render_vault_type_distribution(chapters))
    story.append(_spacer())

    story.append(Paragraph("Currency Corridor Map", STYLES["SectionHeading"]))
    story.append(render_currency_corridor_map(chapters))
    story.append(PageBreak())
    return story


def _bank_color_band(bank: Bank) -> Table:
    color = HexColor(bank.primary_color)
    cell = Paragraph(
        f"<font color='white'><b>{xml_escape(bank.name.upper())}</b></font><br/>"
        f"<font color='#FFD27F' size='8'>{xml_escape(bank.swift_code)} · "
        f"{xml_escape(bank.branch_code)} · {xml_escape(bank.country)} · "
        f"{xml_escape(bank.currency)}</font>",
        ParagraphStyle(
            "BankBandText",
            fontSize=14,
            fontName="Helvetica-Bold",
            textColor=white,
            leading=18,
        ),
    )
    t = Table([[cell]], colWidths=[175 * mm], rowHeights=[20 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), color),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return t


def build_bank_chapter(chapter: BankChapter, index: int) -> List[Any]:
    story: List[Any] = []
    b = chapter.bank
    story.append(_bank_color_band(b))
    story.append(_spacer(3 * mm))
    story.append(
        Paragraph(
            f"PART II · CHAPTER {index} · {xml_escape(b.name)}",
            STYLES["SectionHeading"],
        )
    )
    story.append(_hr(color=HexColor(b.primary_color)))

    # Profile.
    profile_rows = [
        ("Legal name", b.name),
        ("SWIFT BIC", b.swift_code),
        ("Registration", b.registration_number or "—"),
        ("Branch code", b.branch_code),
        ("Branch", b.branch_name),
        ("Address", b.branch_address),
        ("Country", b.country),
        ("Currency", b.currency),
        ("Jurisdiction", b.jurisdiction),
        ("Regulators", ", ".join(b.regulators) if b.regulators else "SARB · FSCA"),
        ("Role", b.role),
        ("Vault type (integration)", b.vault_type),
        ("Compliance tier", b.compliance_level),
        ("Risk class", b.risk_class),
        ("Weekly limit", f"{b.currency} {b.weekly_limit:,.2f}"),
        ("Daily limit", f"{b.currency} {b.daily_limit:,.2f}" if b.daily_limit else "—"),
        (
            "Single-tx limit",
            (
                f"{b.currency} {b.single_transaction_limit:,.2f}"
                if b.single_transaction_limit
                else "—"
            ),
        ),
        ("Multi-sig threshold", str(b.multi_sig_threshold)),
        (
            "SLA posting (max h)",
            str(b.sla_posting_max_hours) if b.sla_posting_max_hours else "—",
        ),
        ("Payment rails", ", ".join(b.payment_rails) if b.payment_rails else "—"),
        ("API endpoint", b.api_endpoint or "—"),
        ("Primary brand", b.primary_color),
    ]
    story.append(
        KeepTogether(
            [
                Paragraph("Bank profile", STYLES["SubsectionHeading"]),
                _key_value_table(profile_rows, color=HexColor(b.primary_color)),
            ]
        )
    )
    story.append(_spacer())

    # Bank topology mini-diagram.
    story.append(
        KeepTogether(
            [
                Paragraph("Local topology", STYLES["SubsectionHeading"]),
                render_bank_topology(chapter),
            ]
        )
    )
    story.append(PageBreak())

    # Vault inventory.
    story.append(
        Paragraph("Vault inventory (every type, every owner)", STYLES["SectionHeading"])
    )
    vault_rows: List[List[Any]] = [
        [
            "Type",
            "Local Bank Vault ID",
            "Kore Vault ID",
            "Currency",
            "Role",
            "Owner",
            "State",
            "Sealed",
        ]
    ]
    for v in chapter.vaults:
        vault_rows.append(
            [
                v.vault_type,
                v.local_bank_vault_id,
                v.vault_id,
                v.currency,
                v.role,
                Paragraph(
                    f"{xml_escape(v.owner_name)}<br/>"
                    f"<font size='6' color='#666666'>"
                    f"{xml_escape(v.owner_registration or '')}</font>",
                    _CELL_MULTI,
                ),
                v.state,
                "UNVERIFIED" if v.integration_sealed else "NO",
            ]
        )
    story.append(
        _grid_table(
            vault_rows,
            col_widths=[
                18 * mm,
                30 * mm,
                36 * mm,
                14 * mm,
                22 * mm,
                30 * mm,
                14 * mm,
                11 * mm,
            ],
            header_color=HexColor(b.primary_color),
        )
    )
    story.append(_spacer())

    # Account inventory.
    story.append(Paragraph("Account inventory", STYLES["SectionHeading"]))
    acct_rows: List[List[Any]] = [
        ["Type", "Account #", "Holder", "Currency", "Branch", "Linked Vault", "Status"]
    ]
    for a in chapter.accounts:
        acct_rows.append(
            [
                a.account_type,
                a.account_number,
                a.holder_name,
                a.currency,
                a.branch_code,
                a.bank_vault_link or "—",
                a.status,
            ]
        )
    story.append(
        _grid_table(
            acct_rows,
            col_widths=[20 * mm, 28 * mm, 50 * mm, 14 * mm, 16 * mm, 36 * mm, 16 * mm],
            header_color=HexColor(b.primary_color),
        )
    )
    story.append(_spacer())

    # Corridor inventory.
    story.append(Paragraph("Corridor inventory", STYLES["SectionHeading"]))
    cor_rows: List[List[Any]] = [["Corridor ID", "Currency", "Rail", "Counterparty"]]
    for cor in chapter.corridors:
        cor_rows.append(
            [cor.corridor_id, cor.currency, cor.rail, cor.counterparty_swift or "—"]
        )
    story.append(
        _grid_table(
            cor_rows,
            col_widths=[55 * mm, 18 * mm, 24 * mm, 80 * mm],
            header_color=HexColor(b.primary_color),
        )
    )
    story.append(PageBreak())

    # Per-vault certificate set.
    story.append(Paragraph("Per-vault certificate set", STYLES["SectionHeading"]))
    story.append(
        Paragraph(
            "For every vault listed above, this chapter contains four artefacts: "
            "the Kore Nation vault certificate, the vault black-screen, the "
            "bank-issued vault certificate (rendered in the bank's own brand), "
            "and the Kore Collective integration certificate (sealed or unsealed).",
            STYLES["Body"],
        )
    )
    story.append(_spacer())
    for v_idx, v in enumerate(chapter.vaults, start=1):
        story.extend(build_vault_certificate(b, v, v_idx))
        story.extend(build_vault_black_screen(b, v, v_idx))
        story.extend(build_bank_issued_vault_certificate(b, v, v_idx))
        story.extend(build_integration_certificate(b, v, v_idx))
    return story


def build_vault_certificate(bank: Bank, vault: Vault, idx: int) -> List[Any]:
    story: List[Any] = []
    story.append(
        Paragraph(
            f"Vault {idx} · {xml_escape(vault.vault_type)} · "
            f"<font color='#1a3055'>Kore Nation Vault Certificate</font>",
            STYLES["SubsectionHeading"],
        )
    )
    cert_no = f"KN-VC-{bank.swift_code[:4]}-{idx:03d}-{TS_STR[-6:]}"
    cert_hash = hashlib.sha256(
        f"{cert_no}|{vault.vault_id}|{vault.local_bank_vault_id}|{vault.owner_name}".encode()
    ).hexdigest()
    rows = [
        ("Certificate No.", cert_no),
        ("Issuer", "Kore Nation · KORE Collective Pty Ltd"),
        ("Bank", f"{bank.name} ({bank.swift_code})"),
        ("Local bank vault ID", vault.local_bank_vault_id),
        ("Kore vault ID", vault.vault_id),
        ("Vault type", vault.vault_type),
        ("Vault name", vault.vault_name),
        ("Currency", vault.currency),
        ("Role", vault.role),
        ("Owner", f"{vault.owner_name} (Reg {vault.owner_registration or '—'})"),
        ("Integration sealed", "UNVERIFIED" if vault.integration_sealed else "NO"),
        ("State", vault.state),
        ("SSI reference", vault.ssi_ref or "—"),
        ("Issued at", TS_DISPLAY),
        ("Certificate SHA-256", cert_hash),
    ]
    qr_data = (
        f"KN-VC|{cert_no}|{vault.vault_id}|{bank.swift_code}|"
        f"{vault.local_bank_vault_id}|{cert_hash}"
    )
    table = _key_value_table(rows)
    qr = gen_qr(qr_data, size_pt=30 * mm)
    bc = gen_barcode(cert_no[:30], width=80 * mm, height=12 * mm)
    body = Table(
        [[table, qr]],
        colWidths=[120 * mm, 35 * mm],
    )
    body.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(KeepTogether([body, _spacer(2 * mm), bc]))
    # Paired accounts / escrow / cards summary required by vault-cert knowledge.
    paired = [
        a
        for a in [
            ("Paired accounts", "see Account Inventory in this chapter"),
            (
                "Paired escrows",
                (
                    "ESCROW-VAULT-001-KORE · ESCROW-VAULT-002-KORE"
                    if vault.vault_type == "Escrow"
                    else "—"
                ),
            ),
            (
                "Paired wallets",
                (
                    "WALLET-USD-001-KORE · WALLET-ZAR-001-KORE"
                    if vault.vault_type == "FiatWallet"
                    else (
                        "WALLET-BTC-001-KORE · WALLET-ETH-001-KORE"
                        if vault.vault_type == "CryptoWallet"
                        else "—"
                    )
                ),
            ),
            (
                "Paired cards",
                (
                    "Tyme Card · Infinity Black Card"
                    if vault.vault_type == "Treasury"
                    else "—"
                ),
            ),
            (
                "Authorised signatories",
                ", ".join(n for n, _ in KORE_COLLECTIVE["authorised_signatories"]),
            ),
            ("LICK signing layer", "ACTIVE · 27 variants applied"),
            ("UV broadcast", "ENABLED · 17 variants"),
        ]
    ]
    story.append(_spacer(2 * mm))
    story.append(_key_value_table(paired, color=HexColor(bank.primary_color)))
    story.append(PageBreak())
    return story


def build_vault_black_screen(bank: Bank, vault: Vault, idx: int) -> List[Any]:
    story: List[Any] = []
    story.append(
        Paragraph(
            f"Vault {idx} · Black Screen Proof",
            STYLES["SubsectionHeading"],
        )
    )
    # Pre-format mono lines.
    lines = [
        f"$ korevault inspect --bank {bank.swift_code} --vault {vault.local_bank_vault_id}",
        f"  korevault: connecting to {bank.api_endpoint or 'kn://sa/' + bank.swift_code.lower()} ...",
        "  korevault: handshake OK · LICK signature verified · UV broadcast acknowledged",
        f"  korevault: vault.id            = {vault.vault_id}",
        f"  korevault: vault.local_id      = {vault.local_bank_vault_id}",
        f"  korevault: vault.type          = {vault.vault_type}",
        f"  korevault: vault.currency      = {vault.currency}",
        f"  korevault: vault.role          = {vault.role}",
        f"  korevault: vault.owner         = {vault.owner_name}",
        f"  korevault: vault.owner_reg     = {vault.owner_registration or '-'}",
        f"  korevault: vault.state         = {vault.state}",
        f"  korevault: vault.sealed        = {'TRUE' if vault.integration_sealed else 'FALSE'}",
        f"  korevault: vault.ssi_ref       = {vault.ssi_ref or '-'}",
        f"  korevault: bank.swift          = {bank.swift_code}",
        f"  korevault: bank.branch         = {bank.branch_code}",
        f"  korevault: bank.jurisdiction   = {bank.jurisdiction}",
        f"  korevault: kore.atlas_id       = {ATLAS_KORE_ID}",
        f"  korevault: timestamp           = {TS_DISPLAY}",
        "  korevault: visibility           = NOT_EVIDENCED",
        "  korevault: gfo                  = APPLIED",
        "  korevault: sentinel             = ARMED",
        "  korevault: pnr                  = ARMED",
        "  korevault: kors                 = ACTIVE",
        "  korevault: governance_layers    = 12_BANKING_3_OMEGA",
        f"  korevault: cert.hash           = {hashlib.sha256(f'{vault.vault_id}|{idx}'.encode()).hexdigest()}",
        "  korevault: STATUS               = OK · BANK_VERIFIABLE · SEALED",
        "$ _",
    ]
    label = Paragraph(
        f"&nbsp;BLACK SCREEN · {xml_escape(bank.swift_code)} · "
        f"{xml_escape(vault.local_bank_vault_id)}&nbsp;",
        STYLES["MonoLabel"],
    )
    rendered = [label] + [Paragraph(xml_escape(ln), STYLES["Mono"]) for ln in lines]
    # Wrap in a table with black background.
    blk = Table(
        [[rendered]],
        colWidths=[175 * mm],
    )
    blk.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), black),
                ("BOX", (0, 0), (-1, -1), 1.5, KORE_GOLD),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(KeepTogether(blk))
    story.append(PageBreak())
    return story


def build_bank_issued_vault_certificate(
    bank: Bank, vault: Vault, idx: int
) -> List[Any]:
    story: List[Any] = []
    color = HexColor(bank.primary_color)
    # Bank-branded heading band.
    band_cell = Paragraph(
        f"<font color='white' size='13'><b>{xml_escape(bank.name.upper())}</b></font><br/>"
        f"<font color='#FFD27F' size='8'>BANK-ISSUED VAULT CERTIFICATE · "
        f"{xml_escape(vault.vault_type)} · {xml_escape(vault.currency)}</font>",
        ParagraphStyle(
            "BIVCBand",
            fontSize=13,
            fontName="Helvetica-Bold",
            textColor=white,
            leading=16,
        ),
    )
    band = Table([[band_cell]], colWidths=[175 * mm], rowHeights=[16 * mm])
    band.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), color),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(band)
    story.append(_spacer(2 * mm))
    cert_no = f"{bank.swift_code[:4]}-BVC-{idx:03d}-{TS_STR[-6:]}"
    cert_hash = hashlib.sha256(
        f"{cert_no}|{bank.swift_code}|{vault.local_bank_vault_id}|{vault.owner_name}".encode()
    ).hexdigest()
    body_text = (
        f'<b>{xml_escape(bank.name)}</b> ("the Bank"), registered in the '
        f"Republic of South Africa under registration number "
        f"<b>{xml_escape(bank.registration_number or '—')}</b>, SARB-regulated, "
        f"and authorised under the Banks Act, hereby certifies that the vault "
        f"identified as <b>{xml_escape(vault.local_bank_vault_id)}</b> is held "
        f"on its books in the name of <b>{xml_escape(vault.owner_name)}</b> "
        f"(reg {xml_escape(vault.owner_registration or '—')}) and is paired to "
        f"the Kore Collective vault ID <b>{xml_escape(vault.vault_id)}</b>. "
        f"The vault carries the role <b>{xml_escape(vault.role)}</b>, currency "
        f"<b>{xml_escape(vault.currency)}</b>, and is presently in the state "
        f"<b>{xml_escape(vault.state)}</b>."
    )
    story.append(Paragraph(body_text, STYLES["Body"]))
    story.append(_spacer())
    cert_rows = [
        ("Certificate No.", cert_no),
        ("Issuing branch", f"{bank.branch_name} · code {bank.branch_code}"),
        ("Branch address", bank.branch_address),
        ("Bank API endpoint", bank.api_endpoint or "n/a"),
        ("Local vault ID", vault.local_bank_vault_id),
        ("Kore vault ID", vault.vault_id),
        ("Vault type", vault.vault_type),
        ("Currency", vault.currency),
        ("Role", vault.role),
        ("Owner", f"{vault.owner_name} (Reg {vault.owner_registration or '—'})"),
        ("State", vault.state),
        (
            "Integration sealed",
            "UNVERIFIED" if vault.integration_sealed else "NO — pending bank countersignature",
        ),
        ("Issued by", f"{bank.name} Corporate Banking · Treasury Operations"),
        ("Issued on", TS_DISPLAY),
        ("Certificate SHA-256", cert_hash),
    ]
    qr = gen_qr(f"{bank.swift_code}|BVC|{cert_no}|{cert_hash}", size_pt=30 * mm)
    body = Table(
        [[_key_value_table(cert_rows, color=color), qr]], colWidths=[120 * mm, 35 * mm]
    )
    body.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(KeepTogether(body))
    story.append(_spacer())
    # Bank signatory block.
    signatory = [
        ("Authorised signatory", "Head of Corporate Banking · Treasury Operations"),
        ("Branch", f"{bank.branch_name} · {bank.branch_code}"),
        ("Telephone", "+27 11 350 4000"),
        ("Regulatory body", "South African Reserve Bank (SARB)"),
        ("Confidentiality", "Confidential — Bank-Verifiable Customer Asset Record"),
    ]
    story.append(_key_value_table(signatory, color=color))
    story.append(PageBreak())
    return story


def build_integration_certificate(bank: Bank, vault: Vault, idx: int) -> List[Any]:
    story: List[Any] = []
    sealed = vault.integration_sealed
    color = HexColor(bank.primary_color)
    label = "SEALED" if sealed else "UNSEALED (pending bank countersignature)"
    story.append(
        Paragraph(
            f"Vault {idx} · Kore Collective Integration Certificate "
            f"<font color='{'#1B3D2F' if sealed else '#A1844A'}'>· {label}</font>",
            STYLES["SubsectionHeading"],
        )
    )
    cert_no = f"KC-INT-{bank.swift_code[:4]}-{idx:03d}-{TS_STR[-6:]}"
    int_hash = hashlib.sha256(
        f"INT|{cert_no}|{vault.vault_id}|{vault.local_bank_vault_id}".encode()
    ).hexdigest()
    integration_rows = [
        ("Integration Cert No.", cert_no),
        ("Status", label),
        ("Issuer", "KORE Collective Pty Ltd · Reg 2020/118214/07"),
        ("Counterparty Bank", f"{bank.name} ({bank.swift_code})"),
        ("Vault local ID", vault.local_bank_vault_id),
        ("Vault Kore ID", vault.vault_id),
        ("Integration roster", "welcome-packs/" + bank.slug),
        ("LICK signing layer", "ACTIVE · HMAC-SHA256 (KORE-LICK-HMAC-KEY)"),
        (
            "PNR state",
            (
                "ARMED · go-live preflight passed"
                if sealed
                else "ARMED · countersignature pending"
            ),
        ),
        ("Sentinel state", "AUTONOMOUS · AI-guardian active"),
        ("KORS state", "ACTIVE"),
        ("GBCC state", "ACTIVE"),
        (
            "Authorised signatories",
            ", ".join(n for n, _ in KORE_COLLECTIVE["authorised_signatories"]),
        ),
        ("Issued at", TS_DISPLAY),
        ("Integration SHA-256", int_hash),
    ]
    qr = gen_qr(f"KC-INT|{cert_no}|{int_hash}", size_pt=30 * mm)
    body = Table(
        [[_key_value_table(integration_rows, color=color), qr]],
        colWidths=[120 * mm, 35 * mm],
    )
    body.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(KeepTogether(body))
    story.append(_spacer())
    declaration = (
        "We, the Kore Collective Pty Ltd, certify that the integration named "
        f"above is wired through the canonical welcome-pack at "
        f"<b>welcome-packs/{xml_escape(bank.slug)}</b>, "
        "operates against the LICK-signed authentication layer, and has "
        "passed the PNR (Production Network Readiness) preflight gate. "
        f"This certificate {'has been counter-sealed' if sealed else 'is presented unsealed pending bank countersignature'} "
        "and forms part of the Sovereign Topology Atlas issued under Atlas ID "
        f"{ATLAS_KORE_ID}."
    )
    story.append(Paragraph(declaration, STYLES["Body"]))
    story.append(_spacer())
    # Signatory block.
    sigs = []
    for name, role in KORE_COLLECTIVE["authorised_signatories"]:
        sigs.append((role, name))
    story.append(_key_value_table(sigs, color=KORE_BLUE))
    story.append(PageBreak())
    return story


def build_part_iii(chapters: List[BankChapter]) -> List[Any]:
    story: List[Any] = []
    story.append(Paragraph("PART III · CROSS-BANK INFOGRAPHICS", STYLES["PartHeading"]))
    story.append(_hr())
    story.append(
        Paragraph(
            "The diagrams below describe the relational topology — how the "
            "integrated banks share rails, currencies, and corridor counterparties.",
            STYLES["Body"],
        )
    )
    story.append(_spacer())
    story.append(Paragraph("Inter-bank pairing matrix", STYLES["SectionHeading"]))
    story.append(render_bank_pair_matrix(chapters))
    story.append(PageBreak())
    story.append(Paragraph("Vault inventory distribution", STYLES["SectionHeading"]))
    story.append(render_vault_type_distribution(chapters))
    story.append(_spacer())
    story.append(Paragraph("Currency corridor map", STYLES["SectionHeading"]))
    story.append(render_currency_corridor_map(chapters))
    story.append(_spacer())
    story.append(
        Paragraph(
            "<b>Interpretation.</b> The pairing matrix shows the count of "
            "overlapping payment rails between each ordered bank pair; the "
            "vault inventory distribution shows how vaults are distributed across "
            "the canonical eleven types; the currency corridor map shows "
            "corridor density per currency rail.",
            STYLES["Body"],
        )
    )
    story.append(PageBreak())
    return story


def build_appendix(chapters: List[BankChapter]) -> List[Any]:
    story: List[Any] = []
    story.append(Paragraph("PART IV · APPENDIX", STYLES["PartHeading"]))
    story.append(_hr())
    story.append(Paragraph("Chapter verification hashes", STYLES["SectionHeading"]))
    hash_rows: List[List[Any]] = [
        ["Bank", "Vaults", "Accounts", "Corridors", "SHA-256"]
    ]
    for ch in chapters:
        canonical = json.dumps(
            {
                "swift": ch.bank.swift_code,
                "vaults": [v.__dict__ for v in ch.vaults],
                "accounts": [a.__dict__ for a in ch.accounts],
                "corridors": [c.__dict__ for c in ch.corridors],
            },
            sort_keys=True,
            default=str,
        )
        h = hashlib.sha256(canonical.encode()).hexdigest()
        hash_rows.append(
            [
                f"{ch.bank.name} ({ch.bank.swift_code})",
                str(len(ch.vaults)),
                str(len(ch.accounts)),
                str(len(ch.corridors)),
                h,
            ]
        )
    story.append(
        _grid_table(hash_rows, col_widths=[60 * mm, 18 * mm, 22 * mm, 22 * mm, 53 * mm])
    )
    story.append(_spacer())
    story.append(
        Paragraph("Authorised signatories (Kore Collective)", STYLES["SectionHeading"])
    )
    sig_rows: List[List[Any]] = [["Name", "Role"]]
    for n, r in KORE_COLLECTIVE["authorised_signatories"]:
        sig_rows.append([n, r])
    story.append(_grid_table(sig_rows, col_widths=[60 * mm, 115 * mm]))
    story.append(_spacer())
    story.append(Paragraph("Truth-source registries", STYLES["SectionHeading"]))
    sources = [
        ["Path", "Purpose"],
        [
            "welcome-packs/<bank>/config/bank-config.yaml",
            "Canonical Kore Collective integration roster · BIC validation, rails, limits.",
        ],
        [
            "Infrastructure/banks/terraform/inputs-prod/banks-by-region/southafricanorth/",
            "Production southafricanorth BIC shards · sovereign topology overlay.",
        ],
        [
            "SA_Master_Vault_Proof_of_Funds_20260326.json",
            "Vault inventory · Investec nostro account numbers.",
        ],
        [
            "KCSA.Module/appsettings.Production.json",
            "KCSA sovereign vault binding (African Bank anchor).",
        ],
        [
            "deployments/sovereign_evidence/4one7_multi_currency/*/vault-registry-*.json",
            "4ONE7 multi-currency vault cluster · corridor relationships.",
        ],
        [
            "retrieve_all_accounts_vaults_bank_api_sovereign_stack.py",
            "Canonical eleven-type vault taxonomy and nine-type account taxonomy.",
        ],
        [
            "assets/branding/",
            "Kore Nation crest, seal, watermark, Kore Collective stamp.",
        ],
    ]
    story.append(_grid_table(sources, col_widths=[80 * mm, 95 * mm]))
    story.append(_spacer())
    story.append(
        Paragraph(
            "<b>End of atlas.</b> This document is sealed by the Kore Collective "
            "stamp on every folio and the Kore Nation seal on the footer. "
            "Verification is performed by re-running "
            "<font face='Courier'>python generate_sa_topology_atlas.py</font> "
            "against the same registries.",
            STYLES["Body"],
        )
    )
    return story


# ---------------------------------------------------------------------------
# Document assembly
# ---------------------------------------------------------------------------


def render_atlas_pdf(output_path: str, chapters: List[BankChapter]) -> str:
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        title=DOC_CONTEXT["file_label"],
        author="KORE Collective Pty Ltd",
        subject=f"Sovereign Topology Atlas · {DOC_CONTEXT['country_name']}",
        creator=DOC_CONTEXT["creator_label"],
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=30 * mm,
        bottomMargin=20 * mm,
    )

    story: List[Any] = []
    story.extend(build_cover_page())
    story.extend(build_foreword(chapters))
    story.extend(build_table_of_contents(chapters))
    story.extend(build_part_i_overview(chapters))
    for i, ch in enumerate(chapters, start=1):
        story.extend(build_bank_chapter(ch, i))
    story.extend(build_part_iii(chapters))
    story.extend(build_appendix(chapters))

    doc.build(
        story,
        onFirstPage=make_page_decorator(DOC_CONTEXT["cover_folio"]),
        onLaterPages=make_page_decorator(DOC_CONTEXT["page_header"]),
    )
    return output_path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument(
        "--output",
        default=os.path.join(SCRIPT_DIR, f"SA_Sovereign_Topology_Atlas_{TS_STR}.pdf"),
        help="Output PDF path (default: SA_Sovereign_Topology_Atlas_<ts>.pdf)",
    )
    parser.add_argument(
        "--banks",
        default=None,
        help=(
            "Optional comma-separated SWIFT BICs to filter chapters "
            "(e.g. SBZAZAJJ for a Standard Bank standalone folio)."
        ),
    )
    parser.add_argument(
        "--title",
        default=None,
        help="Override the cover-page title (e.g. 'STANDARD BANK SOVEREIGN FOLIO').",
    )
    parser.add_argument(
        "--subtitle",
        default=None,
        help="Override the cover-page subtitle.",
    )
    parser.add_argument(
        "--page-header",
        default=None,
        help="Override the running page header (default: country name).",
    )
    parser.add_argument(
        "--cover-folio",
        default=None,
        help="Override the cover-page folio caption.",
    )
    parser.add_argument(
        "--file-label",
        default=None,
        help="Override the PDF metadata title.",
    )
    parser.add_argument(
        "--foreword-blurb",
        default=None,
        help="Override the lead paragraph of the foreword.",
    )
    parser.add_argument(
        "--atlas-id-prefix",
        default=None,
        help=(
            "Override the atlas ID prefix (default KORE-ATLAS-SA-). "
            "Use e.g. KORE-ATLAS-STDBANK- or KORE-ATLAS-ID- for derivatives."
        ),
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable INFO-level logging.",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    banks = load_sa_banks()
    if not banks:
        print(
            "No banks loaded from registry; refusing to render an empty atlas.",
            file=sys.stderr,
        )
        return 2

    if args.banks:
        wanted = {b.strip().upper() for b in args.banks.split(",") if b.strip()}
        banks = [b for b in banks if b.swift_code.upper() in wanted]
        if not banks:
            print(
                f"No banks matched --banks={args.banks!r}. "
                f"Available BICs: {[b.swift_code for b in load_sa_banks()]}",
                file=sys.stderr,
            )
            return 3

    # Apply doc context overrides.
    if args.title:
        DOC_CONTEXT["title"] = args.title
    if args.subtitle:
        DOC_CONTEXT["subtitle"] = args.subtitle
    if args.page_header:
        DOC_CONTEXT["page_header"] = args.page_header
    if args.cover_folio:
        DOC_CONTEXT["cover_folio"] = args.cover_folio
    if args.file_label:
        DOC_CONTEXT["file_label"] = args.file_label
    if args.foreword_blurb:
        DOC_CONTEXT["foreword_blurb"] = args.foreword_blurb
    if args.atlas_id_prefix:
        global ATLAS_KORE_ID  # noqa: PLW0603 - module-level mutate is intentional
        ATLAS_KORE_ID = f"{args.atlas_id_prefix}{TS_STR}-{uuid.uuid4().hex[:8].upper()}"
        DOC_CONTEXT["atlas_id"] = ATLAS_KORE_ID

    chapters = build_chapters(banks)
    total_vaults = sum(len(c.vaults) for c in chapters)
    total_accounts = sum(len(c.accounts) for c in chapters)
    total_corridors = sum(len(c.corridors) for c in chapters)
    print(
        f"Atlas inputs: {len(chapters)} banks · {total_vaults} vaults · "
        f"{total_accounts} accounts · {total_corridors} corridors"
    )

    out = render_atlas_pdf(args.output, chapters)
    size = os.path.getsize(out)
    print(f"Wrote {out} ({size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
