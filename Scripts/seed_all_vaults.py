#!/usr/bin/env python3
"""
Seed All KoreNet Vaults into PostgreSQL
========================================
Inserts all known vault definitions into both the "Vaults" (EF Core/.NET)
and "vaults" (Python/FastAPI) tables in the korenet_fabric database.

Uses ON CONFLICT to upsert — safe to re-run.

Kore Collective (Pty) Ltd · 2020/118214/07
"""

<<<<<<< Updated upstream
import glob
import json
import logging
import os
import re
=======
import json
import logging
import os
>>>>>>> Stashed changes
import sys
from datetime import datetime, timezone

import psycopg2

<<<<<<< Updated upstream
try:
    import yaml
except ImportError:  # pragma: no cover — pairing-spec ingestion degraded
    yaml = None

=======
>>>>>>> Stashed changes
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s"
)
logger = logging.getLogger(__name__)

<<<<<<< Updated upstream
REGISTRATIONS_DIR = os.getenv(
    "VAULT_SEED_REGISTRATIONS_DIR", "/app/global_vault_registrations"
)
PAIRING_SPECS_DIR = os.getenv("VAULT_SEED_PAIRING_SPECS_DIR", "/app/config/vaults")


def _num(value):
    """Parse a numeric balance field; returns 0 for non-numeric strings."""
    if value is None:
        return 0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0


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
            # currency is the trailing ISO token: "NOSTRO-EIB-USD-001" -> USD,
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
                    "type": 1,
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
                            "type": 1,
                            "owner": (entry.get("bank_name") or "korenet-paired")
                            .lower()
                            .replace(" ", "-"),
                            "seed_balance_row": entry.get("seedVaultBalanceRow") is True
                            or entry.get("seed_balance_row") is True,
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


=======
>>>>>>> Stashed changes
DB_HOST = os.getenv("KORENET_PG_HOST", "korenetprog.postgres.database.azure.com")
DB_NAME = os.getenv("KORENET_PG_DB", "korenet_fabric")
DB_USER = os.getenv("KORENET_PG_USER", "bryanadmin")
DB_PASS = os.getenv("KORENET_PG_PASS", "")
DB_PORT = int(os.getenv("KORENET_PG_PORT", "5432"))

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


def seed_vaults():
    """Seed all vaults into both Vaults and vaults tables."""
<<<<<<< Updated upstream
    seen_ids = {v["id"] for v in VAULTS}
    external = _load_external_vault_defs(seen_ids)
    all_vaults = VAULTS + external
    logger.info(
        "Vault definitions: %d hardcoded + %d from registrations/pairing specs",
        len(VAULTS),
        len(external),
    )

    dsn = os.getenv("KORENET_PG_CONNECTION_STRING", "")
    conn = (
        psycopg2.connect(dsn)
        if dsn
        else psycopg2.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT,
            sslmode="require",
        )
=======
    conn = psycopg2.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        port=DB_PORT,
        sslmode="require",
>>>>>>> Stashed changes
    )
    conn.autocommit = True
    cur = conn.cursor()

    now = datetime.now(timezone.utc).isoformat()
    inserted_ef = 0
    inserted_py = 0
<<<<<<< Updated upstream
    inserted_bal = 0

    for v in all_vaults:
=======

    for v in VAULTS:
