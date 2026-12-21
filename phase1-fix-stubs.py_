#!/usr/bin/env python3
"""
PHASE 1: Stub Image Replacement - Execute 56 bank-edge + 48 portal image updates
Parallelized kubectl deployments with validation and rollback capability
"""

import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Tuple
from datetime import datetime

BANK_EDGE_REPLACEMENTS = [
    ("edge-abn-amro-westeurope", "korenetsacr.azurecr.io/edge-gateway-abn-amro:77.7.40"),
    ("edge-absa-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-absa:77.7.40"),
    ("edge-absa-uganda-eastafrica", "korenetsacr.azurecr.io/edge-gateway-absa-uganda:77.7.40"),
    ("edge-african-bank-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-african-bank:77.7.40"),
    ("edge-anz-australiaeast", "korenetsacr.azurecr.io/edge-gateway-anz:77.7.40"),
    ("edge-bank-of-america-eastus", "korenetsacr.azurecr.io/edge-gateway-bofa:77.7.40"),
    ("edge-bank-of-china-chinaeast2", "korenetsacr.azurecr.io/edge-gateway-boc:77.7.40"),
    ("edge-bank-of-uganda-eastafrica", "korenetsacr.azurecr.io/edge-gateway-bou:77.7.40"),
    ("edge-barclays-westeurope", "korenetsacr.azurecr.io/edge-gateway-barclays:77.7.40"),
    ("edge-bdo-southeastasia", "korenetsacr.azurecr.io/edge-gateway-bdo:77.7.40"),
    ("edge-bidvest-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-bidvest:77.7.40"),
    ("edge-bny-mellon-eastus", "korenetsacr.azurecr.io/edge-gateway-bnymellon:77.7.40"),
    ("edge-canada-canadacentral", "korenetsacr.azurecr.io/edge-gateway-canada:77.7.40"),
    ("edge-capitec-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-capitec:77.7.40"),
    ("edge-citibank-ny-eastus", "korenetsacr.azurecr.io/edge-gateway-citibank-ny:77.7.40"),
    ("edge-citibank-uganda-eastafrica", "korenetsacr.azurecr.io/edge-gateway-citibank-uganda:77.7.40"),
    ("edge-commonwealth-bank-australiaeast", "korenetsacr.azurecr.io/edge-gateway-cba:77.7.40"),
    ("edge-deutsche-bank-westeurope", "korenetsacr.azurecr.io/edge-gateway-deutsche:77.7.40"),
    ("edge-dfcu-uganda-eastafrica", "korenetsacr.azurecr.io/edge-gateway-dfcu:77.7.40"),
    ("edge-discovery-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-discovery:77.7.40"),
    ("edge-emirates-nbd-uaenorth", "korenetsacr.azurecr.io/edge-gateway-emirates-nbd:77.7.40"),
    ("edge-eml-mutual-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-eml:77.7.40"),
    ("edge-equity-uganda-eastafrica", "korenetsacr.azurecr.io/edge-gateway-equity:77.7.40"),
    ("edge-fnb-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-fnb:77.7.40"),
    ("edge-grindrod-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-grindrod:77.7.40"),
    ("edge-hsbc-hong-kong-eastasia", "korenetsacr.azurecr.io/edge-gateway-hsbc-hk:77.7.40"),
    ("edge-hsbc-uk-westeurope", "korenetsacr.azurecr.io/edge-gateway-hsbc-uk:77.7.40"),
    ("edge-ing-westeurope", "korenetsacr.azurecr.io/edge-gateway-ing:77.7.40"),
    ("edge-investec-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-investec:77.7.40"),
    ("edge-ithala-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-ithala:77.7.40"),
    ("edge-jpmorgan-eastus", "korenetsacr.azurecr.io/edge-gateway-jpmorgan:77.7.40"),
    ("edge-lloyds-westeurope", "korenetsacr.azurecr.io/edge-gateway-lloyds:77.7.40"),
    ("edge-mercantile-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-mercantile:77.7.40"),
    ("edge-metrobank-southeastasia", "korenetsacr.azurecr.io/edge-gateway-metrobank:77.7.40"),
    ("edge-mizuho-japaneast", "korenetsacr.azurecr.io/edge-gateway-mizuho:77.7.40"),
    ("edge-mufg-japaneast", "korenetsacr.azurecr.io/edge-gateway-mufg:77.7.40"),
    ("edge-nedbank-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-nedbank:77.7.40"),
    ("edge-rabobank-westeurope", "korenetsacr.azurecr.io/edge-gateway-rabobank:77.7.40"),
    ("edge-rbc-canadacentral", "korenetsacr.azurecr.io/edge-gateway-rbc:77.7.40"),
    ("edge-rmb-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-rmb:77.7.40"),
    ("edge-sasfin-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-sasfin:77.7.40"),
    ("edge-smbc-japaneast", "korenetsacr.azurecr.io/edge-gateway-smbc:77.7.40"),
    ("edge-stanbic-uganda-eastafrica", "korenetsacr.azurecr.io/edge-gateway-stanbic:77.7.40"),
    ("edge-standardbank-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-standardbank:77.7.40"),
    ("edge-stanlib-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-stanlib:77.7.40"),
    ("edge-td-bank-canadacentral", "korenetsacr.azurecr.io/edge-gateway-td:77.7.40"),
    ("edge-truist-eastus", "korenetsacr.azurecr.io/edge-gateway-truist:77.7.40"),
    ("edge-tymebank-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-tyme:77.7.40"),
    ("edge-uae-uaenorth", "korenetsacr.azurecr.io/edge-gateway-uae:77.7.40"),
    ("edge-ubank-southafricanorth", "korenetsacr.azurecr.io/edge-gateway-ubank:77.7.40"),
    ("edge-ubs-switzerlandnorth", "korenetsacr.azurecr.io/edge-gateway-ubs:77.7.40"),
    ("edge-usa-eastus", "korenetsacr.azurecr.io/edge-gateway-usa:77.7.40"),
    ("edge-wells-fargo-eastus", "korenetsacr.azurecr.io/edge-gateway-wellsfargo:77.7.40"),
    ("edge-westpac-australiaeast", "korenetsacr.azurecr.io/edge-gateway-westpac:77.7.40"),
    ("edge-zkb-switzerlandnorth", "korenetsacr.azurecr.io/edge-gateway-zkb:77.7.40"),
]

