#!/usr/bin/env python3
import requests
import json
import os

def test_tron_api_directly():
    """Test Tron API calls directly to diagnose issues"""
    print("🔍 Testing Tron API Configuration...")
    
    try:
        with open('/home/ubuntu/korenet-bank-transfers/KoreNet.API/appsettings.json', 'r') as f:
            config = json.load(f)
            
        tron_config = config.get('Blockchain', {}).get('Tron', {})
        api_key = tron_config.get('ApiKey', '')
        wallet_address = tron_config.get('WalletAddress', '')
        private_key = tron_config.get('PrivateKey', '')
        
        print(f"API Key configured: {'Yes' if api_key else 'No'}")
        print(f"Wallet Address configured: {'Yes' if wallet_address else 'No'}")
        print(f"Private Key configured: {'Yes' if private_key else 'No'}")
        
        if api_key:
            print(f"API Key (first 10 chars): {api_key[:10]}...")
        if wallet_address:
            print(f"Wallet Address: {wallet_address}")
            
        if api_key:
            print("\n🔗 Testing Tron API connectivity...")
            
            headers = {
                'TRON-PRO-API-KEY': api_key,
                'Content-Type': 'application/json'
            }
            
            try:
                response = requests.get(
                    f"https://api.trongrid.io/v1/accounts/{wallet_address}",
                    headers=headers,
                    timeout=10
                )
                
                print(f"Account Info Status: {response.status_code}")
                if response.status_code == 200:
                    account_data = response.json()
                    print(f"Account Balance: {account_data.get('data', [{}])[0].get('balance', 0) / 1000000} TRX")
                else:
                    print(f"Account Info Error: {response.text}")
                    
            except Exception as e:
                print(f"Account Info Request Error: {e}")
                
            print("\n🔗 Testing Smart Contract Trigger...")
            
            contract_data = {
                "owner_address": wallet_address,
                "contract_address": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",  # USDT contract
                "function_selector": "transfer(address,uint256)",
                "parameter": "000000000000000000000000" + "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg"[2:] + f"{int(10 * 1000000):064x}",
                "fee_limit": 100000000,
                "call_value": 0
            }
            
            try:
                response = requests.post(
                    "https://api.trongrid.io/wallet/triggersmartcontract",
                    headers=headers,
                    json=contract_data,
                    timeout=10
                )
                
                print(f"Smart Contract Status: {response.status_code}")
                if response.status_code == 200:
                    result = response.json()
                    print(f"Contract Response: {json.dumps(result, indent=2)}")
                else:
                    print(f"Contract Error: {response.text}")
                    
            except Exception as e:
                print(f"Contract Request Error: {e}")
        
        ovex_config = config.get('Blockchain', {}).get('Ovex', {})
        ovex_jwt = ovex_config.get('JwtToken', '')
        
        print(f"\n💰 OVEX JWT configured: {'Yes' if ovex_jwt else 'No'}")
        if ovex_jwt:
            print(f"OVEX JWT (first 20 chars): {ovex_jwt[:20]}...")
            
            print("\n🔗 Testing OVEX API connectivity...")
            
            headers = {
                'Authorization': f'Bearer {ovex_jwt}',
                'Content-Type': 'application/json'
            }
            
            try:
                response = requests.get(
                    "https://api.ovex.io/api/v2/account",
                    headers=headers,
                    timeout=10
                )
                
                print(f"OVEX Account Status: {response.status_code}")
                if response.status_code == 200:
                    account_data = response.json()
                    print(f"OVEX Account: {json.dumps(account_data, indent=2)}")
                else:
                    print(f"OVEX Account Error: {response.text}")
                    
            except Exception as e:
                print(f"OVEX Request Error: {e}")
                
    except Exception as e:
        print(f"Configuration read error: {e}")

if __name__ == "__main__":
    test_tron_api_directly()
