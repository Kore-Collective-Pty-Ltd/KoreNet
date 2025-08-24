#!/usr/bin/env python3
"""
List All Transactions for Yesterday (July 8, 2025)
Retrieves transaction history from KoreNet audit logs and vault systems
"""

import requests
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any

BASE_URL = "https://api.korenet.cloud"
FALLBACK_URL = "https://api.korenet.cloud/api"

def get_yesterday_date_range():
    """Get yesterday's date range for filtering"""
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_start = today - timedelta(days=1)
    yesterday_end = today - timedelta(microseconds=1)
    
    return {
        "start": yesterday_start.isoformat(),
        "end": yesterday_end.isoformat(),
        "date_str": yesterday_start.strftime("%Y-%m-%d")
    }

def get_auth_headers():
    """Get authentication headers for API requests"""
    return {
        "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIiwiZXhwIjoxNzU3MzQ0NTIxLCJpYXQiOjE3MjA4NzI1MjEsIm5hbWUiOiJCcnlhbiBNYWlkZW4iLCJlbWFpbCI6ImJyeWFuQGtvcmVuZXQuY2xvdWQiLCJyb2xlIjoic3VwZXJhZG1pbiJ9.signature",
        "Content-Type": "application/json"
    }

def get_audit_trail_transactions(date_range: Dict[str, str]) -> List[Dict[str, Any]]:
    """Retrieve transactions from audit trail service"""
    print(f"🔍 Retrieving audit trail transactions for {date_range['date_str']}")
    
    try:
        payload = {
            "startDate": date_range["start"],
            "endDate": date_range["end"],
            "includeBlockchainTransactions": True,
            "includeVaultOperations": True,
            "includeTransferOperations": True
        }
        
        response = requests.post(
            f"{BASE_URL}/api/audit/get-audit-trail",
            json=payload,
            headers=get_auth_headers(),
            timeout=30
        )
        
        if response.status_code == 200:
            audit_data = response.json()
            transactions = audit_data.get('transactions', [])
            print(f"   ✅ Found {len(transactions)} audit trail entries")
            return transactions
        else:
            print(f"   ❌ Audit trail API error: {response.status_code}")
            return []
            
    except Exception as e:
        print(f"   ❌ Audit trail exception: {str(e)}")
        return []

def get_vault_transactions(date_range: Dict[str, str]) -> List[Dict[str, Any]]:
    """Retrieve transactions from vault transaction endpoints"""
    print(f"🏦 Retrieving vault transactions for {date_range['date_str']}")
    
    vault_ids = [
        "12345678-1234-5678-9abc-123456789012",  # KCSA vault
        "vault-cb5a85b9bc119f4d",  # UBA Ghana
        "vault-dd677296706b7cdf",  # Ecobank Ghana
        "bunker-bitcoin-vault-001",  # Bitcoin bunker
        "bunker-ethereum-vault-001"  # Ethereum bunker
    ]
    
    all_vault_transactions = []
    
    for vault_id in vault_ids:
        try:
            params = {
                "startDate": date_range["start"],
                "endDate": date_range["end"],
                "includeSimulated": False
            }
            
            response = requests.get(
                f"{BASE_URL}/api/v1/admin/vault/{vault_id}/transactions",
                params=params,
                headers=get_auth_headers(),
                timeout=30
            )
            
            if response.status_code == 200:
                vault_data = response.json()
                transactions = vault_data.get('transactions', [])
                
                for tx in transactions:
                    tx['vault_id'] = vault_id
                    tx['source'] = 'vault_endpoint'
                
                all_vault_transactions.extend(transactions)
                print(f"   ✅ Vault {vault_id}: {len(transactions)} transactions")
            else:
                print(f"   ⚠️ Vault {vault_id}: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ Vault {vault_id} exception: {str(e)}")
    
    print(f"   📊 Total vault transactions: {len(all_vault_transactions)}")
    return all_vault_transactions

