#!/usr/bin/env python3
"""
Sync ledgers after vault fund release workflow repair
"""

import requests
import os
import json
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def sync_ledgers_after_repair():
    """Sync all relevant ledgers after repair operations"""
    logger.info("🔄 Starting ledger synchronization after repair...")
    
    headers = {
        'Authorization': f'Bearer {os.getenv("KORENET_PROD_TOKEN")}',
        'Content-Type': 'application/json',
        'X-KoreNet-Client': 'ledger-sync/v1.0'
    }
    
    sync_results = {
        "sync_timestamp": datetime.now().isoformat(),
        "results": []
    }
    
    logger.info("📋 Syncing master vault ledgers using distributed-ledger-sync...")
    try:
        response = requests.post(
            'https://api.korenet.cloud/api/koretunnel/distributed-ledger-sync', 
            headers=headers, 
            json={
                'Nodes': ['master-vault-node-1', 'master-vault-node-2', 'master-vault-node-3'],
                'SyncType': 'master_vault', 
                'TargetBlockHeight': 1000000
            },
            timeout=60
        )
        logger.info(f'Master vault ledger sync: {response.status_code}')
        if response.status_code == 200:
            result = response.json()
            logger.info(f'✅ Master vault ledgers synced: {result}')
            sync_results["results"].append({
                "vault_type": "master_vault",
                "status": "success",
                "response": result
            })
        else:
            logger.error(f'❌ Master vault sync failed: {response.text}')
            sync_results["results"].append({
                "vault_type": "master_vault",
                "status": "failed",
                "error": response.text
            })
    except Exception as e:
        logger.error(f'❌ Master vault sync error: {str(e)}')
        sync_results["results"].append({
            "vault_type": "master_vault",
            "status": "error",
            "error": str(e)
        })
    
    logger.info("📋 Syncing HSBC HK vault ledgers using distributed-ledger-sync...")
    try:
        response = requests.post(
            'https://api.korenet.cloud/api/koretunnel/distributed-ledger-sync',
            headers=headers,
            json={
                'Nodes': ['hsbc-hk-node-1', 'hsbc-hk-node-2'],
                'SyncType': 'hsbc_hk_vault',
                'TargetBlockHeight': 1000000
            },
            timeout=60
        )
        logger.info(f'HSBC HK vault ledger sync: {response.status_code}')
        if response.status_code == 200:
            result = response.json()
            logger.info(f'✅ HSBC HK vault ledgers synced: {result}')
            sync_results["results"].append({
                "vault_type": "hsbc_hk",
                "status": "success",
                "response": result
            })
        else:
            logger.error(f'❌ HSBC HK vault sync failed: {response.text}')
            sync_results["results"].append({
                "vault_type": "hsbc_hk",
                "status": "failed",
                "error": response.text
            })
    except Exception as e:
        logger.error(f'❌ HSBC HK vault sync error: {str(e)}')
        sync_results["results"].append({
            "vault_type": "hsbc_hk",
            "status": "error",
            "error": str(e)
        })
    
    logger.info("📋 Syncing Investec nostro ledgers using sync-capitec-vault-with-bank...")
    try:
        response = requests.post(
            'https://api.korenet.cloud/api/transfer/sync-capitec-vault-with-bank',
            headers=headers,
            json={
                'signers': ['General Benjii', 'BW Maiden'],
                'threshold': 2,
                'vault_type': 'investec_nostro',
                'account_holder': 'marjorie_bingham',
                'enable_force_credit': True,
                'auto_approval': True
            },
            timeout=60
        )
        logger.info(f'Investec nostro ledger sync: {response.status_code}')
        if response.status_code == 200:
            result = response.json()
            logger.info(f'✅ Investec nostro ledgers synced: {result}')
            sync_results["results"].append({
                "vault_type": "investec_nostro",
                "status": "success",
                "response": result
            })
        else:
            logger.error(f'❌ Investec nostro sync failed: {response.text}')
            sync_results["results"].append({
                "vault_type": "investec_nostro",
                "status": "failed",
                "error": response.text
            })
    except Exception as e:
        logger.error(f'❌ Investec nostro sync error: {str(e)}')
        sync_results["results"].append({
            "vault_type": "investec_nostro",
            "status": "error",
            "error": str(e)
        })
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    results_file = f"ledger_sync_results_{timestamp}.json"
    with open(results_file, 'w') as f:
        json.dump(sync_results, f, indent=2)
    
    logger.info('🔄 Ledger synchronization completed')
    logger.info(f'📄 Results saved to: {results_file}')
    
    successful_syncs = len([r for r in sync_results["results"] if r["status"] == "success"])
    total_syncs = len(sync_results["results"])
    logger.info(f'📊 Summary: {successful_syncs}/{total_syncs} ledger syncs successful')
    
    return results_file, sync_results

if __name__ == "__main__":
    sync_ledgers_after_repair()
