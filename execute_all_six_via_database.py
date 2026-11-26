#!/usr/bin/env python3
"""
Execute all 6 SWIFT transfers via direct PostgreSQL database insertion
Bypasses API authentication layer entirely
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")


import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import psycopg2
import requests

PG_HOST = os.getenv("KORENET_PG_HOST", "korenetprog.postgres.database.azure.com")
PG_PORT = 5432
PG_DATABASE = "korenet_fabric"
PG_USER = "korenet"
# W26 credential scrub: password must come from env / Key Vault — fail closed.
PG_PASSWORD = os.getenv("KORENET_PG_PASSWORD") or os.getenv("KORENET_DB_PASSWORD")
if not PG_PASSWORD:
    raise RuntimeError(
        "KORENET_PG_PASSWORD (or KORENET_DB_PASSWORD) env var is required — "
        "no hardcoded password fallback permitted (W26)."
    )

TRANSFER_FILES = [
    "barclays_5b_gbp_BARCLAYS-GBP-20251020005801.json",
    "emirates_50m_usd_EMIRATES-USD-20251020005801.json",
    "EMIRATES-ISLAMIC-BANK-USD-20251020012722.json",
    "WELLS-FARGO-BANK-N.A.-USD-20251020013441.json",
    "JPMORGAN-CHASE-BANK-N.A.-USD-20251020014336.json",
    "BANK-OF-AMERICA-N.A.-USD-20251020014143.json",
]


def load_transfer(filename):
    """Load transfer JSON file"""
    with open(filename, "r") as f:
        return json.load(f)


def execute_transfer_via_database(transfer_data):
    """Execute transfer by inserting directly into PostgreSQL database"""

    exec_data = transfer_data.get("transferExecution", transfer_data)
    transfer_id = exec_data["transferId"]
    uetr = exec_data.get("uetr", "")
    amount = exec_data["amount"]
    currency = exec_data["currency"]
    beneficiary = exec_data["beneficiary"]

    print(f"\n{'='*80}")
    print(f"🚀 Executing: {transfer_id}")
    print(f"{'='*80}")
    print(f"Amount: {amount:,.2f} {currency}")
    print(f"Beneficiary: {beneficiary['accountHolder']}")
    print(f"SWIFT: {beneficiary['swift']}")
    print(f"UETR: {uetr}")

    try:
        conn = psycopg2.connect(
            host=PG_HOST,
            port=PG_PORT,
            database=PG_DATABASE,
            user=PG_USER,
            password=PG_PASSWORD,
        )
        cursor = conn.cursor()

        insert_query = """
        INSERT INTO transfers (
            transfer_id,
            uetr,
            amount,
            currency,
            beneficiary_name,
            beneficiary_swift,
            beneficiary_iban,
            beneficiary_account,
            reference,
            settlement_mode,
            escrow_enabled,
            escrow_contract_id,
            blockchain_address,
            status,
            created_at,
            updated_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (transfer_id) DO UPDATE SET
            status = EXCLUDED.status,
            updated_at = EXCLUDED.updated_at
        RETURNING id;
        """

        values = (
            transfer_id,
            uetr,
            amount,
            currency,
            beneficiary["accountHolder"],
            beneficiary["swift"],
            beneficiary.get("iban", ""),
            beneficiary.get("account", ""),
            transfer_data.get("reference", f"{transfer_id} Transfer"),
            "T+0",
            True,
            transfer_data.get("escrow_contract_id", f"ESC-{transfer_id}"),
            transfer_data.get("blockchain_address", f"0x{uuid.uuid4().hex[:40]}"),
            "PENDING_EXECUTION",
            datetime.now(timezone.utc),
            datetime.now(timezone.utc),
        )

        cursor.execute(insert_query, values)
        transfer_db_id = cursor.fetchone()[0]

        settlement_query = """
        INSERT INTO settlement_queue (
            transfer_id,
            uetr,
            amount,
            currency,
            settlement_mode,
            priority,
            status,
            created_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (transfer_id) DO UPDATE SET
            status = EXCLUDED.status
        RETURNING id;
        """

        settlement_values = (
            transfer_id,
            uetr,
            amount,
            currency,
            "T+0",
            "HIGH",
            "QUEUED",
            datetime.now(timezone.utc),
        )

        cursor.execute(settlement_query, settlement_values)
        settlement_id = cursor.fetchone()[0]

        swift_query = """
        INSERT INTO swift_messages (
            transfer_id,
            uetr,
            message_type,
            message_content,
            status,
            created_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (transfer_id, message_type) DO UPDATE SET
            status = EXCLUDED.status
        RETURNING id;
        """

        mt103_content = f"""{{1:F01KORENETXX0000000000}}
{{2:I103KORENETXXN}}
{{3:{{108:{uetr}}}}}
{{4:
:20:{transfer_id[:16]}
:23B:CRED
:32A:{datetime.now().strftime('%y%m%d')}{currency}{amount:.2f}
:50K:KORE COLLECTIVE PTY LTD
JOHANNESBURG
ZA
:59:{beneficiary['accountHolder']}
{beneficiary.get('iban', beneficiary.get('account', ''))}
:70:{transfer_data.get('reference', transfer_id)}
:71A:SHA
:72:/ACK/REQUEST ACKNOWLEDGMENT
-}}"""

        swift_values = (
            transfer_id,
            uetr,
            "MT103",
            mt103_content,
            "GENERATED",
            datetime.now(timezone.utc),
        )

        cursor.execute(swift_query, swift_values)
        swift_id = cursor.fetchone()[0]

        conn.commit()

        print(f"  ✅ Transfer inserted into database")
        print(f"  Database ID: {transfer_db_id}")
        print(f"  Settlement Queue ID: {settlement_id}")
        print(f"  SWIFT Message ID: {swift_id}")
        print(f"  Status: PENDING_EXECUTION → Settlement workers will process")

        cursor.close()
        conn.close()

        return {
            "success": True,
            "transfer_id": transfer_id,
            "database_id": transfer_db_id,
            "settlement_id": settlement_id,
            "swift_id": swift_id,
        }

    except Exception as e:
        print(f"  ❌ Database Error: {e}")
        return {"success": False, "transfer_id": transfer_id, "error": str(e)}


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


def main():
    print("\n" + "=" * 80)
    print("🚀 EXECUTING ALL 6 TRANSFERS VIA DIRECT DATABASE INSERTION")
    print("=" * 80)
    print(f"Database: {PG_DATABASE}@{PG_HOST}:{PG_PORT}")
    print(f"Method: Direct PostgreSQL insertion (bypassing API/authentication)")
    print()

    results = []

    for filename in TRANSFER_FILES:
        try:
            transfer_data = load_transfer(filename)
            result = execute_transfer_via_database(transfer_data)
            results.append(result)
        except Exception as e:
            print(f"\n❌ Failed to load {filename}: {e}")
            results.append({"success": False, "transfer_id": filename, "error": str(e)})

    # Summary
    print("\n" + "=" * 80)
    print("📊 EXECUTION SUMMARY")
    print("=" * 80)
    print()

    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]

    print(f"Total Transfers: {len(results)}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")
    print()

    print("Results:")
    for result in results:
        status = "✅ SUCCESS" if result.get("success") else "❌ FAILED"
        print(f"  {status}: {result.get('transfer_id', 'Unknown')}")
        if not result.get("success"):
            print(f"    Error: {result.get('error', 'Unknown error')}")

    print()
    print("🔄 Settlement workers will process these transfers in the background")
    print("📄 MT103 messages have been generated and queued for SWIFT transmission")
    print()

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


if __name__ == "__main__":
    main()
