#!/usr/bin/env python3
"""
Generate Post-Payment Reports for Both Payments
Uses the actual API endpoint that exists: /api/escrow/postpaymentreport
"""

import os
import json
import time
import requests
from datetime import datetime

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
JWT_BEARER = os.getenv("JWT_BEARER", "")

PAYMENTS = [
    {
        "name": "Emirates 200M USD",
        "uetr": "3d7370bf-4401-48c2-ac35-c3e87f6e7640",
        "pid": "PID-72a721a7",
        "koreId": "72a721a7-9ae5-4304-9f5e-a8e4d857a2b3"
    },
    {
        "name": "Wells Fargo 25M USD",
        "uetr": "60ebd745-44f4-48ea-a996-2ed0f048d71d",
        "pid": "PID-KORE-WF",
        "koreId": "KORE-WF-25M-1762981102-FEAC9BC8"
    }
]

def generate_postpayment_report(payment):
    """Generate post-payment report using the actual API endpoint"""
    print(f"\n{'='*80}")
    print(f"📄 Generating Post-Payment Report: {payment['name']}")
    print(f"   UETR: {payment['uetr']}")
    print(f"   PID: {payment['pid']}")
    print(f"{'='*80}\n")
    
    headers = {
        "Authorization": f"Bearer {JWT_BEARER}",
        "Content-Type": "application/json"
    }
    
    url = f"{API_BASE_URL}/escrow/postpaymentreport"
    params = {
        "uetr": payment["uetr"],
        "pid": payment["pid"]
    }
    
    try:
        response = requests.post(url, headers=headers, params=params, timeout=60)
        
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            try:
                result = response.json()
                print(f"✅ Post-payment report generated successfully")
                print(f"Response: {json.dumps(result, indent=2)}")
                return {"success": True, "data": result}
            except:
                print(f"✅ Post-payment report generated (empty response)")
                return {"success": True, "data": {}}
        else:
            print(f"❌ Failed: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return {"success": False, "error": f"HTTP {response.status_code}"}
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return {"success": False, "error": str(e)}

def main():
    print("\n" + "="*80)
    print("🚀 GENERATING POST-PAYMENT REPORTS FOR BOTH PAYMENTS")
    print("="*80)
    print(f"API: {API_BASE_URL}")
    print(f"Payments: {len(PAYMENTS)}")
    print("="*80)
    
    if not JWT_BEARER:
        print("❌ ERROR: JWT_BEARER token not found")
        return
    
    results = []
    for payment in PAYMENTS:
        result = generate_postpayment_report(payment)
        results.append({
            "payment": payment["name"],
            "uetr": payment["uetr"],
            "result": result
        })
        time.sleep(2)
    
    output_file = f"postpayment_reports_{int(time.time())}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print("\n" + "="*80)
    print("🎉 POST-PAYMENT REPORT GENERATION COMPLETED")
    print("="*80)
    print(f"Results saved to: {output_file}")
    print("="*80 + "\n")

if __name__ == "__main__":
    main()
