#!/usr/bin/env python3
import requests
import json
import time

import os
BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    BASE_URL = "http://localhost:8081/api"

def execute_3_btc_transfer_with_debug():
    """Execute 3 BTC transfer to Bryan's wallet with detailed debugging"""
    print("🚀 Executing 3 BTC Transfer to Bryan's Wallet with Debug")
    print("Target Address: bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh")
    
    print("\n🔍 Testing with 0.001 BTC first...")
    
    test_transfer_data = {
        "Amount": 0.001,
        "ToAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "Purpose": "Test BTC transfer to Bryan wallet",
        "Signers": ["Bryan", "General Benjii"],
        "Priority": "normal"
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/transfer/bitcoin-transfer",
            json=test_transfer_data,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"Test Transfer Status: {response.status_code}")
        
        try:
            result = response.json()
            print(f"Test Result: {json.dumps(result, indent=2)}")
            
            if result.get('success'):
                print("✅ Test transfer successful! Proceeding with 3 BTC transfer...")
                
                main_transfer_data = {
                    "Amount": 3.0,
                    "ToAddress": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
                    "Purpose": "Personal BTC transfer to Bryan's wallet",
                    "Signers": ["Bryan", "General Benjii"],
                    "Priority": "high"
                }
                
                response = requests.post(
                    f"{BASE_URL}/transfer/bitcoin-transfer",
                    json=main_transfer_data,
                    headers={"Content-Type": "application/json"},
                    timeout=60
                )
                
                print(f"\n💰 3 BTC Transfer Status: {response.status_code}")
                result = response.json()
                print(f"3 BTC Transfer Result: {json.dumps(result, indent=2)}")
                
                if result.get('success'):
                    tx_hash = result.get('blockchainTxId', '')
                    if tx_hash:
                        print(f"✅ 3 BTC Transfer SUCCESSFUL!")
                        print(f"Transaction Hash: {tx_hash}")
                        print(f"🔗 Blockchain Explorer: https://blockstream.info/tx/{tx_hash}")
                        return True
                    else:
                        print("⚠️ Transfer marked successful but no blockchain transaction ID returned")
                        return False
                else:
                    print(f"❌ 3 BTC transfer FAILED: {result.get('error', 'Unknown error')}")
                    return False
            else:
                print(f"❌ Test transfer failed: {result.get('error', 'Unknown error')}")
                print("Cannot proceed with 3 BTC transfer due to test failure")
                return False
                
        except Exception as json_error:
            print(f"❌ JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Request error: {e}")
        return False

def test_tron_transfer_with_fixed_parameters():
    """Test Tron transfer with fixed parameter formatting"""
    print("\n🔍 Testing Tron Transfer with Fixed Parameters...")
    
    transfer_data = {
        "network": "tron",
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "amount": 10.0,
        "currency": "USDT",
        "fromVault": True,
        "vaultId": "production-vault-001",
        "transferType": "vault-to-wallet"
    }
    
    try:
        response = requests.post(
            f"{BASE_URL}/transfer/crypto-transfer-legacy",
            json={
                "FromVaultId": "550e8400-e29b-41d4-a716-446655440000",
                "ToAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
                "Amount": 10.0,
                "Currency": "USDT",
                "Signers": ["bryan-maiden", "general-benjii"],
                "ApprovedExecution": True,
                "OverrideApproval": True
            },
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"Tron Transfer Status: {response.status_code}")
        
        try:
            result = response.json()
            print(f"Tron Result: {json.dumps(result, indent=2)}")
            
            blockchain_tx_id = result.get('blockchainTxId', '')
            if blockchain_tx_id:
                print(f"✅ Real Tron transaction hash: {blockchain_tx_id}")
                print(f"🔗 TronScan: https://tronscan.org/#/transaction/{blockchain_tx_id}")
                return True
            else:
                print("❌ Still returning empty blockchain transaction ID")
                return False
                
        except Exception as json_error:
            print(f"❌ JSON decode error: {json_error}")
            print(f"Raw response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Request error: {e}")
        return False

if __name__ == "__main__":
    print("🔧 Testing Fixed Blockchain Transaction Implementation")
    print("=" * 60)
    
    tron_success = test_tron_transfer_with_fixed_parameters()
    
    btc_success = execute_3_btc_transfer_with_debug()
    
    print("\n📊 Final Results:")
    print(f"Tron Transfer: {'✅ SUCCESS' if tron_success else '❌ FAILED'}")
    print(f"Bitcoin Transfer: {'✅ SUCCESS' if btc_success else '❌ FAILED'}")
    
    if tron_success and btc_success:
        print("\n🎉 All blockchain transactions working with real transaction hashes!")
    else:
        print("\n⚠️ Some blockchain transactions still need fixes.")
