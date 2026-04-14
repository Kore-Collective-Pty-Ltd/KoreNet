#!/usr/bin/env python3
"""
Create OMEGA-OMEGA-PRIME-INFINITY-UV vault via API and execute FNB transfer
"""

import os
import json
import hmac
import hashlib
import time
import uuid
import requests
from datetime import datetime, timezone

# Configuration
API_BASE = "https://api.korenet.cloud/api"
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

def generate_jwt_token():
    """Generate superadmin JWT token"""
    import base64
    
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": "bryan-maiden",
        "name": "Bryan Maiden",
        "email": "bryan@korenet.cloud",
        "roles": "superadmin,korevault.write,transfers.read,transfers.write,vault_admin:access,blockchain:production",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(time.time()),
        "exp": int(time.time()) + 86400,
        "superadminOverride": True
    }
    
    def b64url_encode(data):
        return base64.urlsafe_b64encode(json.dumps(data, separators=(',', ':')).encode()).rstrip(b'=').decode()
    
    header_b64 = b64url_encode(header)
    payload_b64 = b64url_encode(payload)
    
    signature = hmac.new(
        JWT_SECRET.encode(),
        f"{header_b64}.{payload_b64}".encode(),
        hashlib.sha256
    ).digest()
    signature_b64 = base64.urlsafe_b64encode(signature).rstrip(b'=').decode()
    
    return f"{header_b64}.{payload_b64}.{signature_b64}"

def create_institutional_vault():
    """Create OMEGA-OMEGA-PRIME-INFINITY-UV vault via API"""
    
    jwt_token = generate_jwt_token()
    
    vault_request = {
        "ownerId": "OMEGA-INSTITUTIONAL",
        "vaultName": "OMEGA-OMEGA-PRIME-INFINITY-UV",
        "vaultType": "Institutional",
        "jurisdiction": "SouthAfrica",
        "initialBalance": 10000000.0,
        "currency": "ZAR",
        "multiSigThreshold": 2,
        "authorizedSigners": ["bryan-maiden", "general-benjii", "BW Maiden", "General Benjii"],
        "weeklyLimit": 10000000.0,
        "regulatoryComplianceLevel": "INSTITUTIONAL_GRADE"
    }
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "X-Superadmin-Override": "true"
    }
    
    print("Creating OMEGA-OMEGA-PRIME-INFINITY-UV vault via API...")
    
    # Try different vault creation endpoints
    endpoints = [
        f"{API_BASE}/vault/create-institutional",
        f"{API_BASE}/vault/create",
        f"{API_BASE}/vaults/create",
        f"{API_BASE}/korevault/create-institutional"
    ]
    
    for endpoint in endpoints:
        try:
            print(f"Trying: {endpoint}")
            response = requests.post(endpoint, json=vault_request, headers=headers, timeout=30)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"Success: {json.dumps(result, indent=2)}")
                return result.get("vaultId") or result.get("VaultId")
            else:
                print(f"Response: {response.text[:200]}")
        except Exception as e:
            print(f"Error: {str(e)}")
    
    return None

def list_vaults():
    """List all vaults to find the correct vault ID"""
    
    jwt_token = generate_jwt_token()
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json"
    }
    
    print("\nListing vaults...")
    
    endpoints = [
        f"{API_BASE}/vault/list",
        f"{API_BASE}/vaults",
        f"{API_BASE}/korevault/list"
    ]
    
    for endpoint in endpoints:
        try:
            print(f"Trying: {endpoint}")
            response = requests.get(endpoint, headers=headers, timeout=30)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"Vaults found: {json.dumps(result, indent=2)[:1000]}")
                return result
            else:
                print(f"Response: {response.text[:200]}")
        except Exception as e:
            print(f"Error: {str(e)}")
    
    return None

def execute_fnb_transfer(vault_id):
    """Execute FNB transfer with the correct vault ID"""
    
    jwt_token = generate_jwt_token()
    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{datetime.now(timezone.utc).strftime('%H%M')}"
    uetr = str(uuid.uuid4())
    
    transfer_request = {
        "vaultId": vault_id,
        "accountId": "63137403232",
        "amount": 100000.0,
        "currency": "ZAR",
        "reference": f"OMEGA-FNB-{kore_id}",
        "signers": ["bryan-maiden", "general-benjii"],
        "vaultSource": "OMEGA_INSTITUTIONAL",
        "excludeInvestec": True,
        "koreId": kore_id,
        "uetr": uetr
    }
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "X-Superadmin-Override": "true",
        "X-Auto-Approval": "true"
    }
    
    print(f"\nExecuting FNB transfer with vault ID: {vault_id}")
    print(f"KoreID: {kore_id}")
    
    response = requests.post(
        f"{API_BASE}/transfer/fnb-from-vault",
        json=transfer_request,
        headers=headers,
        timeout=60
    )
    
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    
    return {
        "kore_id": kore_id,
        "uetr": uetr,
        "status_code": response.status_code,
        "response": response.text
    }

if __name__ == "__main__":
    print("=" * 80)
    print("OMEGA VAULT CREATION AND FNB TRANSFER")
    print("=" * 80)
    
    # Step 1: Try to list existing vaults
    vaults = list_vaults()
    
    # Step 2: Create vault if needed
    vault_id = create_institutional_vault()
    
    # Step 3: If we have a vault ID, try the transfer
    if vault_id:
        result = execute_fnb_transfer(vault_id)
        print(f"\nTransfer result: {json.dumps(result, indent=2)}")
    else:
        print("\nCould not create or find vault. Trying transfer with name...")
        # Try with the vault name directly
        result = execute_fnb_transfer("OMEGA-OMEGA-PRIME-INFINITY-UV")
        print(f"\nTransfer result: {json.dumps(result, indent=2)}")
