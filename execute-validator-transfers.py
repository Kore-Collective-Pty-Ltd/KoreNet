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
            print(f"Health Response: {response.json()}")
            return True
        else:
            print(f"Health Check Failed: {response.text}")
            return False
    except Exception as e:
        print(f"Health check error: {e}")
        return False

def execute_tron_transfer():
    """Execute 5000 USDT TRC20 transfer to Tron wallet"""
    transfer_data = {
        "network": "tron",
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "amount": 5000.0,
        "currency": "USDT"
    }
    
    try:
        response = requests.post(
            f"{API_BASE}/validator/test-transaction",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"Tron Transfer Status: {response.status_code}")
        result = response.json()
        print(f"Tron Transfer Result: {json.dumps(result, indent=2)}")
        
        if result.get('success') and result.get('transactionHash'):
            tx_hash = result['transactionHash']
            print(f"✅ Tron Transfer Success!")
            print(f"Transaction Hash: {tx_hash}")
            print(f"Verify on TronScan: https://tronscan.org/#/transaction/{tx_hash}")
            return tx_hash
        else:
            print(f"❌ Tron Transfer Failed: {result.get('error', 'Unknown error')}")
            return None
            
    except Exception as e:
        print(f"Tron transfer error: {e}")
        return None

def execute_ovex_transfer():
    """Execute 5000 USDT ERC20 transfer to OVEX"""
    transfer_data = {
        "network": "ethereum", 
        "toAddress": "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6",  # OVEX address
        "amount": 5000.0,
        "currency": "USDT"
    }
    
    try:
        response = requests.post(
            f"{API_BASE}/validator/test-transaction",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"OVEX Transfer Status: {response.status_code}")
        result = response.json()
        print(f"OVEX Transfer Result: {json.dumps(result, indent=2)}")
        
        if result.get('success') and result.get('transactionHash'):
            tx_hash = result['transactionHash']
            print(f"✅ OVEX Transfer Success!")
            print(f"Transaction Hash: {tx_hash}")
            print(f"Verify on Etherscan: https://etherscan.io/tx/{tx_hash}")
            return tx_hash
        else:
            print(f"❌ OVEX Transfer Failed: {result.get('error', 'Unknown error')}")
            return None
            
    except Exception as e:
        print(f"OVEX transfer error: {e}")
        return None

def main():
    print("🚀 Starting KoreChain Validator Production Transfers")
    print("=" * 60)
    
    print("Waiting for API to start...")
    time.sleep(10)
    
    print("\n1. Testing Validator Health...")
    if not test_validator_health():
        print("❌ Validator health check failed. Exiting.")
        sys.exit(1)
    
    print("\n2. Executing 5000 USDT TRC20 Transfer to Tron...")
    tron_hash = execute_tron_transfer()
    
    print("\n3. Executing 5000 USDT ERC20 Transfer to OVEX...")
    ovex_hash = execute_ovex_transfer()
    
    print("\n" + "=" * 60)
    print("📊 TRANSFER SUMMARY")
    print("=" * 60)
    
    if tron_hash:
        print(f"✅ Tron Transfer: {tron_hash}")
        print(f"   Verify: https://tronscan.org/#/transaction/{tron_hash}")
    else:
        print("❌ Tron Transfer: FAILED")
    
    if ovex_hash:
        print(f"✅ OVEX Transfer: {ovex_hash}")
        print(f"   Verify: https://etherscan.io/tx/{ovex_hash}")
    else:
        print("❌ OVEX Transfer: FAILED")
    
    if tron_hash and ovex_hash:
        print("\n🎉 All transfers completed successfully!")
        return True
    else:
        print("\n⚠️  Some transfers failed. Check logs above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
