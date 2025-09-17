#!/usr/bin/env python3
"""Test LICK authentication with Azure Key Vault"""

from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
import base64
import hmac
import hashlib
import json
import uuid
from datetime import datetime

def test_azure_keyvault_access():
    """Test Azure Key Vault access for LICK HMAC key"""
    try:
        vault_name = 'koreconfigsa'
        secret_name = 'KORE-LICK-HMAC-KEY'
        kv_url = f'https://{vault_name}.vault.azure.net'
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(secret_name).value
        print(f'✅ Successfully retrieved LICK HMAC key from Azure Key Vault')
        print(f'Secret length: {len(secret_value)} characters')
        
        try:
            decoded = base64.b64decode(secret_value)
            print(f'✅ Successfully decoded as base64, length: {len(decoded)} bytes')
            return decoded
        except Exception as e:
            print(f'⚠️ Not base64 encoded: {e}')
            print(f'Using as plain string, length: {len(secret_value.encode())} bytes')
            return secret_value.encode()
            
    except Exception as e:
        print(f'❌ Failed to fetch LICK HMAC key: {e}')
        return None

def test_lick_signature_generation(key):
    """Test LICK signature generation"""
    if not key:
        print("❌ No key available for signature generation")
        return None
        
    test_payload = {"test": "connectivity", "vaultId": "test-vault"}
    body = json.dumps(test_payload, separators=(',', ':'))
    ts = str(int(datetime.utcnow().timestamp()))
    
    signing_string = body + ts
    sig_bytes = hmac.new(key, signing_string.encode(), hashlib.sha256).digest()
    sig_hex = sig_bytes.hex()
    sig_b64 = base64.b64encode(sig_bytes).decode()
    
    print(f"✅ Generated LICK signature successfully")
    print(f"Body: {body}")
    print(f"Timestamp: {ts}")
    print(f"Signing string: {signing_string}")
    print(f"Signature (hex): {sig_hex}")
    print(f"Signature (base64): {sig_b64}")
    
    return {
        "body": body,
        "timestamp": ts,
        "signature_hex": sig_hex,
        "signature_b64": sig_b64
    }

if __name__ == "__main__":
    print("🔐 Testing LICK Authentication Components")
    print("=" * 50)
    
    print("\n1. Testing Azure Key Vault Access...")
    key = test_azure_keyvault_access()
    
    print("\n2. Testing LICK Signature Generation...")
    signature_data = test_lick_signature_generation(key)
    
    if signature_data:
        print("\n✅ LICK authentication components working correctly")
    else:
        print("\n❌ LICK authentication components failed")