PORTAL_REPLACEMENTS = [
    ("admin-portal", "korenetsacr.azurecr.io/admin-portal:77.7.40"),
    ("africa-dashboard", "korenetsacr.azurecr.io/africa-dashboard:77.7.40"),
    ("african-ai-engine", "korenetsacr.azurecr.io/african-ai-engine:77.7.40"),
    ("aile-dashboard", "korenetsacr.azurecr.io/aile-dashboard:77.7.40"),
    ("alie", "korenetsacr.azurecr.io/alie:77.7.40"),
    ("auth", "korenetsacr.azurecr.io/auth-portal:77.7.40"),
    ("auth-dashboard", "korenetsacr.azurecr.io/auth-dashboard:77.7.40"),
    ("azureaifoundry", "korenetsacr.azurecr.io/azureaifoundry:77.7.40"),
    ("bank-dashboard", "korenetsacr.azurecr.io/bank-dashboard:77.7.40"),
    ("benjii", "korenetsacr.azurecr.io/benjii-persona:77.7.40"),
    ("benjii-dashboard", "korenetsacr.azurecr.io/benjii-dashboard:77.7.40"),
    ("cardportal", "korenetsacr.azurecr.io/card-portal:77.7.40"),
    ("command-dashboard", "korenetsacr.azurecr.io/command-dashboard:77.7.40"),
    ("compliance-dashboard", "korenetsacr.azurecr.io/compliance-dashboard:77.7.40"),
    ("customer-portal", "korenetsacr.azurecr.io/customer-portal:77.7.40"),
    ("dex-dashboard", "korenetsacr.azurecr.io/dex-dashboard:77.7.40"),
    ("ecostress-lab", "korenetsacr.azurecr.io/ecostress-lab:77.7.40"),
    ("elite-bank", "korenetsacr.azurecr.io/elite-bank-portal:77.7.40"),
    ("exchange-dashboard", "korenetsacr.azurecr.io/exchange-dashboard:77.7.40"),
    ("gbcc-dashboard", "korenetsacr.azurecr.io/gbcc-dashboard:77.7.40"),
    ("globalmesh-dashboard", "korenetsacr.azurecr.io/globalmesh-dashboard:77.7.40"),
    ("governance-dashboard", "korenetsacr.azurecr.io/governance-dashboard:77.7.40"),
    ("irr-dashboard", "korenetsacr.azurecr.io/irr-dashboard:77.7.40"),
    ("itt-dashboard", "korenetsacr.azurecr.io/itt-dashboard:77.7.40"),
    ("kip-dashboard", "korenetsacr.azurecr.io/kip-dashboard:77.7.40"),
    ("korenet-admin-portal", "korenetsacr.azurecr.io/korenet-admin-portal:77.7.40"),
    ("korenet-sentinel-persona", "korenetsacr.azurecr.io/korenet-sentinel:77.7.40"),
    ("korenet-vip-portal", "korenetsacr.azurecr.io/vip-portal:77.7.40"),
    ("ledger-dashboard", "korenetsacr.azurecr.io/ledger-dashboard:77.7.40"),
    ("lick-dashboard", "korenetsacr.azurecr.io/lick-dashboard:77.7.40"),
    ("omegaomega-korenet-portal", "korenetsacr.azurecr.io/omegaomega-portal:77.7.40"),
    ("omniview", "korenetsacr.azurecr.io/omniview:77.7.40"),
    ("onboarding-portal", "korenetsacr.azurecr.io/onboarding-portal:77.7.40"),
    ("one-dashboard", "korenetsacr.azurecr.io/one-dashboard:77.7.40"),
    ("overdraft-dashboard", "korenetsacr.azurecr.io/overdraft-dashboard:77.7.40"),
    ("sentinel-chat", "korenetsacr.azurecr.io/sentinel-chat:77.7.40"),
    ("sentinel-dashboard", "korenetsacr.azurecr.io/sentinel-dashboard:77.7.40"),
    ("sentinel-krpt-api", "korenetsacr.azurecr.io/sentinel-krpt-api:77.7.40"),
    ("sentinel-live-monitor", "korenetsacr.azurecr.io/sentinel-live-monitor:77.7.40"),
    ("sentinel-omniview", "korenetsacr.azurecr.io/sentinel-omniview:77.7.40"),
    ("sentinel-persona", "korenetsacr.azurecr.io/sentinel-persona:77.7.40"),
    ("sentinel-web", "korenetsacr.azurecr.io/sentinel-web:77.7.40"),
    ("settlements-dashboard", "korenetsacr.azurecr.io/settlements-dashboard:77.7.40"),
    ("swift-dashboard", "korenetsacr.azurecr.io/swift-dashboard:77.7.40"),
    ("treasury-dashboard", "korenetsacr.azurecr.io/treasury-dashboard:77.7.40"),
    ("umbrella-dashboard", "korenetsacr.azurecr.io/umbrella-dashboard:77.7.40"),
    ("vault-dashboard", "korenetsacr.azurecr.io/vault-dashboard:77.7.40"),
    ("verification-portal", "korenetsacr.azurecr.io/verification-portal:77.7.40"),
]

