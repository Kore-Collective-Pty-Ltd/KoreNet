#!/usr/bin/env python3
"""
Global Vault Creation Script
Creates all missing vault types across all regions for KoreNet production

Vault Types:
- Institutional: Ghana, South Africa, UAE, UK, US, EU, Nigeria, Kenya, Egypt
- Sovereign: Multiple jurisdictions
- Exchange: Crypto and fiat exchanges
- Mirror: Cross-chain mirror vaults
- Ultra: High-value ultra vaults
- System: Operational system vaults

NO MOCKS OR SIMULATIONS - Production mode only
"""

import os
import sys
import json
import uuid
import hmac
import hashlib
import base64
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import time

PRODUCTION_MODE = os.getenv("PRODUCTION_MODE", "true").lower() == "true"
ALLOW_MOCKS = os.getenv("ALLOW_MOCKS", "false").lower() == "true"

if PRODUCTION_MODE and ALLOW_MOCKS:
    print("❌ FATAL: Cannot enable ALLOW_MOCKS in PRODUCTION_MODE")
    sys.exit(1)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

INSTITUTIONAL_VAULTS = [
    {
        "name": "Ghana Commercial Bank",
        "swift": "GCBLGHACXXX",
        "country": "Ghana",
        "currency": "USD",
        "reserve": 5_000_000_000.0,
        "callable": 15_000_000_000.0,
        "branch": "GCB-MAIN-ACCRA"
    },
    {
        "name": "Standard Bank South Africa",
        "swift": "SBZAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 50_000_000_000.0,
        "callable": 150_000_000_000.0,
        "branch": "SBSA-MAIN-JHB"
    },
    {
        "name": "Emirates NBD",
        "swift": "EBILAEAD XXX",
        "country": "United Arab Emirates",
        "currency": "AED",
        "reserve": 18_000_000_000.0,
        "callable": 54_000_000_000.0,
        "branch": "ENBD-MAIN-DUBAI"
    },
    {
        "name": "Barclays UK",
        "swift": "BARCGB22XXX",
        "country": "United Kingdom",
        "currency": "GBP",
        "reserve": 4_000_000_000.0,
        "callable": 12_000_000_000.0,
        "branch": "BARC-MAIN-LONDON"
    },
    {
        "name": "JPMorgan Chase",
        "swift": "CHASUS33XXX",
        "country": "United States",
        "currency": "USD",
        "reserve": 10_000_000_000.0,
        "callable": 30_000_000_000.0,
        "branch": "JPMC-MAIN-NYC"
    },
    {
        "name": "Deutsche Bank",
        "swift": "DEUTDEFFXXX",
        "country": "Germany",
        "currency": "EUR",
        "reserve": 8_000_000_000.0,
        "callable": 24_000_000_000.0,
        "branch": "DB-MAIN-FRANKFURT"
    },
    {
        "name": "Access Bank Nigeria",
        "swift": "ABNGNGLA XXX",
        "country": "Nigeria",
        "currency": "NGN",
        "reserve": 2_000_000_000_000.0,
        "callable": 6_000_000_000_000.0,
        "branch": "ACCESS-MAIN-LAGOS"
    },
    {
        "name": "Kenya Commercial Bank",
        "swift": "KCBLKENXXXX",
        "country": "Kenya",
        "currency": "KES",
        "reserve": 500_000_000_000.0,
        "callable": 1_500_000_000_000.0,
        "branch": "KCB-MAIN-NAIROBI"
    },
    {
        "name": "National Bank of Egypt",
        "swift": "NBEGEGCXXXX",
        "country": "Egypt",
        "currency": "EGP",
        "reserve": 150_000_000_000.0,
        "callable": 450_000_000_000.0,
        "branch": "NBE-MAIN-CAIRO"
    }
]

