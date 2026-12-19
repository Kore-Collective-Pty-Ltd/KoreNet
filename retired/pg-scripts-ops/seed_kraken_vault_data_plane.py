<<<<<<< origin/main
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Seed Kraken vault data-plane rows into korenet_fabric (Vaults + VaultBalances).

Vault IDs align with LiquidityPoolRegistry / kraken-vault-pairing.yaml / fiat50k runbook.
Safe to re-run (ON CONFLICT upsert). correlationId: SOV-HEAL-VAULT-DATA-20260521

Requires KORENET_PG_PASS or azure-postgresql-secret via kubectl (ensure-vault-data-plane.ps1).
"""
from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone

import psycopg2

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

CORRELATION_ID = "SOV-HEAL-VAULT-DATA-20260521"

DB_HOST = os.getenv("KORENET_PG_HOST", "korenetprog.postgres.database.azure.com")
DB_NAME = os.getenv("KORENET_PG_DB", "korenet_fabric")
DB_USER = os.getenv("KORENET_PG_USER")
DB_PASS = os.getenv("KORENET_PG_PASS", "")
DB_PORT = int(os.getenv("KORENET_PG_PORT", "5432"))

KRAKEN_VAULTS = [
    {
        "id": "KRAKEN-TREASURY-VAULT-20B",
        "name": "Kraken 20B USD Treasury Vault",
        "currency": "USD",
        "balance": 20_000_000_000.0,
        "type": 1,
        "owner": "kraken-treasury",
        "paired_wallets": [],
        "tags": [
            "KRAKEN-20B-USD-POOL",
            "liquidity_pool",
            "SOV-HEAL-VAULT-DATA-20260521",
        ],
    },
    {
        "id": "KRAKEN-CRYPTO-SOVEREIGN-VAULT",
        "name": "Kraken Crypto Sovereign Vault",
        "currency": "USD",
        "balance": 20_000_000_000.0,
        "type": 1,
        "owner": "kraken-crypto-sovereign",
        "paired_wallets": [],
        "tags": ["KYC_GRANT_PACK", "SOV-HEAL-VAULT-DATA-20260521"],
    },
    {
        "id": "VAULT-EXCH-20260202014758-9942DF5B",
        "name": "Kraken Exchange Vault",
        "currency": "USD",
        "balance": 500_000_000.0,
        "type": 1,
        "owner": "kraken-exchange",
        "paired_wallets": [
            "KRAKEN-INST-WALLET",
            "0x26411491ddec84ae663decafe922200129055480",
            "0x365a49ce18f1aea1e883c8b50695589211055787",
        ],
        "tags": ["KRAKEN-WALLET-VAULT-PAIRING-001", "SOV-HEAL-VAULT-DATA-20260521"],
    },
]


def seed(dry_run: bool = False) -> dict:
    if not DB_PASS and not dry_run:
        raise SystemExit("KORENET_PG_PASS not set")
    if not DB_USER and not dry_run:
        raise SystemExit("KORENET_PG_USER not set (W26 — no hardcoded fallback)")

    now = datetime.now(timezone.utc)
    results = {"correlationId": CORRELATION_ID, "vaults": [], "dry_run": dry_run}

    if dry_run:
        results["would_seed"] = [v["id"] for v in KRAKEN_VAULTS]
        return results

    conn = psycopg2.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        port=DB_PORT,
        sslmode="require",
    )
    conn.autocommit = True
    cur = conn.cursor()

    for v in KRAKEN_VAULTS:
        paired = "{" + ",".join(f'"{w}"' for w in v["paired_wallets"]) + "}"
        tags = "{" + ",".join(f'"{t}"' for t in v["tags"]) + "}"
        daily = v["balance"] * 0.1
        weekly = v["balance"] * 0.5
        per_tx = min(v["balance"] * 0.04, 100_000_000.0)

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
                %s, %s, %s, '',
                %s, 0, FALSE,
                2, '{}',
                %s, %s, %s,
                '', 'TIER_A',
                TRUE, TRUE, TRUE, 'Kraken / KoreNet Custody',
                %s::text[], %s, %s,
                FALSE, %s, %s,
                %s::text[], '{}'
            )
            ON CONFLICT ("Id") DO UPDATE SET
                "VaultName" = EXCLUDED."VaultName",
                "Balance" = EXCLUDED."Balance",
                "Currency" = EXCLUDED."Currency",
                "OwnerId" = EXCLUDED."OwnerId",
                "PairedWallets" = EXCLUDED."PairedWallets",
                "IntegrationTags" = EXCLUDED."IntegrationTags",
                "LastModified" = EXCLUDED."LastModified"
            """,
            (
                v["id"],
                v["owner"],
                v["balance"],
                v["type"],
                weekly,
                daily,
                per_tx,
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
            VALUES (%s, %s, %s, 0, %s)
            ON CONFLICT ("VaultId") DO UPDATE SET
                "AvailableBalance" = EXCLUDED."AvailableBalance",
                "Currency" = EXCLUDED."Currency",
                "UpdatedAt" = EXCLUDED."UpdatedAt"
            """,
            (v["id"], v["currency"], v["balance"], now),
        )

        cur.execute(
            'SELECT "Id", "Balance", "Currency" FROM "Vaults" WHERE "Id" = %s',
            (v["id"],),
        )
        row = cur.fetchone()
        results["vaults"].append(
            {
                "id": row[0],
                "balance": float(row[1]),
                "currency": row[2],
                "status": "upserted",
            }
        )
        logger.info("Upserted vault %s (%s %s)", v["id"], row[1], row[2])

    cur.close()
    conn.close()
    results["status"] = "complete"
    return results


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    if not dry and not DB_PASS:
        logger.error("Set KORENET_PG_PASS or run via ensure-vault-data-plane.ps1")
        sys.exit(1)
    out = seed(dry_run=dry)
    print(json.dumps(out, indent=2))
=======
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Seed Kraken vault data-plane rows into korenet_fabric (Vaults + VaultBalances).

Vault IDs align with LiquidityPoolRegistry / kraken-vault-pairing.yaml / fiat50k runbook.
Safe to re-run (ON CONFLICT upsert). correlationId: SOV-HEAL-VAULT-DATA-20260521

Requires KORENET_PG_PASS or azure-postgresql-secret via kubectl (ensure-vault-data-plane.ps1).
"""
from __future__ import annotations
# RETIRED (fail-closed): ungated vault/balance write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated vault/balance write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")

import json
import logging
import os
import sys
from datetime import datetime, timezone

import psycopg2

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

CORRELATION_ID = "SOV-HEAL-VAULT-DATA-20260521"

DB_HOST = os.getenv("KORENET_PG_HOST", "korenetprog.postgres.database.azure.com")
DB_NAME = os.getenv("KORENET_PG_DB", "korenet_fabric")
DB_USER = os.getenv("KORENET_PG_USER")
DB_PASS = os.getenv("KORENET_PG_PASS", "")
DB_PORT = int(os.getenv("KORENET_PG_PORT", "5432"))

KRAKEN_VAULTS = [
    {
        "id": "KRAKEN-TREASURY-VAULT-20B",
        "name": "Kraken 20B USD Treasury Vault",
        "currency": "USD",
        "balance": 20_000_000_000.0,
        "type": 1,
        "owner": "kraken-treasury",
        "paired_wallets": [],
        "tags": [
            "KRAKEN-20B-USD-POOL",
            "liquidity_pool",
            "SOV-HEAL-VAULT-DATA-20260521",
        ],
    },
    {
        "id": "KRAKEN-CRYPTO-SOVEREIGN-VAULT",
        "name": "Kraken Crypto Sovereign Vault",
        "currency": "USD",
        "balance": 20_000_000_000.0,
        "type": 1,
        "owner": "kraken-crypto-sovereign",
        "paired_wallets": [],
        "tags": ["KYC_GRANT_PACK", "SOV-HEAL-VAULT-DATA-20260521"],
    },
    {
        "id": "VAULT-EXCH-20260202014758-9942DF5B",
        "name": "Kraken Exchange Vault",
        "currency": "USD",
        "balance": 500_000_000.0,
        "type": 1,
        "owner": "kraken-exchange",
        "paired_wallets": [
            "KRAKEN-INST-WALLET",
            "0x26411491ddec84ae663decafe922200129055480",
            "0x365a49ce18f1aea1e883c8b50695589211055787",
        ],
        "tags": ["KRAKEN-WALLET-VAULT-PAIRING-001", "SOV-HEAL-VAULT-DATA-20260521"],
    },
]


def seed(dry_run: bool = False) -> dict:
    if not DB_PASS and not dry_run:
        raise SystemExit("KORENET_PG_PASS not set")
    if not DB_USER and not dry_run:
        raise SystemExit("KORENET_PG_USER not set (W26 — no hardcoded fallback)")

    now = datetime.now(timezone.utc)
    results = {"correlationId": CORRELATION_ID, "vaults": [], "dry_run": dry_run}

    if dry_run:
        results["would_seed"] = [v["id"] for v in KRAKEN_VAULTS]
        return results

    conn = psycopg2.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        port=DB_PORT,
        sslmode="require",
    )
    conn.autocommit = True
    cur = conn.cursor()

    for v in KRAKEN_VAULTS:
        paired = "{" + ",".join(f'"{w}"' for w in v["paired_wallets"]) + "}"
        tags = "{" + ",".join(f'"{t}"' for t in v["tags"]) + "}"
        daily = v["balance"] * 0.1
        weekly = v["balance"] * 0.5
        per_tx = min(v["balance"] * 0.04, 100_000_000.0)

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
                %s, %s, %s, '',
                %s, 0, FALSE,
                2, '{}',
                %s, %s, %s,
                '', 'TIER_A',
                TRUE, TRUE, TRUE, 'Kraken / KoreNet Custody',
                %s::text[], %s, %s,
                FALSE, %s, %s,
                %s::text[], '{}'
            )
            ON CONFLICT ("Id") DO UPDATE SET
                "VaultName" = EXCLUDED."VaultName",
                "Balance" = EXCLUDED."Balance",
                "Currency" = EXCLUDED."Currency",
                "OwnerId" = EXCLUDED."OwnerId",
                "PairedWallets" = EXCLUDED."PairedWallets",
                "IntegrationTags" = EXCLUDED."IntegrationTags",
                "LastModified" = EXCLUDED."LastModified"
            """,
            (
                v["id"],
                v["owner"],
                v["balance"],
                v["type"],
                weekly,
                daily,
                per_tx,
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
            VALUES (%s, %s, %s, 0, %s)
            ON CONFLICT ("VaultId") DO UPDATE SET
                "AvailableBalance" = EXCLUDED."AvailableBalance",
                "Currency" = EXCLUDED."Currency",
                "UpdatedAt" = EXCLUDED."UpdatedAt"
            """,
            (v["id"], v["currency"], v["balance"], now),
        )

        cur.execute(
            'SELECT "Id", "Balance", "Currency" FROM "Vaults" WHERE "Id" = %s',
            (v["id"],),
        )
        row = cur.fetchone()
        results["vaults"].append(
            {
                "id": row[0],
                "balance": float(row[1]),
                "currency": row[2],
                "status": "upserted",
            }
        )
        logger.info("Upserted vault %s (%s %s)", v["id"], row[1], row[2])

    cur.close()
    conn.close()
    results["status"] = "complete"
    return results


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    if not dry and not DB_PASS:
        logger.error("Set KORENET_PG_PASS or run via ensure-vault-data-plane.ps1")
        sys.exit(1)
    out = seed(dry_run=dry)
    print(json.dumps(out, indent=2))
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
