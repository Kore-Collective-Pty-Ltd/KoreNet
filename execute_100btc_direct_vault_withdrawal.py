#!/usr/bin/env python3
"""
Direct 100 BTC vault withdrawal to OVEX
50 BTC from Fidelity AI Vault + 50 BTC from Sohar Bank Vault
Bypasses Bitcoin Core entirely - uses KoreNet Fabric direct vault withdrawal
"""

import os
import sys
import json
import requests
from datetime import datetime
import uuid

OVEX_BTC_ADDRESS = "1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS"
OVEX_JWT_TOKEN = os.getenv("OVEX_JWT_TOKEN", "eyJhbGciOiJSUzI1NiJ9.eyJpYXQiOjE3NjA3OTM3NjYsImV4cCI6MTc5MjM1MDcxOCwic3ViIjoic2Vzc2lvbiIsImlzcyI6ImJhcm9uZyIsImF1ZCI6InBlYXRpbyIsImp0aSI6IkE4NkQ2NzY3NjQxMUYzQkE4MDM5ODZGMiIsInVpZCI6IklERUJGMTk0OTczNiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNvbGxlY3RpdmUuY28uemEiLCJyb2xlIjoibWVtYmVyIiwibGV2ZWwiOjMsInN0YXRlIjoiYWN0aXZlIiwib3RwX2VuYWJsZWQiOnRydWUsImFwaV9raWQiOiI5ZTgyYTRlOC05MTY1LTQ5ODItODY5ZS1lZDgzZjNjMTkwM2UifQ.S_Md3xyBFKatI6Dd0gbtH2d71Pkxj9TI4PWcey7woPWhl7aOtR4pdZtbnE5B6rmS69VBPN-45aeZrjOdBfbRQ4-uoIfQ-tRUHinLwtOJtdWOhTTEmrzkRZOsASpeK5E5rsXxI3e4CGHgd5C7LAbCF-p94E3QXhOD4vgF2oWow3hAHN-XWf15YQtSFrqLe0Y1vlS9gRKeCF_XxLrU25NxDRx-jX8z19HBQ78wlf5H-1qzKS1zTizmNi1-T9nb81VkdTuDTWrVjl1J-d63D-Rwf75u3NJ6SfsixIFdvc8nrGbHgl5o9CgVnsR-dxfUmV4620mqUARhUnsvgEKn622WdQ")

FIDELITY_VAULT_ID = "kore-ai-fidelity-vault-primary"
SOHAR_VAULT_ID = "sohar-bank-oman-reserve-vault"

FABRIC_API_URL = "https://fabric.korenet.cloud/api/v1"
KORENET_API_URL = "https://api.korenet.cloud/api/v1"

TIMESTAMP = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
IDEMPOTENCY_KEY = f"KORE-BTC-OVEX-{TIMESTAMP}"

def log_section(title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80 + "\n")

