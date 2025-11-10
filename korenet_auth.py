#!/usr/bin/env python3
"""
KoreNet Authentication Module
Centralized authentication for Azure Key Vault, JWT tokens, and LICK HMAC signatures
"""

import os
import sys
import hmac
import hashlib
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

try:
    import jwt
    from azure.identity import ClientSecretCredential, DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient
except ImportError:
    print("⚠️  Required packages not installed. Installing...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pyjwt", "azure-identity", "azure-keyvault-secrets"])
    import jwt
    from azure.identity import ClientSecretCredential, DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient


class KoreNetAuth:
    """Centralized authentication for KoreNet operations"""
    
    def __init__(self, key_vault_name: str = "koreconfigsa"):
        self.key_vault_name = key_vault_name
        self.key_vault_url = f"https://{key_vault_name}.vault.azure.net"
        self.jwt_token: Optional[str] = None
        self.lick_hmac_key: Optional[str] = None
        self.cert_thumbprint: Optional[str] = None
        
        self.credential = self._get_azure_credential()
        
    def _get_azure_credential(self):
        """Get Azure credential from service principal or default"""
        client_id = os.getenv("AZURE_CLIENT_ID")
        client_secret = os.getenv("AZURE_CLIENT_SECRET")
        tenant_id = os.getenv("AZURE_TENANT_ID")
        
        if client_id and client_secret and tenant_id:
            print(f"✅ Using service principal authentication")
            return ClientSecretCredential(
                tenant_id=tenant_id,
                client_id=client_id,
                client_secret=client_secret
            )
        else:
            print(f"⚠️  Service principal not configured, using DefaultAzureCredential")
            return DefaultAzureCredential()
    
    def get_jwt_token(self, force_refresh: bool = False) -> str:
        """Get JWT token from environment, Azure Key Vault, or generate new one"""
        if self.jwt_token and not force_refresh:
            return self.jwt_token
        
        env_token = os.getenv("KORENET_PROD_TOKEN")
        if env_token:
            print("✅ Using JWT token from KORENET_PROD_TOKEN environment variable")
            self.jwt_token = env_token
            return self.jwt_token
        
        try:
            secret_client = SecretClient(vault_url=self.key_vault_url, credential=self.credential)
            
            secret_names = ["JWT-API-KEY", "JWT-SECRET-KEY", "jwt-secret", "JWT__SecretKey"]
            jwt_secret = None
            
            for secret_name in secret_names:
                try:
                    secret = secret_client.get_secret(secret_name)
                    jwt_secret = secret.value
                    print(f"✅ Retrieved JWT secret from Azure Key Vault ({secret_name})")
                    break
                except Exception:
                    continue
            
            if jwt_secret:
                payload = {
                    "sub": "korenet-orchestrator",
                    "name": "KoreNet Global Vault Orchestrator",
                    "email": "orchestrator@korenet.cloud",
                    "role": "superadmin",
                    "scopes": [
                        "korevault.write",
                        "transfers.read",
                        "transfers.write",
                        "blockchain:production",
                        "vault_admin:access",
                        "institutional:write",
                        "compliance:read",
                        "ull:broadcast"
                    ],
                    "iss": "korenet.cloud",
                    "aud": "api.korenet.cloud",
                    "iat": datetime.utcnow(),
                    "exp": datetime.utcnow() + timedelta(hours=24)
                }
                
                self.jwt_token = jwt.encode(payload, jwt_secret, algorithm="HS256")
                print("✅ Generated superadmin JWT token with enhanced permissions")
                return self.jwt_token
            else:
                raise Exception("Could not retrieve JWT secret from Azure Key Vault")
                
        except Exception as e:
            print(f"⚠️  Could not retrieve JWT from Azure Key Vault: {e}")
            raise Exception("JWT token required - please set KORENET_PROD_TOKEN environment variable or configure Azure Key Vault access")
    
    def get_lick_hmac_key(self) -> str:
        """Get LICK HMAC key from Azure Key Vault"""
        if self.lick_hmac_key:
            return self.lick_hmac_key
        
        try:
            secret_client = SecretClient(vault_url=self.key_vault_url, credential=self.credential)
            secret = secret_client.get_secret("KORE-LICK-HMAC-KEY")
            self.lick_hmac_key = secret.value
            print("✅ Retrieved LICK HMAC key from Azure Key Vault")
            return self.lick_hmac_key
        except Exception as e:
            print(f"⚠️  Could not retrieve LICK HMAC key: {e}")
            return None
    
    def generate_lick_signature(self, payload: Dict[str, Any]) -> str:
        """Generate LICK HMAC signature for high-value operations"""
        if not self.lick_hmac_key:
            self.get_lick_hmac_key()
        
        if not self.lick_hmac_key:
            return None
        
        payload_str = json.dumps(payload, sort_keys=True)
        signature = hmac.new(
            self.lick_hmac_key.encode(),
            payload_str.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return signature
    
    def get_auth_headers(self, payload: Optional[Dict[str, Any]] = None, use_lick: bool = False) -> Dict[str, str]:
        """Get authentication headers for API requests"""
        headers = {
            "Authorization": f"Bearer {self.get_jwt_token()}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "global-vault-orchestrator/v1.0"
        }
        
        if use_lick and payload:
            lick_signature = self.generate_lick_signature(payload)
            if lick_signature:
                headers["X-LICK-Signature"] = lick_signature
        
        if self.cert_thumbprint:
            headers["X-Cert-Thumbprint"] = self.cert_thumbprint
        
        return headers
    
    def test_authentication(self, api_base_url: str = "https://api.korenet.cloud") -> bool:
        """Test authentication with a simple API call"""
        import requests
        
        try:
            headers = self.get_auth_headers()
            response = requests.get(
                f"{api_base_url}/api/vault/all",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                print(f"✅ Authentication successful - API accessible")
                return True
            elif response.status_code == 401 or response.status_code == 403:
                print(f"❌ Authentication failed - Status {response.status_code}")
                print(f"   Response: {response.text[:200]}")
                return False
            else:
                print(f"⚠️  Unexpected response - Status {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Authentication test failed: {e}")
            return False


def main():
    """Test authentication module"""
    print("="*80)
    print("🔐 KORENET AUTHENTICATION MODULE TEST")
    print("="*80)
    
    auth = KoreNetAuth()
    
    print("\n📋 Testing JWT token retrieval...")
    try:
        token = auth.get_jwt_token()
        print(f"✅ JWT Token: {token[:50]}...")
    except Exception as e:
        print(f"❌ Failed: {e}")
        return 1
    
    print("\n📋 Testing LICK HMAC key retrieval...")
    try:
        lick_key = auth.get_lick_hmac_key()
        if lick_key:
            print(f"✅ LICK Key: {lick_key[:20]}...")
        else:
            print("⚠️  LICK key not available (optional)")
    except Exception as e:
        print(f"⚠️  LICK key retrieval failed: {e}")
    
    print("\n📋 Testing API authentication...")
    if auth.test_authentication():
        print("\n✅ Authentication module working correctly!")
        return 0
    else:
        print("\n❌ Authentication test failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
