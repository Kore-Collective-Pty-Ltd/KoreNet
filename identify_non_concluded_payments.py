#!/usr/bin/env python3
"""
Identify Non-Concluded Payments
Finds payments that are not 100% concluded (not on beneficiary available/usable balance)
"""

import json
import sys
import os
from datetime import datetime
from typing import List, Dict, Any

sys.path.insert(0, '/home/ubuntu/repos/KoreNet')

def check_payment_balance_availability(payment: Dict[str, Any]) -> bool:
    """
    Check if payment is on beneficiary available/usable balance
    Returns False if payment is not available to beneficiary
    """
    
    if payment.get('status') in ['pending', 'failed', 'cancelled']:
        return False
    
    if 'account_visibility' in payment:
        if not payment['account_visibility'].get('beneficiary_account_visible', True):
            return False
        if not payment['account_visibility'].get('visible_to_owner', True):
            return False
    
    if 'account_updates' in payment:
        if not payment['account_updates'].get('beneficiary_account_visible', True):
            return False
    
    if 'available_balance' in payment:
        if payment['available_balance'] == 0 or payment['available_balance'] is None:
            return False
    
    if 'source_vault' in payment:
        vault = payment['source_vault']
        if 'available_balance' in vault and vault['available_balance'] <= 0:
            return False
    
    return True

def get_non_concluded_payments() -> List[Dict[str, Any]]:
    """Get all payments that are not on beneficiary available balance"""
    
    non_concluded = []
    
    try:
        from get_payments_list import get_payment_monitoring_status
        
        print("🔍 Checking payment monitoring system...")
        status = get_payment_monitoring_status()
        
        if 'active_payments' in status:
            for payment in status['active_payments']:
                if not check_payment_balance_availability(payment):
                    non_concluded.append({
                        'payment_id': payment.get('id', payment.get('transaction_id', 'unknown')),
                        'amount': payment.get('amount', 0),
                        'currency': payment.get('currency', 'USD'),
                        'status': payment.get('status', 'unknown'),
                        'provider': payment.get('provider', 'unknown'),
                        'reason': 'Not on beneficiary available balance',
                        'balance_available': check_payment_balance_availability(payment)
                    })
        
        if 'recent_transactions' in status:
            for tx in status['recent_transactions']:
                if not check_payment_balance_availability(tx):
                    non_concluded.append({
                        'payment_id': tx.get('id', tx.get('transaction_id', 'unknown')),
                        'amount': tx.get('amount', 0),
                        'currency': tx.get('currency', 'USD'),
                        'status': tx.get('status', 'unknown'),
                        'provider': tx.get('provider', 'unknown'),
                        'reason': 'Transaction not concluded',
                        'balance_available': check_payment_balance_availability(tx)
                    })
                    
    except Exception as e:
        print(f"⚠️  Error accessing payment monitoring: {e}")
    
    try:
        if os.path.exists('consolidated_all_payments.json'):
            with open('consolidated_all_payments.json', 'r') as f:
                consolidated_data = json.load(f)
                
            for payment in consolidated_data.get('payments', []):
                if not check_payment_balance_availability(payment):
                    non_concluded.append({
                        'payment_id': payment.get('id', payment.get('transaction_id', 'unknown')),
                        'amount': payment.get('amount', 0),
                        'currency': payment.get('currency', 'USD'),
                        'status': payment.get('status', 'unknown'),
                        'provider': payment.get('provider', 'local'),
                        'reason': 'Not on beneficiary available balance',
                        'balance_available': check_payment_balance_availability(payment)
                    })
                    
    except Exception as e:
        print(f"⚠️  Error reading consolidated payments: {e}")
    
    unique_payments = {}
    for payment in non_concluded:
        pid = payment['payment_id']
        if pid not in unique_payments:
            unique_payments[pid] = payment
    
    return list(unique_payments.values())

def main():
    """Main function to identify non-concluded payments"""
    print("🎯 IDENTIFYING NON-CONCLUDED PAYMENTS")
    print("=" * 50)
    print(f"Timestamp: {datetime.utcnow().isoformat()}Z")
    print()
    
    non_concluded = get_non_concluded_payments()
    
    if non_concluded:
        print(f"📋 Found {len(non_concluded)} payments not on beneficiary available balance:")
        print()
        
        total_value = 0
        by_status = {}
        by_provider = {}
        
        for payment in non_concluded:
            status = payment['status']
            provider = payment['provider']
            amount = float(payment.get('amount', 0))
            
            print(f"• {payment['payment_id']}: {payment['currency']} {amount:,.2f} ({provider}) - {status}")
            print(f"  Reason: {payment['reason']}")
            
            total_value += amount
            by_status[status] = by_status.get(status, 0) + 1
            by_provider[provider] = by_provider.get(provider, 0) + 1
        
        print()
        print(f"💰 Total Value: ${total_value:,.2f}")
        print(f"📊 Status Breakdown: {dict(by_status)}")
        print(f"🏦 Provider Breakdown: {dict(by_provider)}")
        
        output_file = f"non_concluded_payments_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump({
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'total_count': len(non_concluded),
                'total_value_usd': total_value,
                'status_breakdown': by_status,
                'provider_breakdown': by_provider,
                'payments': non_concluded
            }, f, indent=2)
        
        print(f"💾 Saved details to: {output_file}")
        
    else:
        print("✅ No non-concluded payments found - all payments are on beneficiary available balance")
    
    return non_concluded

if __name__ == "__main__":
    main()
