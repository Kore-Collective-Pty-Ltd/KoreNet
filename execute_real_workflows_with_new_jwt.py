#!/usr/bin/env python3
"""
Execute Real Workflows with New JWT Token
Uses the correct JWT secret from Azure Key Vault
"""

import os
import json
import time
import uuid
import hmac
import hashlib
import requests
import jwt as pyjwt
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any

# Generate new JWT token with correct secret
JWT_SECRET = os.getenv("JWT_SECRET")
ISSUER = "korenet.cloud"
AUDIENCE = "api.korenet.cloud"

def generate_jwt_token():
    """Generate superadmin JWT token with correct secret"""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "superadmin",
        "email": "bryan@korechain.cloud",
        "name": "Bryan Maiden",
        "roles": "korevault.write,transfers.read,transfers.write,vault:create,transfer:execute,blockchain:production,pdf.view,korevault.read",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=365)).timestamp()),
        "nbf": int(now.timestamp())
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")

# Configuration
API_BASE_URL = "https://api.korenet.cloud/api"
JWT_BEARER = generate_jwt_token()
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

print(f"Generated new JWT token: {JWT_BEARER[:50]}...")

# Payment configurations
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
        elif response.status_code == 401:
            print(f"❌ Authentication failed: {response.text}")
            return {"success": False, "error": f"HTTP 401 - {response.text}"}
        else:
            print(f"❌ Failed: HTTP {response.status_code}")
            print(f"Response: {response.text}")
            return {"success": False, "error": f"HTTP {response.status_code}"}
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return {"success": False, "error": str(e)}

def main():
    print("\n" + "="*80)
    print("🚀 EXECUTING REAL WORKFLOWS WITH NEW JWT TOKEN")
    print("="*80)
    print(f"API: {API_BASE_URL}")
    print(f"JWT Token: {JWT_BEARER[:50]}...")
    print(f"Payments: {len(PAYMENTS)}")
    print("="*80)
    
    results = []
    for payment in PAYMENTS:
        result = generate_postpayment_report(payment)
        results.append({
            "payment": payment["name"],
            "uetr": payment["uetr"],
            "result": result
        })
        time.sleep(2)
    
    output_file = f"real_workflows_new_jwt_{int(time.time())}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print("\n" + "="*80)
    print("🎉 WORKFLOW EXECUTION COMPLETED")
    print("="*80)
    print(f"Results saved to: {output_file}")
    
    # Summary
    successful = len([r for r in results if r["result"].get("success")])
    print(f"Successful: {successful}/{len(results)}")
    print("="*80 + "\n")
    
    return results

if __name__ == "__main__":
    main()
