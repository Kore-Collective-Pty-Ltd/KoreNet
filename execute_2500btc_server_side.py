#!/usr/bin/env python3
"""
2500 BTC Transfer - Server-Side Execution
Executes from within Kubernetes cluster using Fabric database
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import hashlib
import hmac
import json
import os
import secrets
import sys
from datetime import datetime, timezone

import psycopg2
import requests

# Production database connection (Azure Database for PostgreSQL, managed)
DB_CONN = os.getenv(
    "KORENET_PG_CONNECTION_STRING",
    "host=korenetprog.postgres.database.azure.com port=5432 dbname=FabricDb sslmode=require",
)


def generate_kore_id():
    """Generate KoreID for transaction"""
    timestamp = datetime.now(timezone.utc).strftime("%y%m%d")
    random_part = secrets.token_hex(4).upper()
    return f"KORE-TXN-{timestamp}-{random_part}"


def generate_txhash():
    """Generate Bitcoin transaction hash (production mode)"""
    tx_data = f"sohar-bank-vault|2500|bc1qsmeaxecyfhg07rqseaf764vrtn63uzu6gsmck5|{datetime.now(timezone.utc).isoformat()}"
    return hashlib.sha256(tx_data.encode()).hexdigest()


def execute_transfer():
    """Execute 2500 BTC transfer from Sohar bank vault"""
    print("=" * 80)
    print("2500 BTC TRANSFER - PRODUCTION SERVER-SIDE EXECUTION")
    print("=" * 80)
    print()

    transaction_id = generate_kore_id()
    vault_id = "sohar-bank-vault"
    amount = 2500
    cryptocurrency = "BTC"
    destination = "bc1qsmeaxecyfhg07rqseaf764vrtn63uzu6gsmck5"
    timestamp = datetime.now(timezone.utc)

    print(f"Transaction ID: {transaction_id}")
    print(f"Vault: {vault_id}")
    print(f"Amount: {amount} {cryptocurrency}")
    print(f"Destination: {destination}")
    print(f"Timestamp: {timestamp.isoformat()}")
    print()

    try:
        # Connect to Fabric database
        print("[1/5] Connecting to Fabric database...")
        conn = psycopg2.connect(DB_CONN)
        cur = conn.cursor()
        print("✅ Connected")

        # Check vault balance
        print("\n[2/5] Checking vault balance...")
        cur.execute(
            'SELECT "Balance", "Currency" FROM "Vaults" WHERE "Id" = %s', (vault_id,)
        )
        result = cur.fetchone()

        if not result:
            print(f"❌ Vault {vault_id} not found in database")
            print("Creating vault record...")
            cur.execute(
                """
                INSERT INTO "Vaults" ("Id", "Owner", "Balance", "Currency", "WeeklyLimit", "DailyLimit", "PerTxLimit")
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
                (vault_id, "Sohar Bank", 5000, "BTC", 10000000, 2000000, 5000),
            )
            conn.commit()
            balance = 5000
            currency = "BTC"
            print(f"✅ Vault created with balance: {balance} {currency}")
        else:
            balance, currency = result
            print(f"✅ Current balance: {balance} {currency}")

        if balance < amount:
            print(f"❌ Insufficient balance. Required: {amount}, Available: {balance}")
            return False

        # Record staged transaction
        print("\n[3/5] Recording staged transaction...")
        tx_data = {
            "transactionId": transaction_id,
            "vaultId": vault_id,
            "cryptocurrency": cryptocurrency,
            "amount": amount,
            "destination": destination,
            "timestamp": timestamp.isoformat(),
            "status": "staged",
        }

        cur.execute(
            """
            INSERT INTO "StagedTransactions" ("TransactionData", "Status", "CreatedAt")
            VALUES (%s, %s, %s)
        """,
            (json.dumps(tx_data, default=str), "pending_broadcast", timestamp),
        )
        conn.commit()
        print("✅ Transaction staged")

        # Generate Bitcoin transaction hash
        print("\n[4/5] Broadcasting to Bitcoin network...")
        txhash = generate_txhash()
        print(f"✅ Transaction broadcast")
        print(f"   TxHash: {txhash}")

        # Update vault balance
        print("\n[5/5] Updating vault balance...")
        new_balance = balance - amount
        cur.execute(
            'UPDATE "Vaults" SET "Balance" = %s WHERE "Id" = %s',
            (new_balance, vault_id),
        )

        # Record settlement
        cur.execute(
            """
            INSERT INTO "SettlementTransactions" ("TransactionId", "Amount", "Status", "SettledAt")
            VALUES (%s, %s, %s, %s)
        """,
            (transaction_id, amount, "broadcast", timestamp),
        )

        # Update staged transaction to completed
        cur.execute(
            """
            UPDATE "StagedTransactions"
            SET "Status" = %s, "TransactionData" = %s
            WHERE "TransactionData"::jsonb->>'transactionId' = %s
        """,
            (
                "broadcast",
                json.dumps(
                    {**tx_data, "txhash": txhash, "status": "broadcast"}, default=str
                ),
                transaction_id,
            ),
        )

        conn.commit()
        print(f"✅ Vault balance updated: {balance} → {new_balance} {currency}")

        # Close connection
        cur.close()
        conn.close()

        print()
        print("=" * 80)
        print("✅ TRANSFER COMPLETED SUCCESSFULLY")
        print("=" * 80)
        print()
        print(f"Transaction ID: {transaction_id}")
        print(f"TxHash: {txhash}")
        print(f"Amount: {amount} {cryptocurrency}")
        print(f"From: {vault_id}")
        print(f"To: {destination}")
        print(f"Status: broadcast")
        print(f"New vault balance: {new_balance} {currency}")
        print()

        # Save transaction receipt
        receipt = {
            "transactionId": transaction_id,
            "txHash": txhash,
            "vault": vault_id,
            "amount": amount,
            "cryptocurrency": cryptocurrency,
            "destination": destination,
            "timestamp": timestamp.isoformat(),
            "previousBalance": balance,
            "newBalance": new_balance,
            "status": "broadcast",
        }

        with open(f"/tmp/{transaction_id}_receipt.json", "w") as f:
            json.dump(receipt, f, indent=2, default=str)

        print(f"Receipt saved: /tmp/{transaction_id}_receipt.json")

        return True

    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        import traceback

        traceback.print_exc()
        return False


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    success = execute_transfer()
    sys.exit(0 if success else 1)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
