#!/usr/bin/env python3
"""
Test LICK Authentication with All Key Variations
-------------------------------------------------
This script tests LICK authentication with:
1. Global key: KORE-LICK-HMAC-KEY
2. Signer-specific key: LICK-KEY-BRYAN-MAIDEN
3. Both with verbose logging for server-side comparison
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import uuid
import requests
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from azure.keyvault.secrets import SecretClient

VAULT_NAME = "koreconfigsa"
API_BASE_URL = "https://api.korenet.cloud/api"

def fetch_azure_credentials():
    """Fetch Azure credentials from environment"""
    try:
        azure_sp = os.getenv("Azure_Service_Principal")
        if azure_sp:
            sp_data = json.loads(azure_sp)
            return ClientSecretCredential(
                tenant_id=sp_data["tenantId"],
                client_id=sp_data["clientId"],
                client_secret=sp_data["clientSecret"],
            )
        else:
            return DefaultAzureCredential()
    except Exception as e:
        print(f"✗ Failed to fetch Azure credentials: {e}")
        return None

def fetch_secret(credential, secret_name):
    """Fetch secret from Azure Key Vault"""
    try:
        kv_url = f"https://{VAULT_NAME}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=credential)
        secret_value = client.get_secret(secret_name).value
        print(f"✓ Retrieved secret: {secret_name}")
        return secret_value
    except Exception as e:
        print(f"✗ Failed to fetch secret {secret_name}: {e}")
        return None

def generate_lick_signature(body, timestamp, key_bytes):
    """Generate LICK HMAC-SHA256 signature"""
    try:
        # Parse and re-serialize to match C# canonicalization
        body_obj = json.loads(body)
        canonical = json.dumps(body_obj, separators=(',', ':'), ensure_ascii=False)
        
        # C# JsonSerializer escapes these characters
        canonical = canonical.replace('+', '\\u002B')
        canonical = canonical.replace('<', '\\u003C')
        canonical = canonical.replace('>', '\\u003E')
        canonical = canonical.replace('&', '\\u0026')
        canonical = canonical.replace("'", '\\u0027')
    except:
        canonical = body.strip()

    # Message format: canonical + "\n" + timestamp
    message = f"{canonical}\n{timestamp}"
    
    # HMACSHA256 with hex encoding (lowercase)
    signature_bytes = hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256).digest()
    return signature_bytes.hex().lower(), canonical, message

def test_lick_with_key(jwt_token, key_name, key_value, signer_id):
    """Test LICK authentication with a specific key"""
    print("\n" + "=" * 80)
    print(f"TESTING WITH KEY: {key_name}")
    print(f"SIGNER ID: {signer_id}")
    print("=" * 80)
    
    # Try base64 decode first (matching C# LickKeyService.cs)
    try:
        key_bytes = base64.b64decode(key_value)
        key_encoding = "base64"
        print(f"✓ Key decoded as base64 ({len(key_bytes)} bytes)")
    except:
        key_bytes = key_value.encode("utf-8")
        key_encoding = "utf-8"
        print(f"✓ Key encoded as UTF-8 ({len(key_bytes)} bytes)")
    
    # Minimal test payload
    payload = {
        "IoltaAccount": {
            "AccountName": "Test Account",
            "Bank": "Capitec Bank Limited",
            "AccountNumber": "1053597150",
            "RoutingNumber": "470010",
            "AchNumber": "470010",
            "SwiftCode": "CABLZAJJ",
            "Address": {
                "Street": "1 Quantum Street",
                "City": "Stellenbosch",
                "State": "Western Cape",
                "PostalCode": "7600",
                "Country": "ZA"
            }
        },
        "IoltaCreditLineAmount": 1000000000.0,
        "IoltaCreditLineCurrency": "ZAR"
    }
    
    # Use Unix milliseconds for timestamp
    timestamp = str(int(time.time() * 1000))
    body_compact = json.dumps(payload, separators=(",", ":"))
    signature, canonical, message = generate_lick_signature(body_compact, timestamp, key_bytes)
    
    print(f"\n📊 DIAGNOSTIC INFORMATION:")
    print(f"   Key Name: {key_name}")
    print(f"   Key Encoding: {key_encoding}")
    print(f"   Key Length: {len(key_bytes)} bytes")
    print(f"   Key First 16 bytes (hex): {key_bytes[:16].hex()}")
    print(f"   Signer ID: {signer_id}")
    print(f"   Timestamp: {timestamp}")
    print(f"   Canonical Body Length: {len(canonical)} chars")
    print(f"   Canonical Body (first 200 chars): {canonical[:200]}")
    print(f"   Message Length: {len(message)} chars")
    print(f"   Signature: {signature}")
    print(f"   Signature (first 32 chars): {signature[:32]}...")
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-lick-signer": signer_id,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "credit-facility-orchestrator",
        "idempotency-key": f"TEST-LICK-{int(time.time())}",
        "audit_tags": "test,lick-debug",
    }
    
    print(f"\n📤 REQUEST:")
    print(f"   URL: {API_BASE_URL}/credit-facilities/register-and-fund")
    print(f"   Headers:")
    for k, v in headers.items():
        if k == "Authorization":
            print(f"      {k}: Bearer {jwt_token[:20]}...")
        else:
            print(f"      {k}: {v}")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/credit-facilities/register-and-fund",
            json=payload,
            headers=headers,
            timeout=30,
        )
        
        print(f"\n📥 RESPONSE:")
        print(f"   Status Code: {response.status_code}")
        print(f"   Response Body: {response.text[:500]}")
        
        if response.status_code == 200:
            print(f"\n✓✓✓ SUCCESS! This key works! ✓✓✓")
            return True
        else:
            print(f"\n✗ Failed with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"\n✗ Request failed: {e}")
        return False

def main():
    print("=" * 80)
    print("LICK AUTHENTICATION KEY VARIATION TEST")
    print("=" * 80)
    
    # Fetch Azure credentials
    credential = fetch_azure_credentials()
    if not credential:
        print("✗ Failed to fetch Azure credentials")
        return
    
    # Fetch JWT secret and generate token
    jwt_secret = fetch_secret(credential, "jwt-secret")
    if not jwt_secret:
        print("✗ Failed to fetch JWT secret")
        return
    
    import jwt as pyjwt
    jwt_payload = {
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "Bryan Maiden",
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,transfer:execute,vault_admin:access,credit_facility:activate,ull:broadcast,settlement:execute,superadmin",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(time.time()),
        "exp": int(time.time()) + 86400,
        "nbf": int(time.time()),
    }
    jwt_token = pyjwt.encode(jwt_payload, jwt_secret, algorithm="HS256")
    print(f"✓ Generated JWT token")
    
    # Fetch both LICK keys
    global_key = fetch_secret(credential, "KORE-LICK-HMAC-KEY")
    signer_key = fetch_secret(credential, "LICK-KEY-BRYAN-MAIDEN")
    
    if not global_key and not signer_key:
        print("✗ Failed to fetch any LICK keys")
        return
    
    results = []
    
    # Test 1: Global key with credit-facility-orchestrator signer
    if global_key:
        success = test_lick_with_key(
            jwt_token,
            "KORE-LICK-HMAC-KEY",
            global_key,
            "credit-facility-orchestrator"
        )
        results.append(("Global key + credit-facility-orchestrator", success))
    
    # Test 2: Global key with bryan-maiden signer
    if global_key:
        success = test_lick_with_key(
            jwt_token,
            "KORE-LICK-HMAC-KEY",
            global_key,
            "bryan-maiden"
        )
        results.append(("Global key + bryan-maiden", success))
    
    # Test 3: Signer-specific key with bryan-maiden signer
    if signer_key:
        success = test_lick_with_key(
            jwt_token,
            "LICK-KEY-BRYAN-MAIDEN",
            signer_key,
            "bryan-maiden"
        )
        results.append(("Signer-specific key + bryan-maiden", success))
    
    # Test 4: Signer-specific key with credit-facility-orchestrator signer
    if signer_key:
        success = test_lick_with_key(
            jwt_token,
            "LICK-KEY-BRYAN-MAIDEN",
            signer_key,
            "credit-facility-orchestrator"
        )
        results.append(("Signer-specific key + credit-facility-orchestrator", success))
    
    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    for test_name, success in results:
        status = "✓ SUCCESS" if success else "✗ FAILED"
        print(f"{status}: {test_name}")
    
    if any(success for _, success in results):
        print("\n✓✓✓ At least one key combination works! ✓✓✓")
    else:
        print("\n✗✗✗ All key combinations failed ✗✗✗")
        print("\nThis suggests the issue is NOT with key selection, but either:")
        print("1. Production environment has KORE_LICK_HMAC_KEY env var set differently")
        print("2. Deployed API is on a different version without the bypass logic")
        print("3. Request body serialization differs from what controller expects")
        print("\nRecommendation: Pivot to omniversal/Fabric execution approach")

if __name__ == "__main__":
    main()
