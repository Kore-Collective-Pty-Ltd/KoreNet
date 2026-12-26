#!/usr/bin/env python3
"""
Seed All KoreNet Vaults into Azure SQL (MSSQL)
==============================================
Inserts all known vault definitions into the fabric.Vaults (EF Core/.NET),
korenet.vaults (Python/FastAPI) and fabric.VaultBalances tables in the
KoreNetProd database on korenet-sql-san-prod.

Uses UPDATE-then-INSERT upserts — safe to re-run.

Persistence is MSSQL-only: korenet_mssql resolves
KORENET_SQL_CONNECTION_STRING (or an Azure-SQL KORENET_VAULT_DB_DSN) with
AAD token auth. PostgreSQL DSNs are not honoured.

Kore Collective (Pty) Ltd · 2020/118214/07
"""

import glob
import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import korenet_mssql  # noqa: E402

from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

try:
    import yaml
except ImportError:  # pragma: no cover — pairing-spec ingestion degraded
    yaml = None

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s"
)
logger = logging.getLogger(__name__)

REGISTRATIONS_DIR = os.getenv(
    "VAULT_SEED_REGISTRATIONS_DIR", "/app/global_vault_registrations"
)
PAIRING_SPECS_DIR = os.getenv("VAULT_SEED_PAIRING_SPECS_DIR", "/app/config/vaults")
REGIONAL_EDGE_ROUTES = os.getenv(
    "REGIONAL_EDGE_ROUTES_PATH",
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "config",
        "edge-routing",
        "regional-edge-routes.json",
    ),
)


def _load_rtn_corridor_vault_defs(seen_ids):
    """Seed each RTN (regional transit/edge node) corridor vault declared in
    the regional-edge-routes mesh — {bic}_*_CORRIDOR vaultIds. Fail-closed on
    an unreadable routes file; per-node vaultIds are optional."""
    extra = []
    if not os.path.isfile(REGIONAL_EDGE_ROUTES):
        logger.warning(
            "Regional edge routes file missing — RTN corridor vaults skipped: %s",
            REGIONAL_EDGE_ROUTES,
        )
        return extra
    try:
        with open(REGIONAL_EDGE_ROUTES, encoding="utf-8") as fh:
            doc = json.load(fh)
    except Exception as e:
        logger.warning("Regional edge routes unreadable: %s", e)
        return extra
    for node in doc.get("nodes", []):
        bank = node.get("corridorBank") or node.get("edgeId", "rtn")
        owner = node.get("koreNetBankSlug") or "korenet-rtn"
        for vid in node.get("vaultIds") or []:
            if not vid or vid in seen_ids:
                continue
            seen_ids.add(vid)
            ccy_match = re.search(r"_([A-Za-z]{3})_CORRIDOR$", vid)
            extra.append(
                {
                    "id": vid,
                    "name": f"{vid} — {bank} RTN corridor ({node['edgeId']})",
                    "currency": (
                        ccy_match.group(1).upper()
                        if ccy_match
                        else node.get("currency", "USD")
                    ),
                    "balance": 0,
                    "type": 1,
                    "owner": owner,
                }
            )
    return extra


def _num(value):
    """Parse a numeric balance field exactly; returns 0 for non-numeric strings."""
    if value is None:
        return Decimal("0")
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def _limit(value, ratio: str):
    """Calculate positive vault limits without binary-float cent drift."""
    return Decimal(str(value)) * Decimal(ratio)


VAULT_TYPE_VALUES = {
    "standard": 0,
    "paylockx": 1,
    "institutional": 2,
    "sovereign": 3,
    "reserve": 4,
    "perpetual": 5,
    "callable": 6,
    "operational": 7,
}


def _vault_type_value(value, *, default=1):
    """Resolve a declaration vault type to the canonical Fabric enum value."""
    if value is None:
        return default
    if isinstance(value, int) and 0 <= value <= 7:
        return value
    if isinstance(value, str):
        key = value.strip().lower()
        if key in VAULT_TYPE_VALUES:
            return VAULT_TYPE_VALUES[key]
    raise ValueError(f"unsupported vault type: {value!r}")


