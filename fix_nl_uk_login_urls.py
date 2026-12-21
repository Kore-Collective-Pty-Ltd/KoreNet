#!/usr/bin/env python3
"""
Fix NL and UK Investec login URLs and re-test connectivity.

Based on DNS testing, online.investec.nl and online.investec.co.uk do NOT exist.
All Investec regions use the same login portal: https://login.secure.investec.com
"""

import json
import requests
from datetime import datetime
from pathlib import Path

CORRECT_LOGIN_URL = "https://login.secure.investec.com"

def test_connectivity(url):
    """Test connectivity to login portal"""
    try:
        response = requests.head(url, timeout=10, allow_redirects=True)
        return {
            "success": True,
            "status_code": response.status_code,
            "url": response.url,
            "timestamp": datetime.now().isoformat()
        }
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }

def fix_account_urls(deliverables_file):
    """Fix NL and UK account URLs in deliverables JSON"""
    
    print("=" * 80)
    print("FIXING NL AND UK INVESTEC LOGIN URLS")
    print("=" * 80)
    print()
    
    with open(deliverables_file, 'r') as f:
        deliverables = json.load(f)
    
    print(f"Loaded {len(deliverables)} account deliverables")
    print()
    
    nl_uk_accounts = [d for d in deliverables if d['region'] in ['NL', 'UK']]
    print(f"Found {len(nl_uk_accounts)} NL/UK accounts to fix:")
    for acc in nl_uk_accounts:
        print(f"  - {acc['entity']} ({acc['account_number']}) - {acc['region']}")
    print()
    
    fixed_count = 0
    for deliverable in deliverables:
        if deliverable['region'] in ['NL', 'UK']:
            old_url = deliverable['welcome_pack']['online_banking']['url']
            deliverable['welcome_pack']['online_banking']['url'] = CORRECT_LOGIN_URL
            
            deliverable['online_banking_test']['online_banking_url'] = CORRECT_LOGIN_URL
            
            print(f"✓ Fixed {deliverable['entity']} ({deliverable['region']})")
            print(f"  Old: {old_url}")
            print(f"  New: {CORRECT_LOGIN_URL}")
            fixed_count += 1
    
    print()
    print(f"✓ Fixed {fixed_count} accounts")
    print()
    
    print("=" * 80)
    print("RE-TESTING CONNECTIVITY FOR NL/UK ACCOUNTS")
    print("=" * 80)
    print()
    
    print(f"Testing connectivity to {CORRECT_LOGIN_URL}...")
    connectivity = test_connectivity(CORRECT_LOGIN_URL)
    
    if connectivity['success']:
        print(f"✓ SUCCESS - Status: {connectivity['status_code']}")
        print(f"  Final URL: {connectivity['url']}")
    else:
        print(f"✗ FAILED - Error: {connectivity['error']}")
    print()
    
    for deliverable in deliverables:
        if deliverable['region'] in ['NL', 'UK']:
            if connectivity['success']:
                deliverable['online_banking_test']['connectivity_test'] = 'SUCCESS'
                deliverable['online_banking_test']['status_code'] = connectivity['status_code']
                if 'error' in deliverable['online_banking_test']:
                    del deliverable['online_banking_test']['error']
                deliverable['online_banking_test']['test_timestamp'] = connectivity['timestamp']
                deliverable['online_banking_test']['notes'] = 'Credentials provided in welcome pack - requires user activation. Portal reachable and TLS verified.'
                print(f"✓ {deliverable['entity']} ({deliverable['account_number']}) - CONNECTIVITY RESTORED")
            else:
                deliverable['online_banking_test']['connectivity_test'] = 'FAILED'
                deliverable['online_banking_test']['error'] = connectivity['error']
                deliverable['online_banking_test']['test_timestamp'] = connectivity['timestamp']
                print(f"✗ {deliverable['entity']} ({deliverable['account_number']}) - STILL FAILED")
    
    print()
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = f'comprehensive_deliverables_FIXED_{timestamp}.json'
    
    with open(output_file, 'w') as f:
        json.dump(deliverables, f, indent=2)
    
    print(f"✓ Saved updated deliverables to: {output_file}")
    print()
    
    print("=" * 80)
    print("CONNECTIVITY VALIDATION REPORT")
    print("=" * 80)
    print()
    
    success_count = sum(1 for d in deliverables if d['online_banking_test']['connectivity_test'] == 'SUCCESS')
    failed_count = sum(1 for d in deliverables if d['online_banking_test']['connectivity_test'] == 'FAILED')
    
    print(f"Total Accounts: {len(deliverables)}")
    print(f"Successful Connectivity: {success_count}/{len(deliverables)} ({success_count/len(deliverables)*100:.1f}%)")
    print(f"Failed Connectivity: {failed_count}/{len(deliverables)}")
    print()
    
    if failed_count == 0:
        print("✓ ALL ACCOUNTS NOW HAVE SUCCESSFUL CONNECTIVITY!")
    else:
        print("⚠ Some accounts still have connectivity issues:")
        for d in deliverables:
            if d['online_banking_test']['connectivity_test'] == 'FAILED':
                print(f"  - {d['entity']} ({d['account_number']}) - {d['region']}")
    
    print()
    print("=" * 80)
    print("COMPLETE!")
    print("=" * 80)
    
    return output_file, deliverables

if __name__ == '__main__':
    deliverables_file = 'comprehensive_deliverables_20251118_015136.json'
    output_file, deliverables = fix_account_urls(deliverables_file)
    
    print()
    print(f"Next steps:")
    print(f"1. Regenerate comprehensive payment documentation using: {output_file}")
    print(f"2. Update all affected account documentation")
    print(f"3. Create new master ZIP package")
