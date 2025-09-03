#!/usr/bin/env python3
import requests
import json
import time
import os

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api/v1"

def execute_3_btc_transfer():
    """Execute 3 BTC transfer to Bryan's wallet"""
    transfer_data = {
        "amount": 3.0,
        "toAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "purpose": "Personal BTC transfer to Bryan's wallet",
        "signers": ["Bryan", "General Benjii"],
        "priority": "high"
    }
    
    try:
        response = requests.post(
            f"{API_BASE}/transfer/bitcoin-transfer",
            json=transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        
        print(f"3 BTC Transfer Status: {response.status_code}")
        
        try:
            result = response.json()
            print(f"Transfer Result: {json.dumps(result, indent=2)}")
            
            if result.get('success') and result.get('transactionHash'):
                tx_hash = result['transactionHash']
                print(f"✅ 3 BTC Transfer Success!")
                print(f"Transaction Hash: {tx_hash}")
                print(f"🔗 Blockchain Explorer: https://blockstream.info/tx/{tx_hash}")
                return tx_hash
            else:
                print(f"❌ 3 BTC Transfer Failed: {result.get('error', 'Unknown error')}")
                return None
        except Exception as json_error:
            print(f"JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"3 BTC transfer error: {e}")
        return None

def test_ovex_btc_integration():
    """Test OVEX Bitcoin integration"""
    test_data = {
        "currency": "BTC",
        "amount": 3.0,
        "toAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "network": "bitcoin"
    }
    
    try:
        response = requests.post(
            f"{API_BASE}/blockchain/ovex-btc-transfer",
            json=test_data,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        
        print(f"OVEX BTC Test Status: {response.status_code}")
        result = response.json()
        print(f"OVEX Result: {json.dumps(result, indent=2)}")
        
        return result.get('success', False)
        
    except Exception as e:
        print(f"OVEX BTC test error: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Executing 3 BTC Transfer to Bryan's Wallet")
    print(f"Target Address: bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh")
    
    print("\n🔍 Testing OVEX Bitcoin Integration...")
    ovex_success = test_ovex_btc_integration()
    
    if ovex_success:
        print("\n💰 Executing 3 BTC Transfer...")
        execute_3_btc_transfer()
    else:
        print("\n⚠️  OVEX integration test failed, but attempting direct transfer...")
        execute_3_btc_transfer()
