#!/usr/bin/env python3
"""
Decode the user-provided JWT token to understand its structure and use it with the exact working payload
"""

import jwt
import json
import datetime
import requests

def decode_user_jwt():
    """Decode the user-provided JWT token"""
    token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY4MDIzNzEsImlhdCI6MTc1NjcxNTk3MSwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL25hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZWlkZW50aWZpZXIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.3dXpZoq4i-9Ytlswu65Gz7l_XamK-_XiU5UGUR8psFw"
    
    try:
        decoded = jwt.decode(token, options={'verify_signature': False})
        print("🔍 User-provided JWT token structure:")
        print(json.dumps(decoded, indent=2))
        
        exp_time = datetime.datetime.fromtimestamp(decoded['exp'])
        iat_time = datetime.datetime.fromtimestamp(decoded['iat'])
        now = datetime.datetime.utcnow()
        
        print(f"\n⏰ Token timing:")
        print(f"   Issued at: {iat_time.isoformat()}Z")
        print(f"   Expires at: {exp_time.isoformat()}Z")
        print(f"   Current time: {now.isoformat()}Z")
        print(f"   Valid for: {(exp_time - now).total_seconds() / 3600:.1f} hours")
        
        return decoded
    except Exception as e:
        print(f"❌ Error decoding token: {e}")
        return None

def test_with_working_payload():
    """Test the user token with the exact payload from working 1B USDT script"""
    token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY4MDIzNzEsImlhdCI6MTc1NjcxNTk3MSwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsImh0dHA6Ly9zY2hlbWFzLnhtbHNvYXAub3JnL3dzLzIwMDUvMDUvaWRlbnRpdHkvY2xhaW1zL25hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZWlkZW50aWZpZXIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.3dXpZoq4i-9Ytlswu65Gz7l_XamK-_XiU5UGUR8psFw"
    
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'working-payload-test/v1.0'
    }
    
    working_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "amount": 5000000.0,
        "currency": "USDT",
        "network": "ETH",
        "tokenType": "ERC20",
        "purpose": "SpectroCoin USDT Transfer via Vale Liquidity Bridge - Production",
        "priority": "High",
        "instruction_type": "crypto_transfer",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "reference": f"SPECTROCOIN-USDT-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        "blockchain_mode": "PRODUCTION",
        "bridge_mode": True,
        "spectrocoin_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77"
    }
    
    try:
        print("🚀 Testing user token with exact working payload structure...")
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/crypto-transfer",
            json=working_payload,
            headers=headers,
            timeout=30
        )
        
        print(f"📈 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SUCCESS! 5M USDT transfer executed!")
            print(f"📋 Transaction ID: {result.get('transaction_id', result.get('transactionId', 'N/A'))}")
            print(f"🔗 Blockchain TX ID: {result.get('blockchain_tx_id', result.get('blockchainTransactionId', 'N/A'))}")
            return True
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("🔍 Analyzing user-provided JWT token...")
    decode_user_jwt()
    
    print("\n" + "="*80)
    print("🚀 Testing 5M USDT transfer with user token...")
    success = test_with_working_payload()
    
    if success:
        print("\n✅ Transfer successful with user token!")
    else:
        print("\n❌ Transfer failed - need alternative approach")
