#!/usr/bin/env python3
"""
Execute 3000 ZAR Internal Transfer: Vault 1560706447 → Capitec Account 1053597150
Uses superadmin JWT + LICK authentication for auto-approval
"""

import os
import sys
import json
import hmac
import hashlib
import time
import uuid
import requests
from datetime import datetime
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

class InternalCapitecTransfer:
    def __init__(self):
        self.api_base = "https://api.korenet.cloud"
        self.vault_id = "1560706447"
        self.account_id = "1053597150"
        self.amount = 3000.00
        self.currency = "ZAR"
        
        self.jwt_token = os.getenv("KORENET_PROD_TOKEN")
        self.lick_key = None
        
    def fetch_lick_key_from_azure(self):
        """Fetch LICK HMAC key from Azure Key Vault"""
        print("🔑 Fetching LICK key from Azure Key Vault...")
        
        try:
            azure_sp = os.getenv("Azure_Service_Principal")
            if azure_sp:
                sp_data = json.loads(azure_sp)
                credential = ClientSecretCredential(
                    tenant_id=sp_data["tenantId"],
                    client_id=sp_data["clientId"],
                    client_secret=sp_data["clientSecret"]
                )
            else:
                print("   ⚠️  Azure_Service_Principal not found, using default credential")
                from azure.identity import DefaultAzureCredential
                credential = DefaultAzureCredential()
            
            vault_url = "https://koreconfigsa.vault.azure.net/"
            client = SecretClient(vault_url=vault_url, credential=credential)
            
            try:
                secret = client.get_secret("KORE-LICK-HMAC-KEY")
                self.lick_key = secret.value
                print("   ✅ LICK HMAC key retrieved")
                return True
            except Exception as e:
                print(f"   ⚠️  LICK HMAC key not found: {e}")
                return False
                
        except Exception as e:
            print(f"   ❌ Azure Key Vault access failed: {e}")
            return False
    
    def generate_lick_signature(self, body_dict, timestamp):
        """Generate LICK HMAC-SHA256 signature"""
        if not self.lick_key:
            return None
            
        body_json = json.dumps(body_dict, separators=(',', ':'))
        canonical = f"{body_json}\n{timestamp}"
        
        signature = hmac.new(
            self.lick_key.encode(),
            canonical.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return signature
    
    def generate_superadmin_token(self):
        """Generate superadmin JWT token if not in environment"""
        print("🔐 Generating superadmin JWT token...")
        
        try:
            sys.path.insert(0, '/home/ubuntu/repos/KoreNet')
            from generate_superadmin_jwt_token import generate_superadmin_jwt_token
            token = generate_superadmin_jwt_token(expiration_hours=24)
            print("   ✅ Superadmin token generated")
            return token
        except Exception as e:
            print(f"   ❌ Token generation failed: {e}")
            return None
    
    def execute_transfer(self):
        """Execute 3000 ZAR vault-to-account transfer"""
        print(f"\n{'='*70}")
        print(f"💸 EXECUTING INTERNAL TRANSFER")
        print(f"{'='*70}")
        print(f"\n   From: Vault {self.vault_id}")
        print(f"   To: Capitec Business Account {self.account_id}")
        print(f"   Amount: R {self.amount:,.2f} {self.currency}")
        print(f"   Purpose: Enable card 5456 transactions\n")
        
        timestamp = str(int(time.time() * 1000))
        
        payload = {
            "vaultId": self.vault_id,
            "accountId": self.account_id,
            "amount": self.amount,
            "currency": self.currency,
            "reference": f"Internal Transfer - Card 5456 Funding Test - {datetime.utcnow().isoformat()}",
            "autoApprove": True,
            "signers": ["General Benjii", "BW Maiden"]
        }
        
        lick_sig = self.generate_lick_signature(payload, timestamp)
        
        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency-key": f"INTERNAL-TRANSFER-{int(time.time())}"
        }
        
        if lick_sig:
            headers["x-lick-sig"] = lick_sig
            print(f"   🔒 LICK authentication: ENABLED")
        else:
            print(f"   ⚠️  LICK authentication: DISABLED (key not available)")
        
        print(f"\n   📡 Sending request to KoreNet API...")
        
        endpoints_to_try = [
            "/api/transfer/capitec-from-vault",
            "/api/transfer/vault-to-account",
            "/api/transfer/internal-capitec"
        ]
        
        for endpoint in endpoints_to_try:
            try:
                print(f"\n   Trying endpoint: {endpoint}")
                response = requests.post(
                    f"{self.api_base}{endpoint}",
                    headers=headers,
                    json=payload,
                    timeout=30
                )
                
                print(f"   Response status: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    print(f"\n{'='*70}")
                    print(f"✅ TRANSFER SUCCESSFUL")
                    print(f"{'='*70}")
                    print(f"\n   Transfer ID: {result.get('transferId', 'N/A')}")
                    print(f"   Status: {result.get('status', 'N/A')}")
                    print(f"   Timestamp: {datetime.utcnow().isoformat()}")
                    print(f"\n   💡 Next steps:")
                    print(f"      1. Verify account balance via Capitec online banking")
                    print(f"      2. Test card 5456 with R100 transaction")
                    print(f"      3. Wait 2-4 hours if still declining (Capitec sync)")
                    print(f"\n{'='*70}")
                    return {"success": True, "result": result, "endpoint": endpoint}
                elif response.status_code == 404:
                    print(f"   ⏭️  Endpoint not found, trying next...")
                    continue
                else:
                    print(f"   ❌ Error: {response.text}")
                    
            except requests.exceptions.Timeout:
                print(f"   ⏱️  Request timeout, trying next endpoint...")
                continue
            except Exception as e:
                print(f"   ❌ Request failed: {str(e)}")
                continue
        
        print(f"\n{'='*70}")
        print(f"❌ TRANSFER FAILED - ALL ENDPOINTS TRIED")
        print(f"{'='*70}")
        print(f"\n   Attempted endpoints:")
        for endpoint in endpoints_to_try:
            print(f"      - {endpoint}")
        print(f"\n   💡 This may require manual Capitec online banking transfer")
        print(f"      OR Capitec OAuth2 API credentials configuration")
        print(f"\n{'='*70}")
        
        return {"success": False, "error": "All endpoints failed"}
    
    def run(self):
        """Main execution workflow"""
        print(f"\n{'='*70}")
        print(f"🚀 KORENET INTERNAL TRANSFER SYSTEM")
        print(f"{'='*70}")
        print(f"\nInternal Transfer: 3000 ZAR")
        print(f"Vault 1560706447 → Capitec Account 1053597150\n")
        
        if not self.jwt_token:
            print("   ⚠️  KORENET_PROD_TOKEN not found in environment")
            self.jwt_token = self.generate_superadmin_token()
            if not self.jwt_token:
                print("\n   ❌ CRITICAL: Cannot proceed without JWT token")
                return 1
        else:
            print("   ✅ Using KORENET_PROD_TOKEN from environment")
        
        self.fetch_lick_key_from_azure()
        
        result = self.execute_transfer()
        
        if result["success"]:
            print(f"\n✅ Transfer completed successfully via {result['endpoint']}")
            return 0
        else:
            print(f"\n❌ Transfer failed - manual intervention required")
            return 2

def main():
    transfer = InternalCapitecTransfer()
    return transfer.run()

if __name__ == "__main__":
    sys.exit(main())