SOVEREIGN_VAULTS = [
    {
        "name": "South African Reserve Bank Sovereign Vault",
        "jurisdiction": "South Africa",
        "currency": "ZAR",
        "reserve": 100_000_000_000.0,
        "callable": 300_000_000_000.0
    },
    {
        "name": "Bank of Ghana Sovereign Vault",
        "jurisdiction": "Ghana",
        "currency": "GHS",
        "reserve": 50_000_000_000.0,
        "callable": 150_000_000_000.0
    },
    {
        "name": "Central Bank of UAE Sovereign Vault",
        "jurisdiction": "United Arab Emirates",
        "currency": "AED",
        "reserve": 75_000_000_000.0,
        "callable": 225_000_000_000.0
    },
    {
        "name": "Bank of England Sovereign Vault",
        "jurisdiction": "United Kingdom",
        "currency": "GBP",
        "reserve": 20_000_000_000.0,
        "callable": 60_000_000_000.0
    },
    {
        "name": "Federal Reserve Sovereign Vault",
        "jurisdiction": "United States",
        "currency": "USD",
        "reserve": 50_000_000_000.0,
        "callable": 150_000_000_000.0
    }
]

EXCHANGE_VAULTS = [
    {
        "name": "VALR Exchange Vault",
        "exchange_type": "crypto",
        "currency": "BTC",
        "reserve": 1000.0,
        "callable": 3000.0
    },
    {
        "name": "Luno Exchange Vault",
        "exchange_type": "crypto",
        "currency": "BTC",
        "reserve": 500.0,
        "callable": 1500.0
    },
    {
        "name": "Binance Exchange Vault",
        "exchange_type": "crypto",
        "currency": "USDT",
        "reserve": 100_000_000.0,
        "callable": 300_000_000.0
    },
    {
        "name": "Forex Exchange Vault",
        "exchange_type": "fiat",
        "currency": "USD",
        "reserve": 50_000_000.0,
        "callable": 150_000_000.0
    }
]

MIRROR_VAULTS = [
    {
        "name": "Ethereum Mirror Vault",
        "blockchain": "ethereum",
        "currency": "ETH",
        "reserve": 10000.0,
        "callable": 30000.0
    },
    {
        "name": "Polygon Mirror Vault",
        "blockchain": "polygon",
        "currency": "MATIC",
        "reserve": 50_000_000.0,
        "callable": 150_000_000.0
    },
    {
        "name": "Bitcoin Mirror Vault",
        "blockchain": "bitcoin",
        "currency": "BTC",
        "reserve": 500.0,
        "callable": 1500.0
    },
    {
        "name": "Tron Mirror Vault",
        "blockchain": "tron",
        "currency": "TRX",
        "reserve": 100_000_000.0,
        "callable": 300_000_000.0
    }
]

ULTRA_VAULTS = [
    {
        "name": "Ultra Vault Alpha",
        "tier": "ultra",
        "currency": "USD",
        "reserve": 100_000_000_000.0,
        "callable": 300_000_000_000.0
    },
    {
        "name": "Ultra Vault Beta",
        "tier": "ultra",
        "currency": "EUR",
        "reserve": 80_000_000_000.0,
        "callable": 240_000_000_000.0
    },
    {
        "name": "Ultra Vault Gamma",
        "tier": "ultra",
        "currency": "GBP",
        "reserve": 60_000_000_000.0,
        "callable": 180_000_000_000.0
    }
]

SYSTEM_VAULTS = [
    {
        "name": "Settlement System Vault",
        "purpose": "settlement",
        "currency": "USD",
        "reserve": 10_000_000_000.0,
        "callable": 30_000_000_000.0
    },
    {
        "name": "Treasury System Vault",
        "purpose": "treasury",
        "currency": "USD",
        "reserve": 20_000_000_000.0,
        "callable": 60_000_000_000.0
    },
    {
        "name": "Compliance System Vault",
        "purpose": "compliance",
        "currency": "USD",
        "reserve": 5_000_000_000.0,
        "callable": 15_000_000_000.0
    },
    {
        "name": "Escrow System Vault",
        "purpose": "escrow",
        "currency": "USD",
        "reserve": 15_000_000_000.0,
        "callable": 45_000_000_000.0
    }
]