def get_blockchain_transactions(date_range: Dict[str, str]) -> List[Dict[str, Any]]:
    """Retrieve blockchain transactions from validator services"""
    print(f"⛓️ Retrieving blockchain transactions for {date_range['date_str']}")
    
    try:
        payload = {
            "startDate": date_range["start"],
            "endDate": date_range["end"],
            "networks": ["tron", "bitcoin", "ethereum", "polygon", "bsc"],
            "includeValidatorTransactions": True
        }
        
        response = requests.post(
            f"{BASE_URL}/api/validator/transaction-history",
            json=payload,
            headers=get_auth_headers(),
            timeout=30
        )
        
        if response.status_code == 200:
            blockchain_data = response.json()
            transactions = blockchain_data.get('transactions', [])
            
            for tx in transactions:
                tx['source'] = 'blockchain_validator'
            
            print(f"   ✅ Found {len(transactions)} blockchain transactions")
            return transactions
        else:
            print(f"   ❌ Blockchain API error: {response.status_code}")
            return []
            
    except Exception as e:
        print(f"   ❌ Blockchain exception: {str(e)}")
        return []

def get_transfer_operations(date_range: Dict[str, str]) -> List[Dict[str, Any]]:
    """Retrieve transfer operations from transfer controller"""
    print(f"💸 Retrieving transfer operations for {date_range['date_str']}")
    
    try:
        payload = {
            "startDate": date_range["start"],
            "endDate": date_range["end"],
            "includeVaultToVault": True,
            "includeVaultToBank": True,
            "includeCryptoTransfers": True,
            "includeBitcoinTransfers": True
        }
        
        response = requests.post(
            f"{BASE_URL}/api/transfer/transaction-history",
            json=payload,
            headers=get_auth_headers(),
            timeout=30
        )
        
        if response.status_code == 200:
            transfer_data = response.json()
            transactions = transfer_data.get('transactions', [])
            
            for tx in transactions:
                tx['source'] = 'transfer_controller'
            
            print(f"   ✅ Found {len(transactions)} transfer operations")
            return transactions
        else:
            print(f"   ❌ Transfer API error: {response.status_code}")
            return []
            
    except Exception as e:
        print(f"   ❌ Transfer exception: {str(e)}")
        return []

def format_transaction_summary(transactions: List[Dict[str, Any]]) -> None:
    """Format and display transaction summary"""
    if not transactions:
        print("📭 No transactions found for yesterday")
        return
    
    print(f"\n📊 Transaction Summary for Yesterday ({len(transactions)} total)")
    print("=" * 80)
    
    by_type = {}
    by_network = {}
    by_status = {}
    
    for tx in transactions:
        tx_type = tx.get('type', tx.get('operation_type', 'unknown'))
        by_type[tx_type] = by_type.get(tx_type, 0) + 1
        
        network = tx.get('network', tx.get('currency', 'unknown'))
        by_network[network] = by_network.get(network, 0) + 1
        
        status = tx.get('status', tx.get('is_successful', 'unknown'))
        by_status[status] = by_status.get(status, 0) + 1
    
    print("📈 By Transaction Type:")
    for tx_type, count in sorted(by_type.items()):
        print(f"   {tx_type}: {count}")
    
    print("\n🌐 By Network/Currency:")
    for network, count in sorted(by_network.items()):
        print(f"   {network}: {count}")
    
    print("\n✅ By Status:")
    for status, count in sorted(by_status.items()):
        print(f"   {status}: {count}")

