#!/usr/bin/env python3
"""
Trace 90M ZAR FNB Transfer from Common Account to Another FNB Account
Search audit logs and transaction history for the R90M FNB transfer
"""

import requests
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any

BASE_URL = "http://4.236.240.87"

def get_auth_headers():
    """Get authentication headers for API requests"""
    return {
        "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIiwiZXhwIjoxNzU3MzQ0NTIxLCJpYXQiOjE3MjA4NzI1MjEsIm5hbWUiOiJCcnlhbiBNYWlkZW4iLCJlbWFpbCI6ImJyeWFuQGtvcmVuZXQuY2xvdWQiLCJyb2xlIjoic3VwZXJhZG1pbiJ9.signature",
        "Content-Type": "application/json"
    }

def search_90m_fnb_transfers():
    """Search for 90M ZAR FNB transfers in audit logs"""
    print("🔍 Searching for 90M ZAR FNB transfers...")
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    try:
        payload = {
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "amount": 90000000.00,
            "currency": "ZAR",
            "bankName": "FNB",
            "includeTransferOperations": True,
            "includeAuditTrail": True
        }
        
        response = requests.post(
            f"{BASE_URL}/api/audit/search-transfers",
            json=payload,
            headers=get_auth_headers(),
            timeout=30
        )
        
        if response.status_code == 200:
            results = response.json()
            transfers = results.get('transfers', [])
            print(f"✅ Found {len(transfers)} matching transfers")
            return transfers
        else:
            print(f"❌ Search failed: {response.status_code}")
            print(f"Response: {response.text}")
            return []
            
    except Exception as e:
        print(f"❌ Search exception: {str(e)}")
        return []

def search_fnb_alpha_robotic_transfers():
    """Search for transfers to FNB Alpha Robotic account 63132824037"""
    print("🔍 Searching for transfers to FNB Alpha Robotic account...")
    
    try:
        payload = {
            "accountNumber": "63132824037",
            "beneficiaryName": "ALPHA ROBOTIC",
            "bankName": "FNB",
            "includeAllAmounts": True
        }
        
        response = requests.post(
            f"{BASE_URL}/api/transfer/search-by-account",
            json=payload,
            headers=get_auth_headers(),
            timeout=30
        )
        
        if response.status_code == 200:
            results = response.json()
            transfers = results.get('transfers', [])
            print(f"✅ Found {len(transfers)} transfers to Alpha Robotic account")
            return transfers
        else:
            print(f"❌ Account search failed: {response.status_code}")
            return []
            
    except Exception as e:
        print(f"❌ Account search exception: {str(e)}")
        return []

def get_transfer_details(transfer_id):
    """Get detailed information about a specific transfer"""
    print(f"📋 Getting details for transfer: {transfer_id}")
    
    try:
        response = requests.get(
            f"{BASE_URL}/api/transfer/status/{transfer_id}",
            headers=get_auth_headers(),
            timeout=30
        )
        
        if response.status_code == 200:
            details = response.json()
            print("✅ Transfer details retrieved")
            return details
        else:
            print(f"❌ Details retrieval failed: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ Details exception: {str(e)}")
        return None

def search_audit_trail_for_90m():
    """Search audit trail specifically for 90M transfers"""
    print("🔍 Searching audit trail for 90M transfers...")
    
    try:
        payload = {
            "searchTerm": "90000000",
            "includeAmountSearch": True,
            "currency": "ZAR",
            "operationType": "FNB_TRANSFER"
        }
        
        response = requests.post(
            f"{BASE_URL}/api/audit/search",
            json=payload,
            headers=get_auth_headers(),
            timeout=30
        )
        
        if response.status_code == 200:
            results = response.json()
            entries = results.get('auditEntries', [])
            print(f"✅ Found {len(entries)} audit entries")
            return entries
        else:
            print(f"❌ Audit search failed: {response.status_code}")
            return []
            
    except Exception as e:
        print(f"❌ Audit search exception: {str(e)}")
        return []