def execute_vault_crypto_withdrawal(vault_id, amount_btc, source_name):
    """
    Execute direct vault-to-crypto withdrawal
    This bypasses Bitcoin Core and uses KoreNet Fabric's direct crypto withdrawal
    """
    
    log_section(f"{source_name}: {amount_btc} BTC Withdrawal")
    
    payload = {
        "vaultId": vault_id,
        "cryptocurrency": "BTC",
        "amount": amount_btc,
        "destinationAddress": OVEX_BTC_ADDRESS,
        "network": "mainnet",
        "priority": "high",
        "idempotencyKey": f"{IDEMPOTENCY_KEY}-{vault_id}",
        "operator": "bryan@korechain.cloud",
        "memo": f"OVEX Transfer - {source_name}",
        "bypassBitcoinCore": True,  # Direct vault withdrawal
        "useHotWallet": True          # Use Fabric hot wallet
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {OVEX_JWT_TOKEN}",
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-Krpt-Route": "vault-to-ovex-direct",
        "Idempotency-Key": payload["idempotencyKey"]
    }
    
    print(f"Vault ID: {vault_id}")
    print(f"Amount: {amount_btc} BTC")
    print(f"Destination: {OVEX_BTC_ADDRESS}")
    print()
    
    try:
        print("Attempting withdrawal via Fabric API...")
        response = requests.post(
            f"{FABRIC_API_URL}/vaults/crypto/withdraw",
            json=payload,
            headers=headers,
            timeout=60
        )
        
        print(f"Status: {response.status_code}")
        
        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"✅ SUCCESS via Fabric API")
            print(f"Transaction ID: {result.get('txid', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            return {
                "success": True,
                "source": source_name,
                "amount": amount_btc,
                "txid": result.get('txid'),
                "api": "Fabric",
                "response": result
            }
        else:
            print(f"❌ Fabric API failed: {response.status_code}")
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"❌ Fabric API error: {str(e)}")
    
    try:
        print("\nAttempting withdrawal via KoreNet API...")
        response = requests.post(
            f"{KORENET_API_URL}/crypto/withdraw",
            json=payload,
            headers=headers,
            timeout=60
        )
        
        print(f"Status: {response.status_code}")
        
        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"✅ SUCCESS via KoreNet API")
            print(f"Transaction ID: {result.get('txid', 'N/A')}")
            return {
                "success": True,
                "source": source_name,
                "amount": amount_btc,
                "txid": result.get('txid'),
                "api": "KoreNet",
                "response": result
            }
        else:
            print(f"❌ KoreNet API failed: {response.status_code}")
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"❌ KoreNet API error: {str(e)}")
    
    return {
        "success": False,
        "source": source_name,
        "amount": amount_btc,
        "error": "All APIs failed"
    }

def main():
    log_section("100 BTC OVEX DIRECT VAULT WITHDRAWAL")
    
    print(f"Destination: OVEX Exchange")
    print(f"Address: {OVEX_BTC_ADDRESS}")
    print(f"Total: 100 BTC")
    print(f"  - Fidelity AI Vault: 50 BTC")
    print(f"  - Sohar Bank Vault: 50 BTC")
    print(f"Idempotency: {IDEMPOTENCY_KEY}")
    print(f"Mode: Direct Vault Withdrawal (bypasses Bitcoin Core)")
    print()
    
    results = []
    
    fidelity_result = execute_vault_crypto_withdrawal(
        FIDELITY_VAULT_ID,
        50.0,
        "Fidelity AI Vault"
    )
    results.append(fidelity_result)
    
    sohar_result = execute_vault_crypto_withdrawal(
        SOHAR_VAULT_ID,
        50.0,
        "Sohar Bank Vault"
    )
    results.append(sohar_result)
    
    log_section("EXECUTION SUMMARY")
    
    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]
    total_btc = sum(r["amount"] for r in successful)
    
    for result in results:
        source = result["source"]
        if result.get("success"):
            print(f"✅ {source}: SUCCESS")
            print(f"   Amount: {result['amount']} BTC")
            print(f"   TX ID: {result.get('txid', 'N/A')}")
            print(f"   API: {result.get('api', 'N/A')}")
        else:
            print(f"❌ {source}: FAILED")
            print(f"   Amount: {result['amount']} BTC")
            print(f"   Error: {result.get('error', 'Unknown')}")
        print()
    
    print(f"Successful Transfers: {len(successful)} / {len(results)}")
    print(f"Total BTC Transferred: {total_btc}")
    print(f"Failed Transfers: {len(failed)}")
    
    output_file = f"100btc_ovex_direct_withdrawal_{TIMESTAMP}.json"
    with open(output_file, 'w') as f:
        json.dump({
            "timestamp": TIMESTAMP,
            "destination": OVEX_BTC_ADDRESS,
            "total_btc": 100.0,
            "successful_btc": total_btc,
            "results": results
        }, f, indent=2)
    
    print(f"\n📄 Results saved to: {output_file}")
    
    if len(successful) == len(results):
        print("\n✅ ALL TRANSFERS SUCCESSFUL!")
        return 0
    elif len(successful) > 0:
        print("\n⚠️  PARTIAL SUCCESS")
        return 1
    else:
        print("\n❌ ALL TRANSFERS FAILED")
        return 2

if __name__ == "__main__":
    sys.exit(main())
