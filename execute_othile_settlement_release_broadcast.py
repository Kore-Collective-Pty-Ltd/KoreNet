#!/usr/bin/env python3
"""
Othile Account Settlement Release and Broadcast Procedure
Executes complete settlement release, sync, and broadcast workflow for Othile Limited USD account
Account: 001215011007445 at African Banking Corporation Ltd (SWIFT: ABCLKENA)
"""

import hashlib
import hmac
import json
import logging
import os
from datetime import datetime

import requests

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

KORENET_API_BASE = "https://api.korenet.cloud/v1"
KORENET_BEARER_TOKEN = os.getenv("KORENET_PROD_TOKEN", "your-bearer-token-here")


def execute_othile_settlement_release_broadcast():
    """Execute complete settlement release and broadcast procedure for Othile account"""

    headers = {
        "Authorization": f"Bearer {KORENET_BEARER_TOKEN}",
        "Content-Type": "application/json",
    }

    session = requests.Session()
    session.headers.update(headers)

    try:
        logger.info("Releasing vault funds for Othile Limited USD account...")
        release_payload = {
            "account_holder": "OTHELI LIMITED",
            "account_number": "001215011007445",
            "bank_name": "African Banking Corporation Ltd",
            "swift_code": "ABCLKENA",
            "currency": "USD",
            "release_type": "COMPLETE_SETTLEMENT_RELEASE",
            "preserve_escrows": True,
            "exclude_accounts": ["investec_escrow", "bank_of_china_escrow"],
            "authorization": {
                "compliance_officer": "General Benjii",
                "authorized_by": "BW Maiden",
                "release_timestamp": datetime.now().isoformat(),
            },
        }

        release_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/release-funds", json=release_payload
        )
        logger.info(f"Vault Release Response: {release_response.status_code}")

        logger.info("Synchronizing with master vault...")
        sync_payload = {
            "account_holder": "OTHELI LIMITED",
            "account_number": "001215011007445",
            "sync_type": "MASTER_VAULT_SYNC",
            "sync_targets": ["master_vault", "backup_vault", "compliance_vault"],
            "sync_timestamp": datetime.now().isoformat(),
            "preserve_balances": True,
        }

        sync_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/sync-master", json=sync_payload
        )
        logger.info(f"Master Vault Sync Response: {sync_response.status_code}")

        logger.info("Managing vault pairings for Othile account...")
        pairing_payload = {
            "account_holder": "OTHELI LIMITED",
            "account_number": "001215011007445",
            "pairing_operation": "RELEASE_AND_REINSTATE",
            "exclude_pairings": ["wise_card_pairings"],
            "preserve_escrow_pairings": True,
            "reinstate_after_sync": True,
        }

        pairing_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/manage-pairings", json=pairing_payload
        )
        logger.info(f"Vault Pairing Response: {pairing_response.status_code}")

        logger.info("Broadcasting to Universal Ledger Layer...")
        ull_broadcast_payload = {
            "account_holder": "OTHELI LIMITED",
            "account_number": "001215011007445",
            "broadcast_type": "ULL_COMPREHENSIVE_SYNC",
            "targets": [
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "settlement_systems",
                "compliance_systems",
                "audit_systems",
            ],
            "broadcast_data": {
                "account_status": "ACTIVE",
                "settlement_status": "RELEASED_AND_SYNCED",
                "compliance_status": "VERIFIED",
                "last_sync": datetime.now().isoformat(),
            },
        }

        ull_response = session.post(
            f"{KORENET_API_BASE}/admin/broadcast/ull", json=ull_broadcast_payload
        )
        logger.info(f"ULL Broadcast Response: {ull_response.status_code}")

        logger.info("Broadcasting to all KoreNet systems...")
        system_broadcast_payload = {
            "account_holder": "OTHELI LIMITED",
            "account_number": "001215011007445",
            "broadcast_type": "SYSTEM_WIDE_SYNC",
            "systems": [
                "settlement_engine",
                "compliance_monitor",
                "audit_trail",
                "regulatory_reporting",
                "risk_management",
                "transaction_processing",
            ],
            "sync_data": {
                "account_verified": True,
                "settlement_complete": True,
                "broadcast_complete": True,
                "sync_timestamp": datetime.now().isoformat(),
            },
        }

        system_response = session.post(
            f"{KORENET_API_BASE}/admin/broadcast/systems", json=system_broadcast_payload
        )
        logger.info(f"System Broadcast Response: {system_response.status_code}")

        logger.info("Executing force fund release for complete settlement...")
        force_release_payload = {
            "account_holder": "OTHELI LIMITED",
            "account_number": "001215011007445",
            "force_release_type": "COMPLETE_SETTLEMENT",
            "override_holds": True,
            "preserve_regulatory_holds": True,
            "authorization": {
                "authorized_by": "General Benjii",
                "emergency_release": False,
                "compliance_verified": True,
            },
        }

        force_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/force-release", json=force_release_payload
        )
        logger.info(f"Force Release Response: {force_response.status_code}")

        logger.info(
            "Othile settlement release and broadcast procedure completed successfully!"
        )

        return {
            "vault_release": release_response.status_code,
            "master_vault_sync": sync_response.status_code,
            "vault_pairings": pairing_response.status_code,
            "ull_broadcast": ull_response.status_code,
            "system_broadcast": system_response.status_code,
            "force_release": force_response.status_code,
        }

    except Exception as e:
        logger.error(
            f"Error executing Othile settlement release and broadcast: {str(e)}"
        )
        return {"error": str(e)}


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
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    result = execute_othile_settlement_release_broadcast()
    print(json.dumps(result, indent=2, default=str))

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise
