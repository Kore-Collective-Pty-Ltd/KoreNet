#!/usr/bin/env python3
"""
Fetch KORE-LICK-HMAC-KEY from Azure Key Vault (koreconfigsa)
Uses Azure Service Principal credentials from environment
"""

import os
import sys
import json

try:
    from azure.identity import ClientSecretCredential
    from azure.keyvault.secrets import SecretClient
except ImportError:
    print("ERROR: Azure SDK not installed. Installing...", file=sys.stderr)
    os.system("pip3 install azure-identity azure-keyvault-secrets")
    from azure.identity import ClientSecretCredential
    from azure.keyvault.secrets import SecretClient

def fetch_lick_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    
    azure_sp_json = os.getenv("Azure_Service_Principal")
    if not azure_sp_json:
        print("ERROR: Azure_Service_Principal environment variable not set", file=sys.stderr)
        return None
    
    try:
        azure_sp = json.loads(azure_sp_json)
        tenant_id = azure_sp.get("tenantId")
        client_id = azure_sp.get("clientId")
        client_secret = azure_sp.get("clientSecret")
        
        if not all([tenant_id, client_id, client_secret]):
            print("ERROR: Missing required fields in Azure_Service_Principal", file=sys.stderr)
            return None
        
        print(f"✓ Parsed Azure Service Principal credentials", file=sys.stderr)
        print(f"  Tenant ID: {tenant_id[:8]}...", file=sys.stderr)
        print(f"  Client ID: {client_id[:8]}...", file=sys.stderr)
        
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse Azure_Service_Principal JSON: {e}", file=sys.stderr)
        return None
    
    vault_url = "https://koreconfigsa.vault.azure.net/"
    
    try:
        print(f"✓ Connecting to Azure Key Vault: {vault_url}", file=sys.stderr)
        credential = ClientSecretCredential(
            tenant_id=tenant_id,
            client_id=client_id,
            client_secret=client_secret
        )
        
        client = SecretClient(vault_url=vault_url, credential=credential)
        
        print(f"✓ Fetching secret: KORE-LICK-HMAC-KEY", file=sys.stderr)
        secret = client.get_secret("KORE-LICK-HMAC-KEY")
        
        print(f"✓ Successfully retrieved LICK HMAC key", file=sys.stderr)
        print(f"  Key length: {len(secret.value)} characters", file=sys.stderr)
        
        return secret.value
        
    except Exception as e:
        print(f"ERROR: Failed to fetch secret from Azure Key Vault: {e}", file=sys.stderr)
        return None

if __name__ == "__main__":
    lick_key = fetch_lick_key()
    
    if lick_key:
        print(f"export KORE_LICK_HMAC_KEY='{lick_key}'")
        sys.exit(0)
    else:
        print("ERROR: Failed to fetch LICK HMAC key", file=sys.stderr)
        sys.exit(1)
