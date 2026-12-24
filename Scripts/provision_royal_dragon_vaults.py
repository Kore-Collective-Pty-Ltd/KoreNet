#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Provision 13 Royal Dragon Vaults into korenet_fabric (Vaults + VaultBalances + vaults).

Aligns with config/vaults/royal-dragon-vault-cluster.yaml and Eternal Dragon Kingdom fleet.
Safe to re-run (ON CONFLICT upsert). correlationId: ROYAL-DRAGON-PROVISION-20260607

Requires KORENET_SQL_PASSWORD or postgresql-password from Key Vault.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

CORRELATION_ID = "ROYAL-DRAGON-PROVISION-20260607"
OWNER = "eternal-dragon-kingdom"

DB_HOST = os.getenv("KORENET_SQL_HOST", "korenetprog.postgres.database.azure.com")
DB_NAME = os.getenv("KORENET_SQL_DATABASE", "korenet_fabric")
DB_USER = os.getenv("KORENET_SQL_USER", "bryanadmin")
DB_PASS = os.getenv("KORENET_SQL_PASSWORD", "")
DB_PORT = int(os.getenv("KORENET_SQL_PORT", "5432"))

ROYAL_DRAGON_VAULTS = [
    ("I", "Liquidity", "USD", "t0_liquidity"),
    ("II", "Settlement", "USD", "cross_kingdom_settlement"),
    ("III", "ZNCD", "USD", "zero_coupon_collateral"),
    ("IV", "Corporate", "USD", "ecosystem_ncd"),
    ("V", "Sovereign Banks", "USD", "correspondent_ncd"),
    ("VI", "Bonds", "USD", "surety_promissory"),
    ("VII", "Bunker BTC", "BTC", "cold_btc_store"),
    ("VIII", "Bunker ETH", "ETH", "smart_contract_anchor"),
    ("IX", "Bunker Stable", "USDT", "stablecoin_rails"),
    ("X", "Escrow", "USD", "kingdom_escrow"),
    ("XI", "Insurance", "USD", "collateral_wrap"),
    ("XII", "Proof / Attestation", "USD", "por_lick_anchor"),
    ("XIII", "Contingency", "USD", "crown_gated_buffer"),
]


def build_vault_defs() -> list[dict]:
    vaults = []
    for numeral, mandate, currency, role in ROYAL_DRAGON_VAULTS:
        vault_id = f"ROYAL-DRAGON-VAULT-{numeral}"
        vaults.append({
            "id": vault_id,
            "name": f"Royal Dragon Vault {numeral} - {mandate}",
            "currency": currency,
            "balance": 0.0,
            "type": 1,
            "owner": OWNER,
            "paired_wallets": [],
            "tags": [
                "ROYAL-DRAGON-VAULT",
                "ROYAL-SECURE-VAULT",
                "eternal-dragon-kingdom",
                f"mandate-{numeral}",
                role,
                CORRELATION_ID,
            ],
        })
    return vaults


def seed(dry_run: bool = False) -> dict:
    vaults = build_vault_defs()
    if not DB_PASS and not dry_run:
        raise SystemExit("KORENET_SQL_PASSWORD not set")

    now = datetime.now(timezone.utc)
    results = {
        "correlationId": CORRELATION_ID,
        "owner": OWNER,
        "vaultCount": len(vaults),
        "vaults": [],
        "dry_run": dry_run,
    }

    if dry_run:
        results["would_seed"] = [v["id"] for v in vaults]
        return results

    conn = _sql_connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        port=DB_PORT,
        sslmode="require",
    )
    conn.autocommit = True
    cur = conn.cursor()

    for v in vaults:
        paired = "{}"
        tags = "{" + ",".join(f'"{t}"' for t in v["tags"]) + "}"
        balance = float(v["balance"])

        cur.execute(
            """
            INSERT INTO "Vaults" (
                "Id", "OwnerId", "Balance", "EncryptedOwnerId",
                "VaultType", "OrganizationType", "IsPayLockXVault",
                "MultiSigThreshold", "AuthorizedSigners",
                "WeeklyLimit", "DailyLimit", "PerTxLimit",
                "CallableInsuranceBondId", "RegulatoryComplianceLevel",
                "EnableInfinityFeatures", "EnableDrawdownManagement",
                "EnableImmediateSettlement", "Custodian",
                "IntegrationTags", "CreatedAt", "LastModified",
                "IsLocked", "Currency", "VaultName",
                "PairedWallets", "IssuedCards"
            )
            VALUES (
                ?, ?, ?, '',
                ?, 0, FALSE,
                2, '{bryan-maiden,eternal-dragon-kingdom}',
                ?, ?, ?,
                '', 'TIER_A',
                TRUE, TRUE, TRUE, 'Eternal Dragon Kingdom / KoreNet Custody',
                TRY_CONVERT(NVARCHAR(MAX), ?)[], ?, ?,
                FALSE, ?, ?,
                TRY_CONVERT(NVARCHAR(MAX), ?)[], '{}'
            )
            ON CONFLICT ("Id") DO UPDATE SET
                "VaultName" = EXCLUDED."VaultName",
                "Currency" = EXCLUDED."Currency",
                "OwnerId" = EXCLUDED."OwnerId",
                "IntegrationTags" = EXCLUDED."IntegrationTags",
                "LastModified" = EXCLUDED."LastModified"
            """,
            (
                v["id"],
                v["owner"],
                balance,
                v["type"],
                max(balance * 0.5, 0),
                max(balance * 0.1, 0),
                max(balance * 0.04, 0),
                tags,
                now,
                now,
                v["currency"],
                v["name"],
                paired,
            ),
        )

        cur.execute(
            """
            INSERT INTO "VaultBalances" ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
            VALUES (?, ?, ?, 0, ?)
            ON CONFLICT ("VaultId") DO UPDATE SET
                "Currency" = EXCLUDED."Currency",
                "UpdatedAt" = EXCLUDED."UpdatedAt"
            """,
            (v["id"], v["currency"], balance, now),
        )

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
                VALUES (?, ?, ?, ?, ?, false, ?, 0, 0, 'TIER_A', 2,
                    0, 0, 0, true, true, true, false,
                    'Eternal Dragon Kingdom / KoreNet Custody', ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    vault_name = EXCLUDED.vault_name,
                    currency = EXCLUDED.currency,
                    owner_id = EXCLUDED.owner_id,
                    last_modified = EXCLUDED.last_modified
                """,
                (
                    v["id"],
                    v["name"],
                    v["currency"],
                    balance,
                    v["type"],
                    v["owner"],
                    now,
                    now,
                ),
            )
        except Exception as exc:
            logger.warning("Python vaults table skip ?: ?", v["id"], exc)

        cur.execute(
            'SELECT "Id", "Balance", "Currency", "VaultName" FROM "Vaults" WHERE "Id" = ?',
            (v["id"],),
        )
        row = cur.fetchone()
        results["vaults"].append({
            "id": row[0],
            "name": row[3],
            "balance": float(row[1]),
            "currency": row[2],
            "status": "provisioned",
        })
        logger.info("Provisioned %s (%s %s)", row[0], row[1], row[2])

    cur.close()
    conn.close()
    results["status"] = "complete"
    return results


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    if not dry and not DB_PASS:
        logger.error("Set KORENET_SQL_PASSWORD or pass via Key Vault before running")
        sys.exit(1)
    out = seed(dry_run=dry)
    print(json.dumps(out, indent=2))
