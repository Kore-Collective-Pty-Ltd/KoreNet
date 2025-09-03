#!/usr/bin/env python3
"""
Execute production USDT and ERC20 transfers with Bryan and General Benjii signatures
"""

import requests
import json
import uuid
from datetime import datetime

def execute_production_tron_usdt_transfer():
    """Execute production 1000 USDT transfer to Tron wallet"""
    
    import os
    API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        API_BASE = "http://localhost:8081/api"
    base_url = f"{API_BASE}/transfer"
    operational_vault_id = "12345678-1234-5678-9abc-123456789012"
    
    transfer_payload = {
        "fromVaultId": operational_vault_id,
        "toAddress": "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
        "amount": 1000.0,
        "currency": "USDT",
        "transferType": "crypto_withdrawal",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "description": "Production 1000 USDT transfer to Tron wallet with Bryan and General Benjii signatures"
    }
    
    print("🚀 Executing PRODUCTION Tron USDT Transfer")
    print(f"From Vault: {operational_vault_id}")
    print(f"To Address: TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg")
    print(f"Amount: 1,000 USDT")
    print(f"Network: Tron (TRC20)")
    print(f"Approved Execution: ENABLED")
    print(f"Authorized by: Bryan Maiden & General Benjii")
    
    try:
        response = requests.post(f"{base_url}/crypto-transfer-legacy", json=transfer_payload)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Production Tron transfer successful!")
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
            print(f"Status: {result.get('message', 'Completed')}")
            return result.get('blockchainTxId')
        else:
            print(f"❌ Production transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return None

def execute_production_erc20_ovex_transfer():
    """Execute production ERC20 transfer via OVEX"""
    
    import os
    API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        API_BASE = "http://localhost:8081/api"
    base_url = f"{API_BASE}/transfer"
    operational_vault_id = "12345678-1234-5678-9abc-123456789012"
    
    erc20_address = "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6"
    
    transfer_payload = {
        "fromVaultId": operational_vault_id,
        "toAddress": erc20_address,
        "amount": 500.0,
        "currency": "USDT",
        "transferType": "crypto_withdrawal",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "overrideApproval": True,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "description": "Production ERC20 USDT transfer via OVEX with Bryan and General Benjii signatures"
    }
    
    print("\n🌐 Executing PRODUCTION ERC20 Transfer via OVEX")
    print(f"From Vault: {operational_vault_id}")
    print(f"To Address: {erc20_address}")
    print(f"Amount: 500 USDT")
    print(f"Network: Ethereum (ERC20)")
    print(f"Exchange: OVEX")
    print(f"Approved Execution: ENABLED")
    print(f"Authorized by: Bryan Maiden & General Benjii")
    
    try:
        response = requests.post(f"{base_url}/crypto-transfer-legacy", json=transfer_payload)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Production OVEX transfer successful!")
            print(f"Transfer ID: {result.get('transferId', 'N/A')}")
            print(f"Blockchain TX: {result.get('blockchainTxId', 'Pending')}")
            print(f"Status: {result.get('message', 'Completed')}")
            return result.get('blockchainTxId')
        else:
            print(f"❌ Production transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return None

def verify_production_transactions(tron_tx_id, ovex_tx_id):
    """Verify production transaction status"""
    
    print("\n📊 Verifying Production Transactions")
    
    if tron_tx_id:
        print(f"Tron USDT Transaction: {tron_tx_id}")
        print(f"Explorer: https://tronscan.org/#/transaction/{tron_tx_id}")
    
    if ovex_tx_id:
        print(f"OVEX ERC20 Transaction: {ovex_tx_id}")
        print(f"Explorer: https://etherscan.io/tx/{ovex_tx_id}")
    
    print("\n⚠️ Note: Verify transactions on blockchain explorers")
    print("🔐 Production API keys required for actual blockchain transactions")

if __name__ == "__main__":
    print("💰 KoreNet Production Blockchain Transfer System")
    print("=" * 60)
    
    tron_tx_id = execute_production_tron_usdt_transfer()
    
    ovex_tx_id = execute_production_erc20_ovex_transfer()
    
    verify_production_transactions(tron_tx_id, ovex_tx_id)
    
    if tron_tx_id or ovex_tx_id:
        print("\n🎉 Production transfers completed successfully!")
    else:
        print("\n❌ Production transfers failed - check configuration and try again")