class GlobalVaultCreator:
    """Creates all global vaults across all types and regions"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.verify = True
        
        self.jwt_token = self._get_jwt_token()
        self.lick_hmac_key = self._get_lick_hmac_key()
        
        self.created_vaults = []
        self.failed_vaults = []
        
    def _get_jwt_token(self) -> str:
        """Get JWT token from environment or Azure Key Vault"""
        token = os.getenv("KORENET_PROD_TOKEN")
        if token:
            print("✅ Using JWT token from KORENET_PROD_TOKEN environment variable")
            return token
            
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient
            
            credential = DefaultAzureCredential()
            vault_url = "https://koreconfigsa.vault.azure.net"
            client = SecretClient(vault_url=vault_url, credential=credential)
            
            jwt_secret = client.get_secret("JWT-API-KEY").value
            print("✅ Retrieved JWT secret from Azure Key Vault")
            
            import jwt as pyjwt
            
            payload = {
                "sub": "superadmin@korenet.vip",
                "name": "KoreNet Superadmin",
                "email": "superadmin@korenet.vip",
                "role": "superadmin",
                "permissions": [
                    "vault:create",
                    "vault:read",
                    "vault:write",
                    "vault:admin",
                    "institutional:create",
                    "sovereign:create",
                    "exchange:create",
                    "mirror:create",
                    "ultra:create",
                    "system:create"
                ],
                "exp": datetime.utcnow() + timedelta(hours=24),
                "iat": datetime.utcnow(),
                "iss": "korenet-vault-creator"
            }
            
            token = pyjwt.encode(payload, jwt_secret, algorithm="HS256")
            print("✅ Generated JWT token with superadmin permissions")
            return token
            
        except Exception as e:
            print(f"❌ Failed to get JWT token: {e}")
            if PRODUCTION_MODE:
                print("❌ PRODUCTION MODE: Cannot proceed without authentication")
                sys.exit(1)
            return ""
    
    def _get_lick_hmac_key(self) -> str:
        """Get LICK HMAC key from Azure Key Vault"""
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient
            
            credential = DefaultAzureCredential()
            vault_url = "https://koreconfigsa.vault.azure.net"
            client = SecretClient(vault_url=vault_url, credential=credential)
            
            lick_key = client.get_secret("KORE-LICK-HMAC-KEY").value
            print("✅ Retrieved LICK HMAC key from Azure Key Vault")
            return lick_key
        except Exception as e:
            print(f"⚠️  Failed to get LICK HMAC key: {e}")
            return ""
    
    def _generate_lick_signature(self, payload: Dict[str, Any]) -> str:
        """Generate LICK HMAC signature for high-value operations"""
        if not self.lick_hmac_key:
            return ""
        
        payload_str = json.dumps(payload, sort_keys=True)
        signature = hmac.new(
            self.lick_hmac_key.encode(),
            payload_str.encode(),
            hashlib.sha256
        ).hexdigest()
        return signature
    
    def _make_api_request(self, endpoint: str, payload: Dict[str, Any], use_lick: bool = False) -> Optional[Dict[str, Any]]:
        """Make authenticated API request"""
        url = f"{API_BASE_URL}{endpoint}"
        
        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "global-vault-creator/v1.0"
        }
        
        if use_lick and self.lick_hmac_key:
            lick_signature = self._generate_lick_signature(payload)
            headers["X-LICK-Signature"] = lick_signature
        
        try:
            response = self.session.post(url, json=payload, headers=headers, timeout=30)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 201:
                return response.json()
            else:
                print(f"❌ API request failed: {response.status_code} - {response.text}")
                if PRODUCTION_MODE and response.status_code in [401, 403]:
                    print("❌ PRODUCTION MODE: Authentication failed - cannot proceed with mocks")
                    return None
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"❌ API request exception: {e}")
            if PRODUCTION_MODE:
                print("❌ PRODUCTION MODE: Cannot proceed without API access")
                return None
            return None
    
    def create_institutional_vault(self, config: Dict[str, Any]) -> bool:
        """Create institutional vault"""
        print(f"\n{'='*80}")
        print(f"🏦 CREATING INSTITUTIONAL VAULT: {config['name']}")
        print(f"{'='*80}")
        
        vault_id = f"INST-{config['country'][:3].upper()}-{uuid.uuid4().hex[:8].upper()}"
        account_number = f"{config['country'][:2].upper()}{uuid.uuid4().hex[:20].upper()}"
        
        payload = {
            "vaultId": vault_id,
            "vaultName": f"{config['name']} Institutional Vault",
            "vaultType": "institutional",
            "custodianId": f"{config['name'].lower().replace(' ', '-')}@korenet.vip",
            "callableAmount": config['callable'],
            "reserveAmount": config['reserve'],
            "weeklyLimit": config['callable'] * 0.33,
            "currency": config['currency'],
            "country": config['country'],
            "bankName": config['name'],
            "swiftCode": config['swift'],
            "branchCode": config['branch'],
            "accountNumber": account_number,
            "enableSwiftNostro": True,
            "enableEscrow": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "institutionalVault": True,
            "complianceLevel": "PERPETUAL_INSTITUTIONAL",
            "authorizedSigners": ["Bryan Maiden", "General Benjii", "settlement.executor@korenet.vip"],
            "multiSignatureThreshold": 2
        }
        
        result = self._make_api_request("/api/vault/institutional/create", payload, use_lick=True)
        
        if result and result.get("success"):
            print(f"✅ Created institutional vault: {vault_id}")
            self.created_vaults.append({
                "type": "institutional",
                "vaultId": vault_id,
                "name": config['name'],
                "currency": config['currency'],
                "reserve": config['reserve'],
                "callable": config['callable']
            })
            return True
        else:
            print(f"❌ Failed to create institutional vault: {config['name']}")
            self.failed_vaults.append({
                "type": "institutional",
                "name": config['name'],
                "reason": "API request failed"
            })
            return False
    
    def create_sovereign_vault(self, config: Dict[str, Any]) -> bool:
        """Create sovereign vault"""
        print(f"\n{'='*80}")
        print(f"🏛️  CREATING SOVEREIGN VAULT: {config['name']}")
        print(f"{'='*80}")
        
        vault_id = f"SOV-{config['jurisdiction'][:3].upper()}-{uuid.uuid4().hex[:8].upper()}"
        
        payload = {
            "vaultId": vault_id,
            "vaultName": config['name'],
            "vaultType": "sovereign",
            "jurisdiction": config['jurisdiction'],
            "callableAmount": config['callable'],
            "reserveAmount": config['reserve'],
            "currency": config['currency'],
            "enableSwiftNostro": True,
            "enableEscrow": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "sovereignVault": True,
            "complianceLevel": "SOVEREIGN",
            "authorizedSigners": ["Bryan Maiden", "General Benjii", "sovereign.executor@korenet.vip"],
            "multiSignatureThreshold": 2
        }
        
        result = self._make_api_request("/api/vault/sovereign/create", payload, use_lick=True)
        
        if result and result.get("success"):
            print(f"✅ Created sovereign vault: {vault_id}")
            self.created_vaults.append({
                "type": "sovereign",
                "vaultId": vault_id,
                "name": config['name'],
                "currency": config['currency'],
                "reserve": config['reserve'],
                "callable": config['callable']
            })
            return True
        else:
            print(f"❌ Failed to create sovereign vault: {config['name']}")
            self.failed_vaults.append({
                "type": "sovereign",
                "name": config['name'],
                "reason": "API request failed"
            })
            return False
    
    def create_exchange_vault(self, config: Dict[str, Any]) -> bool:
        """Create exchange vault"""
        print(f"\n{'='*80}")
        print(f"💱 CREATING EXCHANGE VAULT: {config['name']}")
        print(f"{'='*80}")
        
        vault_id = f"EXCH-{config['exchange_type'][:4].upper()}-{uuid.uuid4().hex[:8].upper()}"
        
        payload = {
            "vaultId": vault_id,
            "vaultName": config['name'],
            "vaultType": "exchange",
            "exchangeType": config['exchange_type'],
            "callableAmount": config['callable'],
            "reserveAmount": config['reserve'],
            "currency": config['currency'],
            "enableSwiftNostro": config['exchange_type'] == 'fiat',
            "enableEscrow": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "exchangeVault": True,
            "complianceLevel": "EXCHANGE"
        }
        
        result = self._make_api_request("/api/vault/exchange/create", payload, use_lick=False)
        
        if result and result.get("success"):
            print(f"✅ Created exchange vault: {vault_id}")
            self.created_vaults.append({
                "type": "exchange",
                "vaultId": vault_id,
                "name": config['name'],
                "currency": config['currency'],
                "reserve": config['reserve'],
                "callable": config['callable']
            })
            return True
        else:
            print(f"❌ Failed to create exchange vault: {config['name']}")
            self.failed_vaults.append({
                "type": "exchange",
                "name": config['name'],
                "reason": "API request failed"
            })
            return False
    
    def create_mirror_vault(self, config: Dict[str, Any]) -> bool:
        """Create mirror vault"""
        print(f"\n{'='*80}")
        print(f"🔄 CREATING MIRROR VAULT: {config['name']}")
        print(f"{'='*80}")
        
        vault_id = f"MIRROR-{config['blockchain'][:3].upper()}-{uuid.uuid4().hex[:8].upper()}"
        
        payload = {
            "vaultId": vault_id,
            "vaultName": config['name'],
            "vaultType": "mirror",
            "blockchain": config['blockchain'],
            "callableAmount": config['callable'],
            "reserveAmount": config['reserve'],
            "currency": config['currency'],
            "enableEscrow": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "mirrorVault": True,
            "complianceLevel": "MIRROR"
        }
        
        result = self._make_api_request("/api/vault/mirror/create", payload, use_lick=False)
        
        if result and result.get("success"):
            print(f"✅ Created mirror vault: {vault_id}")
            self.created_vaults.append({
                "type": "mirror",
                "vaultId": vault_id,
                "name": config['name'],
                "currency": config['currency'],
                "reserve": config['reserve'],
                "callable": config['callable']
            })
            return True
        else:
            print(f"❌ Failed to create mirror vault: {config['name']}")
            self.failed_vaults.append({
                "type": "mirror",
                "name": config['name'],
                "reason": "API request failed"
            })
            return False
    
    def create_ultra_vault(self, config: Dict[str, Any]) -> bool:
        """Create ultra vault"""
        print(f"\n{'='*80}")
        print(f"💎 CREATING ULTRA VAULT: {config['name']}")
        print(f"{'='*80}")
        
        vault_id = f"ULTRA-{config['tier'].upper()}-{uuid.uuid4().hex[:8].upper()}"
        
        payload = {
            "vaultId": vault_id,
            "vaultName": config['name'],
            "vaultType": "ultra",
            "tier": config['tier'],
            "callableAmount": config['callable'],
            "reserveAmount": config['reserve'],
            "currency": config['currency'],
            "enableSwiftNostro": True,
            "enableEscrow": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "ultraVault": True,
            "complianceLevel": "ULTRA",
            "authorizedSigners": ["Bryan Maiden", "General Benjii", "ultra.executor@korenet.vip"],
            "multiSignatureThreshold": 3
        }
        
        result = self._make_api_request("/api/vault/ultra/create", payload, use_lick=True)
        
        if result and result.get("success"):
            print(f"✅ Created ultra vault: {vault_id}")
            self.created_vaults.append({
                "type": "ultra",
                "vaultId": vault_id,
                "name": config['name'],
                "currency": config['currency'],
                "reserve": config['reserve'],
                "callable": config['callable']
            })
            return True
        else:
            print(f"❌ Failed to create ultra vault: {config['name']}")
            self.failed_vaults.append({
                "type": "ultra",
                "name": config['name'],
                "reason": "API request failed"
            })
            return False
    
    def create_system_vault(self, config: Dict[str, Any]) -> bool:
        """Create system vault"""
        print(f"\n{'='*80}")
        print(f"⚙️  CREATING SYSTEM VAULT: {config['name']}")
        print(f"{'='*80}")
        
        vault_id = f"SYS-{config['purpose'][:4].upper()}-{uuid.uuid4().hex[:8].upper()}"
        
        payload = {
            "vaultId": vault_id,
            "vaultName": config['name'],
            "vaultType": "system",
            "purpose": config['purpose'],
            "callableAmount": config['callable'],
            "reserveAmount": config['reserve'],
            "currency": config['currency'],
            "enableEscrow": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "systemVault": True,
            "complianceLevel": "SYSTEM"
        }
        
        result = self._make_api_request("/api/vault/system/create", payload, use_lick=False)
        
        if result and result.get("success"):
            print(f"✅ Created system vault: {vault_id}")
            self.created_vaults.append({
                "type": "system",
                "vaultId": vault_id,
                "name": config['name'],
                "currency": config['currency'],
                "reserve": config['reserve'],
                "callable": config['callable']
            })
            return True
        else:
            print(f"❌ Failed to create system vault: {config['name']}")
            self.failed_vaults.append({
                "type": "system",
                "name": config['name'],
                "reason": "API request failed"
            })
            return False
    
    def create_all_vaults(self):
        """Create all vaults across all types"""
        print("\n" + "="*80)
        print("🌍 GLOBAL VAULT CREATION - ALL TYPES AND REGIONS")
        print("="*80)
        print(f"📅 Timestamp: {datetime.utcnow().isoformat()}")
        print(f"🔒 Production Mode: {PRODUCTION_MODE}")
        print(f"🚫 Allow Mocks: {ALLOW_MOCKS}")
        print("="*80)
        
        print(f"\n\n{'='*80}")
        print(f"🏦 CREATING {len(INSTITUTIONAL_VAULTS)} INSTITUTIONAL VAULTS")
        print(f"{'='*80}")
        for config in INSTITUTIONAL_VAULTS:
            self.create_institutional_vault(config)
            time.sleep(1)  # Rate limiting
        
        print(f"\n\n{'='*80}")
        print(f"🏛️  CREATING {len(SOVEREIGN_VAULTS)} SOVEREIGN VAULTS")
        print(f"{'='*80}")
        for config in SOVEREIGN_VAULTS:
            self.create_sovereign_vault(config)
            time.sleep(1)
        
        print(f"\n\n{'='*80}")
        print(f"💱 CREATING {len(EXCHANGE_VAULTS)} EXCHANGE VAULTS")
        print(f"{'='*80}")
        for config in EXCHANGE_VAULTS:
            self.create_exchange_vault(config)
            time.sleep(1)
        
        print(f"\n\n{'='*80}")
        print(f"🔄 CREATING {len(MIRROR_VAULTS)} MIRROR VAULTS")
        print(f"{'='*80}")
        for config in MIRROR_VAULTS:
            self.create_mirror_vault(config)
            time.sleep(1)
        
        print(f"\n\n{'='*80}")
        print(f"💎 CREATING {len(ULTRA_VAULTS)} ULTRA VAULTS")
        print(f"{'='*80}")
        for config in ULTRA_VAULTS:
            self.create_ultra_vault(config)
            time.sleep(1)
        
        print(f"\n\n{'='*80}")
        print(f"⚙️  CREATING {len(SYSTEM_VAULTS)} SYSTEM VAULTS")
        print(f"{'='*80}")
        for config in SYSTEM_VAULTS:
            self.create_system_vault(config)
            time.sleep(1)
        
        self.generate_summary_report()
    
    def generate_summary_report(self):
        """Generate summary report of vault creation"""
        print("\n\n" + "="*80)
        print("📊 GLOBAL VAULT CREATION SUMMARY")
        print("="*80)
        
        print(f"\n✅ Successfully Created: {len(self.created_vaults)} vaults")
        print(f"❌ Failed: {len(self.failed_vaults)} vaults")
        
        if self.created_vaults:
            print("\n✅ CREATED VAULTS:")
            for vault in self.created_vaults:
                print(f"  - {vault['type'].upper()}: {vault['name']} ({vault['vaultId']})")
        
        if self.failed_vaults:
            print("\n❌ FAILED VAULTS:")
            for vault in self.failed_vaults:
                print(f"  - {vault['type'].upper()}: {vault['name']} - {vault['reason']}")
        
        report_path = os.path.join(os.path.dirname(__file__), "artifacts", "global_vault_creation_report.json")
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "production_mode": PRODUCTION_MODE,
            "total_created": len(self.created_vaults),
            "total_failed": len(self.failed_vaults),
            "created_vaults": self.created_vaults,
            "failed_vaults": self.failed_vaults
        }
        
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n📄 Report saved to: {report_path}")
        print("="*80)


def main():
    """Main entry point"""
    print("\n" + "="*80)
    print("🌍 KORENET GLOBAL VAULT CREATION")
    print("="*80)
    print("Creating all missing vault types across all regions")
    print("NO MOCKS OR SIMULATIONS - Production mode only")
    print("="*80 + "\n")
    
    creator = GlobalVaultCreator()
    creator.create_all_vaults()
    
    print("\n✅ Global vault creation completed!")
    
    if creator.failed_vaults:
        print(f"\n⚠️  {len(creator.failed_vaults)} vaults failed to create")
        sys.exit(1)
    else:
        print("\n🎉 All vaults created successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()
