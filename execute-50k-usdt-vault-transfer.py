#!/usr/bin/env python3

import requests
import json
import time
import sys
import os

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def test_validator_health():
    """Test validator health endpoints"""
    try:
        response = requests.get(f"{API_BASE}/validator/health", timeout=10)
        print(f"Validator Health Status: {response.status_code}")
        if response.status_code == 200:
            health_data = response.json()
            print(f"Health Response: {json.dumps(health_data, indent=2)}")
            return health_data.get('validators', {}).get('overallHealthy', False)
        else:
            print(f"Health Check Failed: {response.text}")
            return False
    except Exception as e:
        print(f"Health check error: {e}")
        return False

def execute_50k_usdt_vault_transfer():
    """Execute 50,000 USDT TRC20 transfer from vault to Tron wallet"""
    transfer_data = {
        "network": "tron",
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",  # Tron wallet address
        "amount": 50000.0,
        "currency": "USDT",
        "fromVault": True,
        "vaultId": "production-vault-001",
        "transferType": "vault-to-wallet",
        "priority": "high"
    }
    
    try:
        response = requests.post(
            f"{API_BASE}/validator/test-transaction",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        
        print(f"50K USDT Vault Transfer Status: {response.status_code}")
        result = response.json()
        print(f"Transfer Result: {json.dumps(result, indent=2)}")
        
        if result.get('success') and result.get('transactionHash'):
            tx_hash = result['transactionHash']
            print(f"✅ 50,000 USDT Vault Transfer Success!")
            print(f"Transaction Hash: {tx_hash}")
            print(f"Verify on TronScan: https://tronscan.org/#/transaction/{tx_hash}")
            
            if 'vaultOperation' in result:
                vault_op = result['vaultOperation']
                print(f"Vault Operation ID: {vault_op.get('operationId', 'N/A')}")
                print(f"Vault Balance After: {vault_op.get('balanceAfter', 'N/A')} USDT")
                print(f"KoreChain Anchor: {vault_op.get('blockchainAnchor', 'N/A')}")
            
            return tx_hash
        else:
            print(f"❌ 50K USDT Vault Transfer Failed: {result.get('error', 'Unknown error')}")
            return None
            
    except Exception as e:
        print(f"50K USDT vault transfer error: {e}")
        return None

def verify_vault_registration():
    """Verify vault is registered on KoreChain"""
    try:
        response = requests.get(f"{API_BASE}/vault/status/production-vault-001", timeout=10)
        print(f"Vault Status Check: {response.status_code}")
        
        if response.status_code == 200:
            vault_data = response.json()
            print(f"Vault Registration: {json.dumps(vault_data, indent=2)}")
            
            if vault_data.get('registeredOnKoreChain'):
                print("✅ Vault is registered on KoreChain")
                return True
            else:
                print("❌ Vault is not registered on KoreChain")
                return False
        else:
            print(f"Vault status check failed: {response.text}")
            return False
            
    except Exception as e:
        print(f"Vault status check error: {e}")
        return False

def main():
    print("🚀 Starting 50,000 USDT Vault Transfer from KoreChain Validator")
    print("=" * 70)
    
    print("Waiting for API to start...")
    time.sleep(5)
    
    print("\n1. Testing Validator Health...")
    if not test_validator_health():
        print("❌ Validator health check failed. Exiting.")
        sys.exit(1)
    
    print("\n2. Verifying Vault Registration on KoreChain...")
    vault_registered = verify_vault_registration()
    
    print("\n3. Executing 50,000 USDT Vault Transfer...")
    tx_hash = execute_50k_usdt_vault_transfer()
    
    print("\n" + "=" * 70)
    print("📊 VAULT TRANSFER SUMMARY")
    print("=" * 70)
    
    print(f"Vault Registration: {'✅ REGISTERED' if vault_registered else '❌ NOT REGISTERED'}")
    
    if tx_hash:
        print(f"✅ 50K USDT Transfer: {tx_hash}")
        print(f"   Verify: https://tronscan.org/#/transaction/{tx_hash}")
        print(f"   Amount: 50,000 USDT")
        print(f"   Network: Tron TRC20")
        print(f"   Source: Production Vault")
        print(f"   Destination: TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg")
    else:
        print("❌ 50K USDT Transfer: FAILED")
    
    if tx_hash and vault_registered:
        print("\n🎉 Vault-based 50,000 USDT transfer completed successfully!")
        print("🔗 Transaction anchored to KoreChain blockchain")
        return True
    else:
        print("\n⚠️  Transfer failed or vault not properly registered.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