def _load_external_vault_defs(seen_ids):
    """Ingest vault definitions from global_vault_registrations (JSON) and
    config/vaults pairing specs (YAML). Fail-closed per file — a bad file
    logs a warning and is skipped, never aborts the seed."""
    extra = []

    # ── Registration JSONs ──────────────────────────────────────────────
    for path in sorted(
        glob.glob(
            os.path.join(REGISTRATIONS_DIR, "**", "*_registration.json"), recursive=True
        )
    ):
        try:
            with open(path) as fh:
                reg = json.load(fh)
            vid = reg.get("vaultId")
            if not vid or vid in seen_ids:
                continue
            seen_ids.add(vid)
            balance = 0
            for key, value in reg.items():
                if (
                    key.startswith(("declaredBalance", "initialBalance"))
                    and value is not None
                ):
                    balance = _num(value)
                    break
            nostro_ref = reg.get("nostroRef") or ""
            nostro_parts = nostro_ref.split("-")
            # currency is the trailing ISO code: "NOSTRO-EIB-USD-001" -> USD,
            # "NOSTRO-OMEGA777-CITI-AT-INV-ZAR" -> ZAR (not the bank code INV)
            nostro_ccy = next(
                (p for p in reversed(nostro_parts) if re.fullmatch(r"[A-Za-z]{3}", p)),
                None,
            )
            currency = reg.get("currency") or nostro_ccy or vid.rsplit("-", 1)[-1]
            extra.append(
                {
                    "id": vid,
                    "name": reg.get("vaultName") or f"{vid} — {reg.get('bank', '')}",
                    "currency": currency,
                    "balance": balance,
                    "type": _vault_type_value(
                        reg.get("vaultType") or reg.get("vault_type")
                    ),
                    "owner": (reg.get("bank") or "korenet-registered")
                    .lower()
                    .replace(" ", "-"),
                    "seed_balance_row": reg.get("seedVaultBalanceRow") is True,
                }
            )
        except Exception as e:
            logger.warning("Registration file skipped %s: %s", path, e)

    # ── Pairing spec YAMLs ───────────────────────────────────────────────
    if yaml is None:
        logger.warning("PyYAML unavailable — pairing-spec ingestion skipped")
    else:
        for path in sorted(glob.glob(os.path.join(PAIRING_SPECS_DIR, "*.yaml"))):
            try:
                with open(path, encoding="utf-8") as fh:
                    doc = yaml.safe_load(fh)
                if not isinstance(doc, dict):
                    continue
                # Shape A: vaults: [{vault_id, vault_name, currency, ...}]
                for entry in doc.get("vaults") or []:
                    vid = entry.get("vault_id") or entry.get("vaultId")
                    if not vid or vid in seen_ids:
                        continue
                    seen_ids.add(vid)
                    balance = _num(
                        entry.get("declared_balance_usd")
                        or entry.get("hydrated_balance_usd")
                        or entry.get("hydrated_balance_zar")
                        or entry.get("balance")
                    )
                    extra.append(
                        {
                            "id": vid,
                            "name": entry.get("vault_name") or vid,
                            "currency": entry.get("currency", "USD"),
                            "balance": balance,
                            "type": _vault_type_value(
                                entry.get("vault_type")
                                or entry.get("vaultType")
                                or doc.get("canonicalVaultType")
                            ),
                            "owner": (entry.get("bank_name") or "korenet-paired")
                            .lower()
                            .replace(" ", "-"),
                            "seed_balance_row": entry.get("seedVaultBalanceRow") is True
                            or entry.get("seed_balance_row") is True,
                            # Optional declared topology state — when absent the
                            # UPDATE must leave IsLocked / compliance level as-is.
                            "is_locked": (
                                entry.get("is_locked")
                                if "is_locked" in entry
                                else entry.get("locked")
                            ),
                            "compliance_level": entry.get("compliance_level")
                            or entry.get("regulatory_compliance_level"),
                        }
                    )
                # Shape B: pairings:/allocations: [{vaultId, currency, amount, bank}]
                for entry in (doc.get("pairings") or []) + (
                    doc.get("allocations") or []
                ):
                    if not isinstance(entry, dict):
                        continue
                    vid = entry.get("vaultId")
                    if not vid or vid in seen_ids:
                        continue
                    seen_ids.add(vid)
                    raw_ccy = str(entry.get("currency", "USD"))
                    ccy_match = re.match(r"([A-Za-z]{3})\b", raw_ccy)
                    extra.append(
                        {
                            "id": vid,
                            "name": f"{vid} — {entry.get('beneficiary', 'paired')}",
                            "currency": (
                                ccy_match.group(1).upper() if ccy_match else "USD"
                            ),
                            "balance": _num(entry.get("amount")),
                            "type": 1,
                            "owner": (entry.get("bank") or "korenet-paired")
                            .lower()
                            .replace(" ", "-"),
                        }
                    )
            except Exception as e:
                logger.warning("Pairing spec skipped %s: %s", path, e)

    return extra


DB_VAULTS_TABLE = "fabric.Vaults"
DB_PY_VAULTS_TABLE = "korenet.vaults"
DB_BALANCES_TABLE = "fabric.VaultBalances"