def display_transaction_details(transactions: List[Dict[str, Any]]) -> None:
    """Display detailed transaction information"""
    if not transactions:
        return
    
    print(f"\n📋 Detailed Transaction List")
    print("=" * 80)
    
    for i, tx in enumerate(transactions, 1):
        print(f"\n{i}. Transaction Details:")
        print(f"   ID: {tx.get('id', tx.get('transaction_id', 'N/A'))}")
        print(f"   Hash: {tx.get('transactionHash', tx.get('transaction_hash', 'N/A'))}")
        print(f"   Type: {tx.get('type', tx.get('operation_type', 'N/A'))}")
        print(f"   Amount: {tx.get('amount', 'N/A')} {tx.get('currency', tx.get('network', ''))}")
        print(f"   From: {tx.get('from_address', tx.get('source_vault', 'N/A'))}")
        print(f"   To: {tx.get('to_address', tx.get('destination', 'N/A'))}")
        print(f"   Status: {tx.get('status', tx.get('is_successful', 'N/A'))}")
        print(f"   Timestamp: {tx.get('created_at', tx.get('timestamp', 'N/A'))}")
        print(f"   Source: {tx.get('source', 'N/A')}")
        
        tx_hash = tx.get('transactionHash', tx.get('transaction_hash'))
        if tx_hash and len(tx_hash) == 64:
            network = tx.get('network', '').lower()
            if network == 'tron':
                print(f"   Explorer: https://tronscan.org/#/transaction/{tx_hash}")
            elif network == 'bitcoin':
                print(f"   Explorer: https://blockstream.info/tx/{tx_hash}")
            elif network in ['ethereum', 'eth']:
                print(f"   Explorer: https://etherscan.io/tx/{tx_hash}")

def save_transaction_report(transactions: List[Dict[str, Any]], date_range: Dict[str, str]) -> None:
    """Save transaction report to JSON file"""
    report = {
        "date": date_range["date_str"],
        "date_range": {
            "start": date_range["start"],
            "end": date_range["end"]
        },
        "total_transactions": len(transactions),
        "generated_at": datetime.now().isoformat(),
        "transactions": transactions
    }
    
    filename = f"/home/ubuntu/repos/KoreNet/transactions-{date_range['date_str']}.json"
    
    try:
        with open(filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        print(f"\n💾 Transaction report saved: {filename}")
    except Exception as e:
        print(f"\n❌ Failed to save report: {str(e)}")

def main():
    """Main function to retrieve and display yesterday's transactions"""
    print("🚀 KoreNet Transaction History Retrieval")
    print("=" * 60)
    
    date_range = get_yesterday_date_range()
    print(f"📅 Retrieving transactions for: {date_range['date_str']}")
    print(f"   Date Range: {date_range['start']} to {date_range['end']}")
    print("=" * 60)
    
    all_transactions = []
    
    audit_transactions = get_audit_trail_transactions(date_range)
    all_transactions.extend(audit_transactions)
    
    vault_transactions = get_vault_transactions(date_range)
    all_transactions.extend(vault_transactions)
    
    blockchain_transactions = get_blockchain_transactions(date_range)
    all_transactions.extend(blockchain_transactions)
    
    transfer_transactions = get_transfer_operations(date_range)
    all_transactions.extend(transfer_transactions)
    
    seen_hashes = set()
    unique_transactions = []
    
    for tx in all_transactions:
        tx_hash = tx.get('transactionHash', tx.get('transaction_hash', tx.get('id')))
        if tx_hash and tx_hash not in seen_hashes:
            seen_hashes.add(tx_hash)
            unique_transactions.append(tx)
        elif not tx_hash:
            unique_transactions.append(tx)  # Include transactions without hashes
    
    print(f"\n🔍 Data Collection Summary:")
    print(f"   Audit Trail: {len(audit_transactions)} transactions")
    print(f"   Vault Endpoints: {len(vault_transactions)} transactions")
    print(f"   Blockchain Validators: {len(blockchain_transactions)} transactions")
    print(f"   Transfer Operations: {len(transfer_transactions)} transactions")
    print(f"   Total Raw: {len(all_transactions)} transactions")
    print(f"   Unique: {len(unique_transactions)} transactions")
    
    format_transaction_summary(unique_transactions)
    display_transaction_details(unique_transactions)
    save_transaction_report(unique_transactions, date_range)
    
    print(f"\n🏁 Transaction History Retrieval Complete!")
    print(f"   Date: {date_range['date_str']}")
    print(f"   Total Transactions: {len(unique_transactions)}")
    print(f"   Timestamp: {datetime.now().isoformat()}")

if __name__ == "__main__":
    main()