>>>>>>> Stashed changes
        # ── EF Core table ("Vaults") ─────────────────────────────────────
        try:
            cur.execute(
                """
                INSERT INTO "Vaults" ("Id", "VaultName", "Currency", "Balance",
                    "VaultType", "IsLocked", "OwnerId", "OrganizationType",
                    "Jurisdiction", "RegulatoryComplianceLevel", "MultiSigThreshold",
                    "DailyLimit", "WeeklyLimit", "PerTxLimit",
                    "EnableInfinityFeatures", "EnableDrawdownManagement",
                    "EnableImmediateSettlement", "IsPayLockXVault",
                    "Custodian", "CreatedAt", "LastModified")
                VALUES (%s, %s, %s, %s, %s, false, %s, 0, 0, 'TIER_A', 3,
                    %s, %s, %s, true, true, true, false,
                    'KoreNet Custody', %s, %s)
                ON CONFLICT ("Id") DO UPDATE SET
                    "VaultName" = EXCLUDED."VaultName",
                    "Balance"   = EXCLUDED."Balance",
                    "Currency"  = EXCLUDED."Currency",
                    "LastModified" = EXCLUDED."LastModified"
            """,
                (
                    v["id"],
                    v["name"],
                    v["currency"],
                    v["balance"],
                    v["type"],
                    v["owner"],
                    v["balance"] * 0.1,  # daily limit 10%
                    v["balance"] * 0.5,  # weekly limit 50%
                    v["balance"] * 0.04,  # per-tx limit 4%
                    now,
                    now,
                ),
            )
            inserted_ef += 1
        except Exception as e:
            logger.warning("EF table skip %s: %s", v["id"], e)

        # ── Python table ("vaults") ───────────────────────────────────────
        try:
            cur.execute(
                """
                INSERT INTO vaults (id, vault_name, currency, balance,
                    vault_type, is_locked, owner_id, organization_type,
                    jurisdiction, regulatory_compliance_level, multi_sig_threshold,
                    daily_limit, weekly_limit, per_tx_limit,
                    enable_infinity_features, enable_drawdown_management,
                    enable_immediate_settlement, is_pay_lockx_vault,
                    custodian, created_at, last_modified)
                VALUES (%s, %s, %s, %s, %s, false, %s, 0, 0, 'TIER_A', 3,
                    %s, %s, %s, true, true, true, false,
                    'KoreNet Custody', %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    vault_name   = EXCLUDED.vault_name,
                    balance      = EXCLUDED.balance,
                    currency     = EXCLUDED.currency,
                    last_modified = EXCLUDED.last_modified
            """,
                (
                    v["id"],
                    v["name"],
                    v["currency"],
                    v["balance"],
                    v["type"],
                    v["owner"],
                    v["balance"] * 0.1,
                    v["balance"] * 0.5,
                    v["balance"] * 0.04,
                    now,
                    now,
                ),
            )
            inserted_py += 1
        except Exception as e:
            logger.warning("PY table skip %s: %s", v["id"], e)

<<<<<<< Updated upstream
        # ── Declared-balance row ("VaultBalances") — opt-in per vault ─────
        # Only vaults flagged seedVaultBalanceRow get a declared-balance row;
        # the seed journal backfill runbook sources pairs from this table.
        if v.get("seed_balance_row"):
            try:
                cur.execute(
                    """
                    INSERT INTO "VaultBalances" ("VaultId", "Currency",
                        "AvailableBalance", "ReservedBalance", "UpdatedAt")
                    VALUES (%s, %s, %s, 0, %s)
                    ON CONFLICT ("VaultId") DO UPDATE SET
                        "AvailableBalance" = EXCLUDED."AvailableBalance",
                        "UpdatedAt" = EXCLUDED."UpdatedAt"
                """,
                    (v["id"], v["currency"], v["balance"], now),
                )
                inserted_bal += 1
            except Exception as e:
                logger.warning("VaultBalances skip %s: %s", v["id"], e)

=======
>>>>>>> Stashed changes
    cur.close()
    conn.close()

    logger.info(
<<<<<<< Updated upstream
        "Seeded %d vaults into EF Core table, %d into Python table, %d VaultBalances rows",
        inserted_ef,
        inserted_py,
        inserted_bal,
    )
    logger.info("Total vault definitions: %d", len(all_vaults))
    return inserted_ef, inserted_py, len(all_vaults)


if __name__ == "__main__":
    if not (DB_PASS or os.getenv("KORENET_PG_CONNECTION_STRING")):
        logger.error("KORENET_PG_PASS not set. Use: export KORENET_PG_PASS='...'")
        sys.exit(1)
    ef, py, total = seed_vaults()
=======
        "Seeded %d vaults into EF Core table, %d into Python table",
        inserted_ef,
        inserted_py,
    )
    logger.info("Total vault definitions: %d", len(VAULTS))
    return inserted_ef, inserted_py


if __name__ == "__main__":
    if not DB_PASS:
        logger.error("KORENET_PG_PASS not set. Use: export KORENET_PG_PASS='...'")
        sys.exit(1)
    ef, py = seed_vaults()
>>>>>>> Stashed changes
    print(
        json.dumps(
            {
                "status": "complete",
                "ef_core_vaults": ef,
                "python_vaults": py,
<<<<<<< Updated upstream
                "total_definitions": total,
=======
                "total_definitions": len(VAULTS),
>>>>>>> Stashed changes
            },
            indent=2,
        )
    )
