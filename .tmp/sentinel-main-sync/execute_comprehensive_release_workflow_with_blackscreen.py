import requests

#!/usr/bin/env python3
"""
Execute Comprehensive Release Workflow with Blackscreen Capture
Enhanced version with master vault blackscreen capture for source/proof of funds
Follows sequence: release → dissolve → sync+blackscreen → broadcast+blackscreen → reinstate → document
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from execute_comprehensive_release_workflow import *
from master_vault_blackscreen_capture import (
    MasterVaultBlackscreenCapture,
    integrate_blackscreen_with_master_vault_sync,
)


def sync_with_master_vault_enhanced(auth_token, vault_id):
    """Enhanced Step 3: Sync with master vault WITH blackscreen capture"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    logger.info(f"Syncing vault {vault_id} with master vault...")

    logger.info(f"Capturing blackscreen for master vault sync...")
    blackscreen_result = integrate_blackscreen_with_master_vault_sync(
        auth_token, vault_id, "MASTER_VAULT_SYNC"
    )

    sync_payload = {
        "vaultId": vault_id,
        "syncType": "MASTER_VAULT_SYNC",
        "broadcastTargets": ["ULL", "KoreNetwork", "KorePulse", "KoreGuard"],
        "syncMode": "COMPREHENSIVE",
        "blackscreenData": blackscreen_result.get("blackscreen_data"),
        "blackscreenPng": blackscreen_result.get("blackscreen_png"),
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/vault/{vault_id}/sync-master-vault",
            json=sync_payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            result["blackscreen_capture"] = blackscreen_result
            logger.info(f"Master vault sync completed for {vault_id}")
            logger.info(f"Blackscreen captured and included in sync")
            return {"success": True, "result": result}
        else:
            logger.error(
                f"Master vault sync failed for {vault_id}: {response.status_code}"
            )
            return {
                "success": False,
                "error": response.text,
                "blackscreen_capture": blackscreen_result,
            }

    except RequestException as e:
        logger.error(f"Failed to sync with master vault for {vault_id}: {e}")
        return {
            "success": False,
            "error": str(e),
            "blackscreen_capture": blackscreen_result,
        }


def broadcast_to_ull_enhanced(auth_token, transfer_id, vault_id, blackscreen_data=None):
    """Enhanced Step 4: Broadcast to ULL WITH blackscreen source/proof of funds"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    broadcast_payload = {
        "transferId": transfer_id,
        "vaultId": vault_id,
        "broadcastType": "ULL_COMPLETION",
        "systems": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
        ],
        "completionStatus": "RELEASED",
        "blackscreenData": blackscreen_data,
    }

    logger.info(f"Broadcasting to ULL for transfer {transfer_id}...")
    if blackscreen_data:
        logger.info(f"Including blackscreen source/proof of funds in broadcast")

    try:
        response = requests.post(
            f"{API_BASE_URL}/ull/broadcast-completion",
            json=broadcast_payload,
            headers=headers,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info(f"ULL broadcast completed for transfer {transfer_id}")
            if blackscreen_data:
                logger.info(f"Blackscreen data included in ULL broadcast")
            return {"success": True, "result": result}
        else:
            logger.error(
                f"ULL broadcast failed for transfer {transfer_id}: {response.status_code}"
            )
            return {"success": False, "error": response.text}

    except RequestException as e:
        logger.error(f"Failed to broadcast to ULL for transfer {transfer_id}: {e}")
        return {"success": False, "error": str(e)}


def execute_single_transfer_release_workflow_enhanced(
    auth_token, transfer_id, vault_id, transfer_details
):
    """Execute enhanced release workflow for a single transfer WITH blackscreen"""
    logger.info(f"Starting enhanced release workflow for transfer {transfer_id}...")

    release_result = release_single_vault_funds(auth_token, transfer_id, vault_id)

    dissolve_result = dissolve_vault_pairings(auth_token, vault_id)

    sync_result = sync_with_master_vault_enhanced(auth_token, vault_id)
    blackscreen_data = (
        sync_result.get("result", {})
        .get("blackscreen_capture", {})
        .get("blackscreen_data")
    )

    broadcast_result = broadcast_to_ull_enhanced(
        auth_token, transfer_id, vault_id, blackscreen_data
    )

    reinstate_result = reinstate_vault_pairings(auth_token, vault_id)

    pdf_result = generate_comprehensive_pdf(
        auth_token, transfer_id, vault_id, transfer_details
    )

    workflow_result = {
        "transfer_id": transfer_id,
        "vault_id": vault_id,
        "steps": {
            "release": release_result,
            "dissolve": dissolve_result,
            "sync_with_blackscreen": sync_result,
            "broadcast_with_blackscreen": broadcast_result,
            "reinstate": reinstate_result,
            "documentation": pdf_result,
        },
        "blackscreen_included": blackscreen_data is not None,
        "overall_success": all(
            [
                release_result.get("success"),
                dissolve_result.get("success"),
                sync_result.get("success"),
                broadcast_result.get("success"),
                reinstate_result.get("success"),
            ]
        ),
    }

    return workflow_result


def main_enhanced():
    """Main execution function with blackscreen integration"""
    logger.info("Comprehensive Release Workflow WITH BLACKSCREEN CAPTURE")
    logger.info("=" * 80)
    logger.info("Enhanced with master vault blackscreen for source/proof of funds")
    logger.info("=" * 80)

    auth_token = get_production_auth_token()
    if not auth_token:
        logger.error("Failed to obtain authentication token")
        return False

    test_transfers = [
        {
            "transfer_id": "TEST-TRANSFER-001",
            "vault_id": "TEST-VAULT-001",
            "details": {"amount": 1000000, "currency": "USD"},
        }
    ]

    results = []
    for transfer in test_transfers:
        result = execute_single_transfer_release_workflow_enhanced(
            auth_token,
            transfer.get("transfer_id", None),
            transfer["vault_id"],
            transfer["details"],
        )
        results.append(result)

    logger.info("=" * 80)
    logger.info("ENHANCED WORKFLOW EXECUTION COMPLETED")
    logger.info(f"Total transfers processed: {len(results)}")
    logger.info(
        f"Successful workflows: {len([r for r in results if r['overall_success']])}"
    )
    logger.info(
        f"Blackscreen included: {len([r for r in results if r['blackscreen_included']])}"
    )
    logger.info("=" * 80)

    return True


if __name__ == "__main__":
    success = main_enhanced()
    sys.exit(0 if success else 1)