def display_transfer_trace(transfers, audit_entries):
    """Display comprehensive transfer trace information"""
    print("\n" + "="*80)
    print("📊 90M ZAR FNB TRANSFER TRACE RESULTS")
    print("="*80)
    
    if transfers:
        print(f"\n💸 TRANSFER RECORDS ({len(transfers)} found):")
        for i, transfer in enumerate(transfers, 1):
            print(f"\n{i}. Transfer Details:")
            print(f"   Transfer ID: {transfer.get('transferId', 'N/A')}")
            print(f"   Amount: {transfer.get('amount', 'N/A')} {transfer.get('currency', '')}")
            print(f"   From Account: {transfer.get('fromAccount', transfer.get('sourceVault', 'N/A'))}")
            print(f"   To Account: {transfer.get('toAccount', transfer.get('destinationAccount', 'N/A'))}")
            print(f"   Beneficiary: {transfer.get('beneficiaryName', 'N/A')}")
            print(f"   Bank: {transfer.get('bankName', 'N/A')}")
            print(f"   Reference: {transfer.get('reference', 'N/A')}")
            print(f"   Status: {transfer.get('status', 'N/A')}")
            print(f"   Created: {transfer.get('createdAt', transfer.get('timestamp', 'N/A'))}")
            print(f"   Completed: {transfer.get('completedAt', 'N/A')}")
            
            transfer_id = transfer.get('transferId')
            if transfer_id:
                details = get_transfer_details(transfer_id)
                if details:
                    print(f"   SWIFT Reference: {details.get('swiftReference', 'N/A')}")
                    print(f"   Signers: {', '.join(details.get('signers', []))}")
    
    if audit_entries:
        print(f"\n📋 AUDIT TRAIL ENTRIES ({len(audit_entries)} found):")
        for i, entry in enumerate(audit_entries, 1):
            print(f"\n{i}. Audit Entry:")
            print(f"   Audit ID: {entry.get('auditId', 'N/A')}")
            print(f"   Operation: {entry.get('operation', 'N/A')}")
            print(f"   Amount: {entry.get('amount', 'N/A')}")
            print(f"   User: {entry.get('user', 'N/A')}")
            print(f"   Timestamp: {entry.get('timestamp', 'N/A')}")
            print(f"   Details: {entry.get('details', 'N/A')}")
    
    if not transfers and not audit_entries:
        print("\n❌ No 90M ZAR FNB transfers found in the system")
        print("   This could mean:")
        print("   • Transfer hasn't been executed yet")
        print("   • Transfer was executed outside the search timeframe")
        print("   • Transfer used different parameters")
        print("   • Search endpoints are not available")

def main():
    """Main function to trace 90M FNB transfer"""
    print("🚀 90M ZAR FNB Transfer Trace")
    print("=" * 50)
    print("Searching for transfers from common account to FNB account")
    print("Target: R90,000,000.00 ZAR transfer")
    print("=" * 50)
    
    transfers_by_amount = search_90m_fnb_transfers()
    transfers_by_account = search_fnb_alpha_robotic_transfers()
    audit_entries = search_audit_trail_for_90m()
    
    all_transfers = []
    all_transfers.extend(transfers_by_amount)
    all_transfers.extend(transfers_by_account)
    
    seen_ids = set()
    unique_transfers = []
    for transfer in all_transfers:
        transfer_id = transfer.get('transferId')
        if transfer_id and transfer_id not in seen_ids:
            seen_ids.add(transfer_id)
            unique_transfers.append(transfer)
        elif not transfer_id:
            unique_transfers.append(transfer)
    
    display_transfer_trace(unique_transfers, audit_entries)
    
    print(f"\n🏁 Transfer Trace Complete!")
    print(f"   Timestamp: {datetime.now().isoformat()}")
    print(f"   Total Transfers Found: {len(unique_transfers)}")
    print(f"   Total Audit Entries: {len(audit_entries)}")

if __name__ == "__main__":
    main()
