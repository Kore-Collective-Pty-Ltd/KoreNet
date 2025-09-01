#!/usr/bin/env python3
"""
Execute 10,000 USDT transfer from KoreNet vault to OKX exchange
"""

import requests
import json
import os
from datetime import datetime

def execute_okx_usdt_transfer():
    """Execute 10,000 USDT transfer to OKX exchange"""
    
    api_url = "https://api.korenet.cloud/api/v1"
    
    transfer_request = {
        "amount": 10000.0,
        "currency": "USDT",
        "operation_type": "VAULT_TO_OKX_USDT_TRANSFER",
        "destination": "OKX_EXCHANGE_ACCOUNT",
        "blockchain_mode": "PRODUCTION",
        "authorization": {
            "authorized_by": "bryan@korechain.cloud",
            "multi_sig_required": True,
            "compliance_check": True,
            "high_value_transfer": True
        },
        "transfer_limit_check": True,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    
    headers = {
        'Content-Type': 'application/json',
        'X-KoreNet-Client': 'okx-usdt-transfer/v1.0'
    }
    
    print("🚀 Executing 10,000 USDT Transfer to OKX Exchange")
    print("=" * 60)
    print(f"Amount: {transfer_request['amount']:,.2f} USDT")
    print(f"Destination: {transfer_request['destination']}")
    print(f"Mode: {transfer_request['blockchain_mode']}")
    print("=" * 60)
    
    try:
        transfer_url = f"{api_url}/transfer/okx-usdt"
        response = requests.post(transfer_url, json=transfer_request, headers=headers, timeout=120)
        
        if response.status_code == 200:
            result = response.json()
            
            print("✅ OKX USDT TRANSFER SUCCESSFUL!")
            print(f"🆔 Transfer ID: {result.get('transferId')}")
            print(f"💰 Amount: {result.get('amount', 10000):,.2f} USDT")
            print(f"🔗 Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"🏪 Destination: OKX Exchange Account")
            print(f"⏰ Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            
            return True, result.get('transactionId')
            
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Transfer execution error: {e}")
        return False, None

if __name__ == "__main__":
    success, tx_id = execute_okx_usdt_transfer()
    
    if success:
        print(f"\n🎉 SUCCESS: 10,000 USDT transferred to OKX exchange!")
        print(f"✅ Transaction ID: {tx_id}")
    else:
        print(f"\n💥 FAILED: 10,000 USDT transfer unsuccessful")