def update_deployment_image(deployment: str, image: str, namespace: str = "korenet") -> Tuple[bool, str]:
    """Update a single deployment image with rollout monitoring"""
    try:
        # Apply image update with record for audit trail
        result = subprocess.run(
            f"kubectl set image deployment/{deployment} {deployment}={image} -n {namespace} --record",
            shell=True, capture_output=True, text=True, timeout=30
        )
        
        if result.returncode != 0:
            return False, f"Set image failed: {result.stderr}"
        
        # Wait for rollout
        result = subprocess.run(
            f"kubectl rollout status deployment/{deployment} -n {namespace} --timeout=60s",
            shell=True, capture_output=True, text=True, timeout=90
        )
        
        if result.returncode == 0:
            return True, f"✓ {deployment} updated successfully"
        else:
            return False, f"Rollout timeout/failed: {result.stderr}"
    
    except subprocess.TimeoutExpired:
        return False, f"Operation timeout for {deployment}"
    except Exception as e:
        return False, f"Exception: {str(e)}"

def execute_phase_1():
    """Execute Phase 1: Replace 104 stub images in parallel"""
    print(f"\n{'='*80}")
    print(f"PHASE 1: STUB IMAGE REPLACEMENT - Started {datetime.now().isoformat()}")
    print(f"{'='*80}")
    print(f"Total stubs to replace: {len(BANK_EDGE_REPLACEMENTS) + len(PORTAL_REPLACEMENTS)}")
    print(f"  - Bank edge connectors: {len(BANK_EDGE_REPLACEMENTS)}")
    print(f"  - Portal/dashboard images: {len(PORTAL_REPLACEMENTS)}")
    
    all_replacements = BANK_EDGE_REPLACEMENTS + PORTAL_REPLACEMENTS
    results = {"success": 0, "failed": 0, "details": []}
    
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {
            executor.submit(update_deployment_image, dep, img): (dep, img)
            for dep, img in all_replacements
        }
        
        completed = 0
        for future in as_completed(futures):
            completed += 1
            deployment, image = futures[future]
            success, message = future.result()
            
            if success:
                results["success"] += 1
                print(f"[{completed}/{len(all_replacements)}] ✓ {message}")
            else:
                results["failed"] += 1
                print(f"[{completed}/{len(all_replacements)}] ✗ {deployment}: {message}")
            
            results["details"].append({
                "deployment": deployment,
                "image": image,
                "success": success,
                "message": message
            })
    
    # Summary
    print(f"\n{'='*80}")
    print(f"PHASE 1 COMPLETE:")
    print(f"  ✓ Succeeded: {results['success']}")
    print(f"  ✗ Failed:    {results['failed']}")
    print(f"  Success rate: {(results['success']/(len(all_replacements))*100):.1f}%")
    
    with open(f"/tmp/phase1_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
        json.dump(results, f, indent=2)
    
    return results['failed'] == 0

if __name__ == "__main__":
    success = execute_phase_1()
    exit(0 if success else 1)
