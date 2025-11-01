#!/usr/bin/env python3
"""
Check KoreNet vault ledger to verify if $2B USD moved out
"""
import os
import sys
import json
import requests
import jwt
from datetime import datetime, timedelta
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE_URL = "https://api.korenet.cloud"
VAULT_ID = "KoreNet-Treasury-Primary"
TRANSACTION_ID = "01112502/01140001-840c-0a1b-03e8-00010e3d41c0"

def generate_jwt(secret_key: str) -> str:
    """Generate JWT token"""
    now = datetime.utcnow()
    payload = {
        "sub": "superadmin",
        "name": "KoreNet Superadmin",
        "email": "superadmin@korenet.cloud",
        "role": "superadmin",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "exp": now + timedelta(hours=24),
        "nbf": now
    }
    return jwt.encode(payload, secret_key, algorithm="HS256")

def check_vault_balance():
    """Check vault balance"""
    jwt_secret = os.getenv("JWT_API_KEY")
    if not jwt_secret:
        print("✗ Error: JWT_API_KEY environment variable must be set")
        return None
    
    jwt_token = generate_jwt(jwt_secret)
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json"
    }
    
    print(f"Checking vault balance for: {VAULT_ID}")
    print("=" * 80)
    
    # Try multiple endpoints
    endpoints = [
        f"/api/vault/{VAULT_ID}/balance",
        f"/api/vault/balance/{VAULT_ID}",
        f"/api/vaults/{VAULT_ID}",
        f"/api/vault/{VAULT_ID}"
    ]
    
    for endpoint in endpoints:
        try:
            url = f"{API_BASE_URL}{endpoint}"
            print(f"\nTrying: {url}")
            response = requests.get(url, headers=headers, timeout=30, verify=False)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                print(f"✓ Response: {response.text[:500]}")
                return response.json()
            else:
                print(f"Response: {response.text[:200]}")
        except Exception as e:
            print(f"Error: {e}")
    
    return None

def check_vault_transactions():
    """Check vault transaction history"""
    jwt_secret = os.getenv("JWT_API_KEY")
    if not jwt_secret:
        return None
    
    jwt_token = generate_jwt(jwt_secret)
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json"
    }
    
    print(f"\n\nChecking vault transactions for: {VAULT_ID}")
    print("=" * 80)
    
    endpoints = [
        f"/api/vault/{VAULT_ID}/transactions",
        f"/api/vault/{VAULT_ID}/history",
        f"/api/transactions?vaultId={VAULT_ID}",
        f"/api/vault/transactions/{VAULT_ID}"
    ]
    
    for endpoint in endpoints:
        try:
            url = f"{API_BASE_URL}{endpoint}"
            print(f"\nTrying: {url}")
            response = requests.get(url, headers=headers, timeout=30, verify=False)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                print(f"✓ Response: {response.text[:500]}")
                return response.json()
            else:
                print(f"Response: {response.text[:200]}")
        except Exception as e:
            print(f"Error: {e}")
    
    return None

def check_transaction_by_id():
    """Check specific transaction by ID"""
    jwt_secret = os.getenv("JWT_API_KEY")
    if not jwt_secret:
        return None
    
    jwt_token = generate_jwt(jwt_secret)
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json"
    }
    
    print(f"\n\nChecking transaction: {TRANSACTION_ID}")
    print("=" * 80)
    
    endpoints = [
        f"/api/transaction/{TRANSACTION_ID}",
        f"/api/transactions/{TRANSACTION_ID}",
        f"/api/payment/{TRANSACTION_ID}",
        f"/api/escrow/{TRANSACTION_ID}"
    ]
    
    for endpoint in endpoints:
        try:
            url = f"{API_BASE_URL}{endpoint}"
            print(f"\nTrying: {url}")
            response = requests.get(url, headers=headers, timeout=30, verify=False)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                print(f"✓ Response: {response.text[:500]}")
                return response.json()
            else:
                print(f"Response: {response.text[:200]}")
        except Exception as e:
            print(f"Error: {e}")
    
    return None

def check_swift_mt103():
    """Check if SWIFT MT103 was generated"""
    jwt_secret = os.getenv("JWT_API_KEY")
    if not jwt_secret:
        return None
    
    jwt_token = generate_jwt(jwt_secret)
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json"
    }
    
    print(f"\n\nChecking SWIFT MT103 for transaction: {TRANSACTION_ID}")
    print("=" * 80)
    
    endpoints = [
        f"/api/swift/mt103/{TRANSACTION_ID}",
        f"/api/swift/{TRANSACTION_ID}",
        f"/api/payment/{TRANSACTION_ID}/swift"
    ]
    
    for endpoint in endpoints:
        try:
            url = f"{API_BASE_URL}{endpoint}"
            print(f"\nTrying: {url}")
            response = requests.get(url, headers=headers, timeout=30, verify=False)
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                print(f"✓ Response: {response.text[:500]}")
                return response.json()
            else:
                print(f"Response: {response.text[:200]}")
        except Exception as e:
            print(f"Error: {e}")
    
    return None

if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("KORENET VAULT LEDGER VERIFICATION")
    print("=" * 80)
    print(f"Vault ID: {VAULT_ID}")
    print(f"Transaction ID: {TRANSACTION_ID}")
    print(f"Expected Debit: $2,000,000,000.00 USD")
    print("=" * 80)
    
    vault_balance = check_vault_balance()
    vault_transactions = check_vault_transactions()
    transaction_details = check_transaction_by_id()
    swift_mt103 = check_swift_mt103()
    
    print("\n\n" + "=" * 80)
    print("VERIFICATION SUMMARY")
    print("=" * 80)
    print(f"Vault Balance Retrieved: {'✓ YES' if vault_balance else '✗ NO'}")
    print(f"Vault Transactions Retrieved: {'✓ YES' if vault_transactions else '✗ NO'}")
    print(f"Transaction Details Retrieved: {'✓ YES' if transaction_details else '✗ NO'}")
    print(f"SWIFT MT103 Retrieved: {'✓ YES' if swift_mt103 else '✗ NO'}")
    print("=" * 80)
