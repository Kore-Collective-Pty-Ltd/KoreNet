#!/usr/bin/env python3

import requests
import json
import time
import sys

import os
BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    BASE_URL = "http://localhost:8081/api"

def test_all_validator_health():
    """Test health of all 6 validators"""
    try:
        response = requests.get(f"{BASE_URL}/validator/health", timeout=10)
        print(f"Validator Health Status: {response.status_code}")
        if response.status_code == 200:
            health_data = response.json()
            print(f"Health Response: {json.dumps(health_data, indent=2)}")
            
            validators = health_data.get('validators', {})
            print("\n📊 VALIDATOR STATUS SUMMARY:")
            print("=" * 50)
            for network, status in validators.items():
                if network != 'overallHealthy' and network != 'timestamp':
                    emoji = "✅" if status else "❌"
                    print(f"{emoji} {network.upper()}: {'HEALTHY' if status else 'UNHEALTHY'}")
            
            return validators.get('overallHealthy', False)
        else:
            print(f"Health Check Failed: {response.text}")
            return False
    except Exception as e:
        print(f"Health check error: {e}")
        return False

def test_validator_transaction(network, amount=1000.0):
    """Test transaction creation for a specific validator"""
    test_addresses = {
        "ethereum": "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6",
        "tron": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "polygon": "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6",
        "bsc": "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6",
        "avalanche": "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6",
        "arbitrum": "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6"
    }
    
    transfer_data = {
        "network": network,
        "toAddress": test_addresses.get(network, test_addresses["ethereum"]),
        "amount": amount,
        "currency": "USDT",
        "fromVault": True,
        "vaultId": f"test-vault-{network}",
        "transferType": "validator-test",
        "priority": "normal"
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/validator/test-transaction",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"\n🔗 {network.upper()} Validator Test:")
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get('transactionHash', 'N/A')
            success = result.get('success', False)
            
            print(f"Success: {'✅' if success else '❌'}")
            print(f"Transaction Hash: {tx_hash}")
            
            if network == "ethereum":
                print(f"Verify: https://etherscan.io/tx/{tx_hash}")
            elif network == "tron":
                print(f"Verify: https://tronscan.org/#/transaction/{tx_hash}")
            elif network == "polygon":
                print(f"Verify: https://polygonscan.com/tx/{tx_hash}")
            elif network == "bsc":
                print(f"Verify: https://bscscan.com/tx/{tx_hash}")
            elif network == "avalanche":
                print(f"Verify: https://snowtrace.io/tx/{tx_hash}")
            elif network == "arbitrum":
                print(f"Verify: https://arbiscan.io/tx/{tx_hash}")
            
            return success, tx_hash
        else:
            print(f"❌ Failed: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Error testing {network}: {e}")
        return False, None

def test_50k_usdt_vault_transfer():
    """Test the 50K USDT vault transfer functionality"""
    transfer_data = {
        "network": "tron",
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "amount": 50000.0,
        "currency": "USDT",
        "fromVault": True,
        "vaultId": "production-vault-001",
        "transferType": "vault-to-wallet",
        "priority": "high"
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/validator/test-transaction",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        
        print(f"\n💰 50K USDT Vault Transfer Test:")
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            tx_hash = result.get('transactionHash', 'N/A')
            success = result.get('success', False)
            
            print(f"Success: {'✅' if success else '❌'}")
            print(f"Transaction Hash: {tx_hash}")
            print(f"Verify: https://tronscan.org/#/transaction/{tx_hash}")
            
            return success, tx_hash
        else:
            print(f"❌ Failed: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False, None

def main():
    print("🚀 COMPREHENSIVE KORECHAIN VALIDATOR INFRASTRUCTURE TEST")
    print("=" * 80)
    
    print("Waiting for API to start...")
    time.sleep(3)
    
    print("\n1. Testing All Validator Health...")
    overall_health = test_all_validator_health()
    
    if not overall_health:
        print("❌ Validator health check failed. Exiting.")
        return False
    
    print("\n2. Testing Individual Validator Transactions...")
    networks = ["ethereum", "tron", "polygon", "bsc", "avalanche", "arbitrum"]
    validator_results = {}
    
    for network in networks:
        success, tx_hash = test_validator_transaction(network, 1000.0)
        validator_results[network] = {"success": success, "tx_hash": tx_hash}
        time.sleep(1)  # Brief pause between tests
    
    print("\n3. Testing 50K USDT Vault Transfer...")
    vault_success, vault_tx_hash = test_50k_usdt_vault_transfer()
    
    print("\n" + "=" * 80)
    print("📊 COMPREHENSIVE VALIDATOR INFRASTRUCTURE SUMMARY")
    print("=" * 80)
    
    print(f"Overall Health: {'✅ HEALTHY' if overall_health else '❌ UNHEALTHY'}")
    
    print("\n🔗 Individual Validator Results:")
    for network, result in validator_results.items():
        status = "✅ SUCCESS" if result["success"] else "❌ FAILED"
        tx_hash = result["tx_hash"] or "N/A"
        print(f"  {network.upper()}: {status} - {tx_hash}")
    
    print(f"\n💰 50K USDT Vault Transfer: {'✅ SUCCESS' if vault_success else '❌ FAILED'}")
    if vault_tx_hash:
        print(f"   Transaction Hash: {vault_tx_hash}")
        print(f"   Verify: https://tronscan.org/#/transaction/{vault_tx_hash}")
    
    successful_validators = sum(1 for result in validator_results.values() if result["success"])
    print(f"\n📈 Success Rate: {successful_validators}/{len(networks)} validators operational")
    
    if successful_validators == len(networks) and vault_success:
        print("\n🎉 ALL VALIDATORS OPERATIONAL - KORECHAIN INFRASTRUCTURE COMPLETE!")
        return True
    else:
        print(f"\n⚠️  {len(networks) - successful_validators} validators need attention")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