# ──────────────────────────────────────────────────────────────────────────────
# Master / Core Vaults
# ──────────────────────────────────────────────────────────────────────────────
VAULTS = [
    # ── Master Vaults ─────────────────────────────────────────────────────────
    {
        "id": "KV-MASTER-EUR-500B",
        "name": "KoreVault Master",
        "currency": "EUR",
        "balance": 500_000_000_000,
        "type": 1,
        "owner": "korenet-master",
    },
    {
        "id": "KV-MASTER-USD-500B",
        "name": "KoreVault Master USD",
        "currency": "USD",
        "balance": 500_000_000_000,
        "type": 1,
        "owner": "korenet-master",
    },
    {
        "id": "KV-MASTER-USD-75B",
        "name": "KoreVault Master USD 75B",
        "currency": "USD",
        "balance": 75_000_000_000,
        "type": 1,
        "owner": "korenet-master",
    },
    {
        "id": "KV-MASTER-USD-50M",
        "name": "KoreVault Master USD 50M",
        "currency": "USD",
        "balance": 50_000_000,
        "type": 1,
        "owner": "korenet-master",
    },
    {
        "id": "KV-MASTER-USD-TREASURY",
        "name": "KoreVault Master USD Treasury",
        "currency": "USD",
        "balance": 100_000_000_000,
        "type": 1,
        "owner": "korenet-treasury",
    },
    {
        "id": "KV-MASTER-ZAR-500B",
        "name": "KoreVault Master ZAR 500B",
        "currency": "ZAR",
        "balance": 500_000_000_000,
        "type": 1,
        "owner": "korenet-master",
    },
    {
        "id": "KV-MASTER-ZAR-150B",
        "name": "KoreVault Master ZAR 150B",
        "currency": "ZAR",
        "balance": 150_000_000_000,
        "type": 1,
        "owner": "korenet-master",
    },
    {
        "id": "KV-MASTER-ZAR-TREASURY",
        "name": "KoreVault Master ZAR Treasury",
        "currency": "ZAR",
        "balance": 100_000_000_000,
        "type": 1,
        "owner": "korenet-treasury",
    },
    {
        "id": "KV-MASTER-GBP-BARCLAYS-100B",
        "name": "KoreVault Master GBP Barclays",
        "currency": "GBP",
        "balance": 100_000_000_000,
        "type": 1,
        "owner": "barclays-korenet",
    },
    {
        "id": "KV-MASTER-EUR",
        "name": "KoreVault Master EUR",
        "currency": "EUR",
        "balance": 500_000_000_000,
        "type": 1,
        "owner": "korenet-master",
    },
    # ── Sub-Vaults (Liquidity / Crypto / Compliance) ─────────────────────────
    {
        "id": "KV-INSTANT-75B",
        "name": "Instant Liquidity Vault",
        "currency": "EUR",
        "balance": 75_000_000_000,
        "type": 1,
        "owner": "korenet-liquidity",
    },
    {
        "id": "KV-CRYPTO-90B",
        "name": "Crypto Reserves Vault",
        "currency": "EUR",
        "balance": 90_000_000_000,
        "type": 1,
        "owner": "korenet-crypto",
    },
    {
        "id": "KV-COMPLIANCE-15B",
        "name": "Compliance Reserve Vault",
        "currency": "EUR",
        "balance": 15_000_000_000,
        "type": 1,
        "owner": "korenet-compliance",
    },
    # ── Treasury Vaults ───────────────────────────────────────────────────────
    {
        "id": "KV-AED-TREASURY",
        "name": "AED Treasury Vault",
        "currency": "AED",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "korenet-treasury",
    },
    {
        "id": "KV-HKD-TREASURY",
        "name": "HKD Treasury Vault",
        "currency": "HKD",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "korenet-treasury",
    },
    {
        "id": "KV-TREASURY-USD-001",
        "name": "Treasury USD Operations",
        "currency": "USD",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "korenet-treasury",
    },
    {
        "id": "KV-ZAR-TREASURY",
        "name": "ZAR Treasury Vault",
        "currency": "ZAR",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "korenet-treasury",
    },
    {
        "id": "treasury",
        "name": "Treasury Vault",
        "currency": "ZAR",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "korenet-treasury",
    },
    # ── Sovereign Vaults ──────────────────────────────────────────────────────
    {
        "id": "KV-GBP-SOVEREIGN-003",
        "name": "GBP Sovereign Vault",
        "currency": "GBP",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "korenet-sovereign",
    },
    {
        "id": "KV-SOV-001",
        "name": "Sovereign Vault 001",
        "currency": "USD",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "korenet-sovereign",
    },
    {
        "id": "KV-SOV-002",
        "name": "Sovereign Vault 002",
        "currency": "EUR",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "korenet-sovereign",
    },
    {
        "id": "KV-SOV-003",
        "name": "Sovereign Vault 003",
        "currency": "GBP",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "korenet-sovereign",
    },
    {
        "id": "KV-SOV-004",
        "name": "Sovereign Vault 004",
        "currency": "ZAR",
        "balance": 100_000_000_000,
        "type": 1,
        "owner": "korenet-sovereign",
    },
    {
        "id": "KV-SOV-005",
        "name": "Sovereign Vault 005",
        "currency": "AED",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "korenet-sovereign",
    },
    {
        "id": "KORE-VAULT-SOVEREIGN-001",
        "name": "Kore Sovereign Vault",
        "currency": "ZAR",
        "balance": 100_000_000_000,
        "type": 1,
        "owner": "korenet-sovereign",
    },
    # ── Institutional Vaults ──────────────────────────────────────────────────
    {
        "id": "KV-INST-001",
        "name": "Institutional Vault 001",
        "currency": "USD",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-INST-002",
        "name": "Institutional Vault 002",
        "currency": "EUR",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-INST-003",
        "name": "Institutional Vault 003",
        "currency": "GBP",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-INST-004",
        "name": "Institutional Vault 004",
        "currency": "ZAR",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-INST-005",
        "name": "Institutional Vault 005",
        "currency": "USD",
        "balance": 5_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-INST-006",
        "name": "Institutional Vault 006",
        "currency": "EUR",
        "balance": 5_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-INST-007",
        "name": "Institutional Vault 007",
        "currency": "AED",
        "balance": 5_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-INST-008",
        "name": "Institutional Vault 008",
        "currency": "HKD",
        "balance": 5_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-EUR-INSTITUTIONAL-001",
        "name": "EUR Institutional Vault",
        "currency": "EUR",
        "balance": 25_000_000_000,
        "type": 2,
        "owner": "institutional",
    },
    {
        "id": "KV-USD-CORPORATE-002",
        "name": "USD Corporate Vault",
        "currency": "USD",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "corporate",
    },
    # ── Infrastructure Vaults ─────────────────────────────────────────────────
    {
        "id": "KV-INF-001",
        "name": "Infrastructure Vault 001",
        "currency": "USD",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "infrastructure",
    },
    {
        "id": "KV-INF-002",
        "name": "Infrastructure Vault 002",
        "currency": "EUR",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "infrastructure",
    },
    {
        "id": "KV-INF-003",
        "name": "Infrastructure Vault 003",
        "currency": "GBP",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "infrastructure",
    },
    {
        "id": "KV-INF-01-SOV",
        "name": "Infrastructure Sovereign",
        "currency": "ZAR",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "infrastructure",
    },
    # ── Standard Vaults (KV-STD) ──────────────────────────────────────────────
    {
        "id": "KV-STD-001",
        "name": "Standard Vault 001",
        "currency": "USD",
        "balance": 1_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-002",
        "name": "Standard Vault 002",
        "currency": "EUR",
        "balance": 1_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-003",
        "name": "Standard Vault 003",
        "currency": "GBP",
        "balance": 1_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-004",
        "name": "Standard Vault 004",
        "currency": "ZAR",
        "balance": 1_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-005",
        "name": "Standard Vault 005",
        "currency": "AED",
        "balance": 1_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-006",
        "name": "Standard Vault 006",
        "currency": "HKD",
        "balance": 1_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-007",
        "name": "Standard Vault 007",
        "currency": "USDT",
        "balance": 500_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-008",
        "name": "Standard Vault 008",
        "currency": "USDC",
        "balance": 500_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-009",
        "name": "Standard Vault 009",
        "currency": "BTC",
        "balance": 1_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-010",
        "name": "Standard Vault 010",
        "currency": "ETH",
        "balance": 10_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-011",
        "name": "Standard Vault 011",
        "currency": "BNB",
        "balance": 50_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-012",
        "name": "Standard Vault 012",
        "currency": "SOL",
        "balance": 100_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-013",
        "name": "Standard Vault 013",
        "currency": "CNY",
        "balance": 5_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-014",
        "name": "Standard Vault 014",
        "currency": "SGD",
        "balance": 1_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    {
        "id": "KV-STD-015",
        "name": "Standard Vault 015",
        "currency": "JPY",
        "balance": 100_000_000_000,
        "type": 3,
        "owner": "standard",
    },
    # ── Exchange Vaults (KV-EXC) ──────────────────────────────────────────────
    {
        "id": "KV-EXC-001",
        "name": "Exchange Vault USD",
        "currency": "USD",
        "balance": 5_000_000_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-002",
        "name": "Exchange Vault EUR",
        "currency": "EUR",
        "balance": 5_000_000_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-003",
        "name": "Exchange Vault BTC",
        "currency": "BTC",
        "balance": 2_500,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-004",
        "name": "Exchange Vault ETH",
        "currency": "ETH",
        "balance": 25_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-005",
        "name": "Exchange Vault USDT",
        "currency": "USDT",
        "balance": 5_000_000_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-006",
        "name": "Exchange Vault USDC",
        "currency": "USDC",
        "balance": 2_500_000_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-007",
        "name": "Exchange Vault BNB",
        "currency": "BNB",
        "balance": 100_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-008",
        "name": "Exchange Vault SOL",
        "currency": "SOL",
        "balance": 200_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-009",
        "name": "Exchange Vault ZAR",
        "currency": "ZAR",
        "balance": 5_000_000_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-010",
        "name": "Exchange Vault GBP",
        "currency": "GBP",
        "balance": 2_500_000_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-011",
        "name": "Exchange Vault AED",
        "currency": "AED",
        "balance": 2_500_000_000,
        "type": 4,
        "owner": "exchange",
    },
    {
        "id": "KV-EXC-012",
        "name": "Exchange Vault HKD",
        "currency": "HKD",
        "balance": 2_500_000_000,
        "type": 4,
        "owner": "exchange",
    },
    # ── Crypto Vaults (KV-CRY) ────────────────────────────────────────────────
    {
        "id": "KV-CRY-001",
        "name": "Crypto Vault BTC",
        "currency": "BTC",
        "balance": 5_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-002",
        "name": "Crypto Vault ETH",
        "currency": "ETH",
        "balance": 50_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-003",
        "name": "Crypto Vault USDT",
        "currency": "USDT",
        "balance": 10_000_000_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-004",
        "name": "Crypto Vault USDC",
        "currency": "USDC",
        "balance": 5_000_000_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-005",
        "name": "Crypto Vault BNB",
        "currency": "BNB",
        "balance": 200_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-006",
        "name": "Crypto Vault SOL",
        "currency": "SOL",
        "balance": 500_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-007",
        "name": "Crypto Vault XRP",
        "currency": "XRP",
        "balance": 50_000_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-008",
        "name": "Crypto Vault ADA",
        "currency": "ADA",
        "balance": 100_000_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-009",
        "name": "Crypto Vault DOT",
        "currency": "DOT",
        "balance": 10_000_000,
        "type": 5,
        "owner": "crypto",
    },
    {
        "id": "KV-CRY-010",
        "name": "Crypto Vault AVAX",
        "currency": "AVAX",
        "balance": 5_000_000,
        "type": 5,
        "owner": "crypto",
    },
    # ── Mirror Vaults (KV-MIR) ────────────────────────────────────────────────
    {
        "id": "KV-MIR-001",
        "name": "Mirror Vault USD",
        "currency": "USD",
        "balance": 10_000_000_000,
        "type": 6,
        "owner": "mirror",
    },
    {
        "id": "KV-MIR-002",
        "name": "Mirror Vault EUR",
        "currency": "EUR",
        "balance": 10_000_000_000,
        "type": 6,
        "owner": "mirror",
    },
    {
        "id": "KV-MIR-003",
        "name": "Mirror Vault GBP",
        "currency": "GBP",
        "balance": 5_000_000_000,
        "type": 6,
        "owner": "mirror",
    },
    {
        "id": "KV-MIR-004",
        "name": "Mirror Vault ZAR",
        "currency": "ZAR",
        "balance": 10_000_000_000,
        "type": 6,
        "owner": "mirror",
    },
    {
        "id": "KV-MIR-005",
        "name": "Mirror Vault CNY",
        "currency": "CNY",
        "balance": 50_000_000_000,
        "type": 6,
        "owner": "mirror",
    },
    {
        "id": "KV-MIR-006",
        "name": "Mirror Vault HKD",
        "currency": "HKD",
        "balance": 10_000_000_000,
        "type": 6,
        "owner": "mirror",
    },
    # ── Fiat Vaults (KV-FIAT) ─────────────────────────────────────────────────
    {
        "id": "KV-FIAT-001",
        "name": "Fiat Vault USD",
        "currency": "USD",
        "balance": 25_000_000_000,
        "type": 7,
        "owner": "fiat",
    },
    {
        "id": "KV-FIAT-002",
        "name": "Fiat Vault EUR",
        "currency": "EUR",
        "balance": 25_000_000_000,
        "type": 7,
        "owner": "fiat",
    },
    {
        "id": "KV-FIAT-003",
        "name": "Fiat Vault GBP",
        "currency": "GBP",
        "balance": 10_000_000_000,
        "type": 7,
        "owner": "fiat",
    },
    {
        "id": "KV-FIAT-004",
        "name": "Fiat Vault ZAR",
        "currency": "ZAR",
        "balance": 50_000_000_000,
        "type": 7,
        "owner": "fiat",
    },
    {
        "id": "KV-FIAT-005",
        "name": "Fiat Vault AED",
        "currency": "AED",
        "balance": 10_000_000_000,
        "type": 7,
        "owner": "fiat",
    },
    {
        "id": "KV-FIAT-006",
        "name": "Fiat Vault HKD",
        "currency": "HKD",
        "balance": 10_000_000_000,
        "type": 7,
        "owner": "fiat",
    },
    {
        "id": "KV-FIAT-007",
        "name": "Fiat Vault CNY",
        "currency": "CNY",
        "balance": 25_000_000_000,
        "type": 7,
        "owner": "fiat",
    },
    {
        "id": "KV-FIAT-008",
        "name": "Fiat Vault SGD",
        "currency": "SGD",
        "balance": 5_000_000_000,
        "type": 7,
        "owner": "fiat",
    },
    # ── Regional Vaults ───────────────────────────────────────────────────────
    {
        "id": "KV-NY-USD",
        "name": "New York USD Vault",
        "currency": "USD",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "korenet-ny",
    },
    {
        "id": "KV-SG-SGD",
        "name": "Singapore SGD Vault",
        "currency": "SGD",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "korenet-sg",
    },
    {
        "id": "KV-HK-OPERATIONS",
        "name": "Hong Kong Operations Vault",
        "currency": "HKD",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "korenet-hk",
    },
    {
        "id": "KV-CAPITEC-ZAR-1M",
        "name": "Capitec ZAR Vault 1M",
        "currency": "ZAR",
        "balance": 1_000_000,
        "type": 3,
        "owner": "capitec",
    },
    {
        "id": "KV-BWM-4B-ZAR",
        "name": "BWM 4B ZAR Vault",
        "currency": "ZAR",
        "balance": 4_000_000_000,
        "type": 2,
        "owner": "bw-maiden",
    },
    {
        "id": "KV-BWM-4B-ZAR-VAULT",
        "name": "BWM 4B ZAR Institutional",
        "currency": "ZAR",
        "balance": 4_000_000_000,
        "type": 2,
        "owner": "bw-maiden",
    },
    # ── KORE-VAULT Named Vaults ───────────────────────────────────────────────
    {
        "id": "KORE-VAULT-001",
        "name": "KoreVault Primary",
        "currency": "EUR",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "korenet",
    },
    {
        "id": "KORE-VAULT-EUR",
        "name": "KoreVault EUR",
        "currency": "EUR",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "korenet",
    },
    {
        "id": "KORE-VAULT-EUR-001",
        "name": "KoreVault EUR 001",
        "currency": "EUR",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "korenet",
    },
    {
        "id": "KORE-VAULT-USD",
        "name": "KoreVault USD",
        "currency": "USD",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "korenet",
    },
    {
        "id": "KORE-VAULT-USD-001",
        "name": "KoreVault USD 001",
        "currency": "USD",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "korenet",
    },
    {
        "id": "KORE-VAULT-USDC-001",
        "name": "KoreVault USDC 001",
        "currency": "USDC",
        "balance": 5_000_000_000,
        "type": 1,
        "owner": "korenet",
    },
    {
        "id": "KORE-VAULT-MASTER-001",
        "name": "KoreVault Master 001",
        "currency": "EUR",
        "balance": 500_000_000_000,
        "type": 1,
        "owner": "korenet-master",
    },
    # ── Vector Zulu Vaults ────────────────────────────────────────────────────
    {
        "id": "VZ-USD-VAULT",
        "name": "Vector Zulu USD Vault",
        "currency": "USD",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "vector-zulu",
    },
    {
        "id": "VZ-USDT-VAULT",
        "name": "Vector Zulu USDT Vault",
        "currency": "USDT",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "vector-zulu",
    },
    {
        "id": "VZ-BTC-VAULT",
        "name": "Vector Zulu BTC Vault",
        "currency": "BTC",
        "balance": 5_000,
        "type": 1,
        "owner": "vector-zulu",
    },
    # ── Investec Nostro Vaults ────────────────────────────────────────────────
    {
        "id": "INVESTEC-NOSTRO-MARJORIE-20B",
        "name": "Investec Nostro Marjorie",
        "currency": "ZAR",
        "balance": 20_000_000_000,
        "type": 1,
        "owner": "investec-nostro",
    },
    {
        "id": "INVESTEC-NOSTRO-50023258486",
        "name": "Investec Nostro 50023258486",
        "currency": "ZAR",
        "balance": 5_000_000_000,
        "type": 1,
        "owner": "investec-nostro",
    },
    {
        "id": "INVESTEC-NOSTRO-ZAR-001",
        "name": "Investec Nostro ZAR",
        "currency": "ZAR",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "investec-nostro",
    },
    {
        "id": "INVESTEC-NOSTRO-USD-001",
        "name": "Investec Nostro USD",
        "currency": "USD",
        "balance": 5_000_000_000,
        "type": 1,
        "owner": "investec-nostro",
    },
    {
        "id": "INVESTEC-NOSTRO-ZAR-POOL",
        "name": "Investec Nostro ZAR Pool",
        "currency": "ZAR",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "investec-nostro",
    },
    {
        "id": "INVESTEC-NOSTRO-EUR-39",
        "name": "Investec Nostro EUR",
        "currency": "EUR",
        "balance": 5_000_000_000,
        "type": 1,
        "owner": "investec-nostro",
    },
    # ── FNB ZAR Vaults ────────────────────────────────────────────────────────
    {
        "id": "FNB-ZAR-VAULT-MAIN",
        "name": "FNB ZAR Main Vault",
        "currency": "ZAR",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "fnb",
    },
    {
        "id": "FNB-ZAR-VAULT-50B",
        "name": "FNB ZAR Vault 50B",
        "currency": "ZAR",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "fnb",
    },
    {
        "id": "FNB-ZAR-VAULT-BW-MAIDEN-631431",
        "name": "FNB ZAR BW Maiden",
        "currency": "ZAR",
        "balance": 25_000_000_000,
        "type": 2,
        "owner": "bw-maiden",
    },
    {
        "id": "FNB-ZAR-VAULT-SOVEREIGN",
        "name": "FNB ZAR Sovereign Vault",
        "currency": "ZAR",
        "balance": 100_000_000_000,
        "type": 1,
        "owner": "fnb-sovereign",
    },
    {
        "id": "FNB-ZAR-VAULT-SOVEREIGN-001",
        "name": "FNB ZAR Sovereign Vault 001",
        "currency": "ZAR",
        "balance": 100_000_000_000,
        "type": 1,
        "owner": "fnb-sovereign",
    },
    {
        "id": "FNB-ZAR-VAULT-TREASURY",
        "name": "FNB ZAR Treasury Vault",
        "currency": "ZAR",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "fnb-treasury",
    },
    {
        "id": "FNB-ZAR-VAULT-TREASURY-627921",
        "name": "FNB ZAR Treasury 627921",
        "currency": "ZAR",
        "balance": 25_000_000_000,
        "type": 1,
        "owner": "fnb-treasury",
    },
    {
        "id": "FNB-ZAR-VAULT-LEDGER-20B",
        "name": "FNB ZAR Ledger 20B",
        "currency": "ZAR",
        "balance": 20_000_000_000,
        "type": 1,
        "owner": "fnb",
    },
    {
        "id": "FNB-ZAR-VAULT-KORECHAIN-631937",
        "name": "FNB ZAR KoreChain 631937",
        "currency": "ZAR",
        "balance": 10_000_000_000,
        "type": 2,
        "owner": "fnb",
    },
    {
        "id": "FNB-ZAR-VAULT-1053597150",
        "name": "FNB ZAR Account 1053597150",
        "currency": "ZAR",
        "balance": 5_000_000_000,
        "type": 3,
        "owner": "fnb",
    },
    {
        "id": "FNB-ZAR-VAULT-63172234460",
        "name": "FNB ZAR Account 63172234460",
        "currency": "ZAR",
        "balance": 5_000_000_000,
        "type": 3,
        "owner": "fnb",
    },
    # ── Bank of China Vaults ──────────────────────────────────────────────────
    {
        "id": "BOC-HK-VAULT",
        "name": "BOC Hong Kong Vault",
        "currency": "HKD",
        "balance": 10_000_000_000,
        "type": 1,
        "owner": "boc-hk",
    },
    {
        "id": "BOC-HK-50B-HKD-VAULT",
        "name": "BOC HK 50B HKD Vault",
        "currency": "HKD",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "boc-hk",
    },
    {
        "id": "BOC-HK-TREASURY-VAULT-50B",
        "name": "BOC HK Treasury Vault 50B",
        "currency": "HKD",
        "balance": 50_000_000_000,
        "type": 1,
        "owner": "boc-hk",
    },
    {
        "id": "BOC-HK-INSTITUTIONAL-VAULT",
        "name": "BOC HK Institutional Vault",
        "currency": "HKD",
        "balance": 25_000_000_000,
        "type": 2,
        "owner": "boc-hk",
    },
    {
        "id": "BOC-INST-VAULT",
        "name": "BOC Institutional Vault",
        "currency": "CNY",
        "balance": 100_000_000_000,
        "type": 2,
        "owner": "boc",
    },
    {
        "id": "BOC-INSTITUTIONAL-VAULT",
        "name": "BOC Institutional Vault Primary",
        "currency": "CNY",
        "balance": 100_000_000_000,
        "type": 2,
        "owner": "boc",
    },
    # ── Ledger Vault ──────────────────────────────────────────────────────────
    {
        "id": "KV-LEDGER-20170628-001",
        "name": "Ledger Genesis Vault",
        "currency": "USD",
        "balance": 1_000_000_000,
        "type": 3,
        "owner": "ledger",
    },
    # Kraken data plane (SOV-HEAL-VAULT-DATA-20260521 / KRAKEN-20B-USD-POOL)
    {
        "id": "KRAKEN-TREASURY-VAULT-20B",
        "name": "Kraken 20B USD Treasury Vault",
        "currency": "USD",
        "balance": 20_000_000_000,
        "type": 1,
        "owner": "kraken-treasury",
    },
    {
        "id": "KRAKEN-CRYPTO-SOVEREIGN-VAULT",
        "name": "Kraken Crypto Sovereign Vault",
        "currency": "USD",
        "balance": 20_000_000_000,
        "type": 1,
        "owner": "kraken-crypto-sovereign",
    },
    {
        "id": "VAULT-EXCH-20260202014758-9942DF5B",
        "name": "Kraken Exchange Vault",
        "currency": "USD",
        "balance": 500_000_000,
        "type": 1,
        "owner": "kraken-exchange",
    },
    # Deutsche Bank data plane (SOV-SEED-DEUTSCHE-VAULT-20260521 / DEUTSCHE-40B-EUR-POOL)
    {
        "id": "KORE-USDT-VAULT-20B-DEUTSCHE",
        "name": "Deutsche Bank Treasury Vault (USDT 20B)",
        "currency": "USDT",
        "balance": 20_000_000_000,
        "type": 1,
        "owner": "deutsche-bank-treasury",
    },
    {
        "id": "DEUTSCHE-TREASURY-VAULT-40B",
        "name": "Deutsche Bank 40B EUR Treasury Vault",
        "currency": "EUR",
        "balance": 40_000_000_000,
        "type": 1,
        "owner": "deutsche-bank-treasury",
    },
    {
        "id": "deutsche-bank-institutional-vault",
        "name": "Deutsche Bank Institutional Vault",
        "currency": "EUR",
        "balance": 40_000_000_000,
        "type": 2,
        "owner": "deutsche-bank-institutional",
    },
    {
        "id": "KORE-USDT-DB-B82B8226",
        "name": "Deutsche Bank Kore_USDT Vault",
        "currency": "USDT",
        "balance": 166_000_000_000,
        "type": 1,
        "owner": "deutsche-bank-kore-usdt",
    },
]


def _require_open_transaction(cur):
    """Abort seeding once SQL Server has rolled back the seeding transaction.

    A caught per-row error such as a deadlock victim (1205) rolls back the
    whole transaction, dropping earlier rows and the autonomy latch lock;
    continuing would commit later rows without the latch.
    """
    cur.execute("SELECT XACT_STATE()")
    if cur.fetchone()[0] != 1:
        raise RuntimeError(
            "FAIL-CLOSED: vault seeding transaction was rolled back; "
            "aborting without the autonomy latch held"
        )


def seed_vaults():
    """Seed all vaults into both Vaults and vaults tables."""
    seen_ids = {v["id"] for v in VAULTS}
    external = _load_external_vault_defs(seen_ids)
    rtn_corridors = _load_rtn_corridor_vault_defs(seen_ids)
    all_vaults = VAULTS + external + rtn_corridors
    logger.info(
        "Vault definitions: %d hardcoded + %d from registrations/pairing specs "
        "+ %d RTN corridor vaults",
        len(VAULTS),
        len(external),
        len(rtn_corridors),
    )

    # One transaction: the latch row lock taken by require_autonomy is held
    # until the final commit, so a HALT cannot interleave with the seeding.
    conn = korenet_mssql.connect(autocommit=False)
    cur = conn.cursor()
    require_autonomy(cur, "bank_vault_seeding", dialect="mssql")

    now = datetime.now(timezone.utc)
    inserted_ef = 0
    inserted_py = 0
    inserted_bal = 0

    for v in all_vaults:
        # ── EF Core table (EF Core table) ───────────────────
        try:
            is_locked = v.get("is_locked")
            compliance = v.get("compliance_level")
            cur.execute(
                """
                UPDATE fabric.Vaults SET
                    VaultName = ?, Balance = ?, Currency = ?, LastModified = ?,
                    IsLocked = COALESCE(CAST(? AS bit), IsLocked),
                    RegulatoryComplianceLevel = COALESCE(CAST(? AS nvarchar(max)), RegulatoryComplianceLevel)
                WHERE Id = ?;
                IF @@ROWCOUNT = 0
                INSERT INTO fabric.Vaults (Id, VaultName, Currency, Balance,
                    VaultType, IsLocked, OwnerId, OrganizationType,
                    Jurisdiction, RegulatoryComplianceLevel, MultiSigThreshold,
                    DailyLimit, WeeklyLimit, PerTxLimit,
                    EnableInfinityFeatures, EnableDrawdownManagement,
                    EnableImmediateSettlement, IsPayLockXVault,
                    Custodian, CreatedAt, LastModified,
                    OwnershipTier, OwnershipEvidenceRef,
                    SecondaryCustodians, JointOwners)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?, 3,
                    ?, ?, ?, 1, 1, 1, 0,
                    'KoreNet Custody', ?, ?,
                    0, '', '[]', '[]')
            """,
                (
                    v["name"],
                    v["balance"],
                    v["currency"],
                    now,
                    is_locked,
                    compliance,
                    v["id"],
                    v["id"],
                    v["name"],
                    v["currency"],
                    v["balance"],
                    v["type"],
                    0 if is_locked is None else (1 if is_locked else 0),
                    v["owner"],
                    compliance or "TIER_A",
                    _limit(v["balance"], "0.1"),  # daily limit 10%
                    _limit(v["balance"], "0.5"),  # weekly limit 50%
                    _limit(v["balance"], "0.04"),  # per-tx limit 4%
                    now,
                    now,
                ),
            )
            inserted_ef += 1
        except Exception as e:
            logger.warning("EF table skip %s: %s", v["id"], e)
            _require_open_transaction(cur)

        # ── Python table (korenet.vaults) ─────────────────────────────────
        try:
            cur.execute(
                """
                UPDATE korenet.vaults SET
                    vault_name = ?, balance = ?, currency = ?, last_modified = ?,
                    is_locked = COALESCE(CAST(? AS bit), is_locked),
                    regulatory_compliance_level = COALESCE(CAST(? AS nvarchar(100)), regulatory_compliance_level)
                WHERE id = ?;
                IF @@ROWCOUNT = 0
                INSERT INTO korenet.vaults (id, vault_name, currency, balance,
                    vault_type, is_locked, owner_id, organization_type,
                    jurisdiction, regulatory_compliance_level, multi_sig_threshold,
                    daily_limit, weekly_limit, per_tx_limit,
                    enable_infinity_features, enable_drawdown_management,
                    enable_immediate_settlement, is_pay_lockx_vault,
                    custodian, created_at, last_modified)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?, 3,
                    ?, ?, ?, 1, 1, 1, 0,
                    'KoreNet Custody', ?, ?)
            """,
                (
                    v["name"],
                    v["balance"],
                    v["currency"],
                    now,
                    is_locked,
                    compliance,
                    v["id"],
                    v["id"],
                    v["name"],
                    v["currency"],
                    v["balance"],
                    v["type"],
                    0 if is_locked is None else (1 if is_locked else 0),
                    v["owner"],
                    compliance or "TIER_A",
                    _limit(v["balance"], "0.1"),
                    _limit(v["balance"], "0.5"),
                    _limit(v["balance"], "0.04"),
                    now,
                    now,
                ),
            )
            inserted_py += 1
        except Exception as e:
            logger.warning("PY table skip %s: %s", v["id"], e)
            _require_open_transaction(cur)

        # ── Declared-balance row (fabric.VaultBalances) — opt-in per vault ───
        # Only vaults flagged seedVaultBalanceRow get a declared-balance row;
        # the seed journal backfill runbook sources pairs from this table.
        if v.get("seed_balance_row"):
            try:
                cur.execute(
                    """
                    UPDATE fabric.VaultBalances SET
                        Currency = ?, AvailableBalance = ?, UpdatedAt = ?
                    WHERE VaultId = ?;
                    IF @@ROWCOUNT = 0
                    INSERT INTO fabric.VaultBalances (VaultId, Currency,
                        AvailableBalance, ReservedBalance, UpdatedAt)
                    VALUES (?, ?, ?, 0, ?)
                """,
                    (
                        v["currency"],
                        v["balance"],
                        now,
                        v["id"],
                        v["id"],
                        v["currency"],
                        v["balance"],
                        now,
                    ),
                )
                inserted_bal += 1
            except Exception as e:
                logger.warning("VaultBalances skip %s: %s", v["id"], e)
                _require_open_transaction(cur)

    conn.commit()
    cur.close()
    conn.close()

    logger.info(
        "Seeded %d vaults into EF Core table, %d into Python table, %d VaultBalances rows",
        inserted_ef,
        inserted_py,
        inserted_bal,
    )
    logger.info("Total vault definitions: %d", len(all_vaults))
    return inserted_ef, inserted_py, len(all_vaults)


if __name__ == "__main__":
    # fail-closed: exits unless an Azure SQL connection string is resolvable
    korenet_mssql.connection_string()
    ef, py, total = seed_vaults()
    print(
        json.dumps(
            {
                "status": "complete",
                "ef_core_vaults": ef,
                "python_vaults": py,
                "total_definitions": total,
            },
            indent=2,
        )
    )
