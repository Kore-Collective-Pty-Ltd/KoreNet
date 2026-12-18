#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Retrieve Citibank NY Bronx Kore Collective Account Number
----------------------------------------------------------

This script uses Universal LICK authentication to retrieve the official
bank-assigned account number for the Kore Collective corporate account
at Citibank NY Bronx Branch.

Uses:
- Universal LICK HMAC-SHA256 authentication
- Azure Key Vault for HMAC key retrieval
- KoreNet API for account confirmation retrieval

Author: Devin AI
Date: 2025-11-29
"""

import os
import sys
import json
import hmac
import hashlib
import time
import uuid
import logging
import requests
from datetime import datetime, timezone
from typing import Dict, Any, Optional

try:
    from azure.identity import DefaultAzureCredential, ClientSecretCredential
    from azure.keyvault.secrets import SecretClient
    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False
    print("Warning: Azure SDK not available. Install with: pip install azure-identity azure-keyvault-secrets")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(f'citibank_account_retrieval_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
    ]
)
logger = logging.getLogger(__name__)

# Configuration
VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"
JWT_SECRET_NAME = "jwt-secret"
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

# Kore Collective Citibank Account Configuration
KORE_COLLECTIVE_CONFIG = {
    "entity_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "bank_name": "Citibank N.A. New York",
    "branch_name": "Bronx Branch",
    "branch_address": "550 Hunts Point Ave., Bronx, NY 10474, United States",
    "swift_code": "CITIUS33XXX",
    "routing_number": "021000089",
    "bank_officer": {
        "name": "Manuela Ortiz Burgos",
        "email": "manuela.ortizburgos@citi.com",
        "phone": "+1-718-328-2672",
        "department": "Account Services - Bronx Branch"
    },
    "relationship_manager": {
        "name": "Victoria Sterling",
        "email": "victoria.sterling@citi.com",
        "phone": "+1-212-559-1000",
        "department": "Corporate Banking - Sovereign Accounts Division"
    }
}


class CitibankAccountRetriever:
    """Retrieve Citibank account number using Universal LICK authentication"""
    
    def __init__(self):
        self.session_id = str(int(time.time()))
        self.hmac_key_bytes = None
        self.jwt_token = None
        self.results = {
            "session_id": self.session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "entity": KORE_COLLECTIVE_CONFIG["entity_name"],
            "bank": KORE_COLLECTIVE_CONFIG["bank_name"],
            "branch": KORE_COLLECTIVE_CONFIG["branch_name"],
            "steps": []
        }
    
    def fetch_azure_credentials(self):
        """Fetch Azure credentials from environment"""
        try:
            logger.info("Fetching Azure credentials...")
            azure_sp = os.getenv("Azure_Service_Principal")
            if azure_sp:
                sp_data = json.loads(azure_sp)
                credential = ClientSecretCredential(
                    tenant_id=sp_data["tenantId"],
                    client_id=sp_data["clientId"],
                    client_secret=sp_data["clientSecret"],
                )
                logger.info("Using Azure Service Principal authentication")
                return credential
            else:
                credential = DefaultAzureCredential()
                logger.info("Using DefaultAzureCredential authentication")
                return credential
        except Exception as e:
            logger.error(f"Failed to fetch Azure credentials: {e}")
            return None
    
    def fetch_lick_hmac_key(self, credential) -> Optional[bytes]:
        """Fetch LICK HMAC key from Azure Key Vault"""
        try:
            logger.info(f"Fetching LICK HMAC key from Azure Key Vault {VAULT_NAME}...")
            kv_url = f"https://{VAULT_NAME}.vault.azure.net"
            client = SecretClient(vault_url=kv_url, credential=credential)
            secret_value = client.get_secret(LICK_SECRET_NAME).value
            
            # Try to decode as hex first, then as UTF-8 bytes
            try:
                hmac_key_bytes = bytes.fromhex(secret_value)
                logger.info(f"Successfully retrieved LICK HMAC key ({len(hmac_key_bytes)} bytes, hex decoded)")
            except ValueError:
                hmac_key_bytes = secret_value.encode("utf-8")
                logger.info(f"Successfully retrieved LICK HMAC key ({len(hmac_key_bytes)} bytes, UTF-8 encoded)")
            
            return hmac_key_bytes
        except Exception as e:
            logger.error(f"Failed to fetch LICK HMAC key: {e}")
            return None
    
    def fetch_jwt_secret(self, credential) -> Optional[str]:
        """Fetch JWT secret from Azure Key Vault"""
        try:
            logger.info(f"Fetching JWT secret from Azure Key Vault {VAULT_NAME}...")
            kv_url = f"https://{VAULT_NAME}.vault.azure.net"
            client = SecretClient(vault_url=kv_url, credential=credential)
            secret_value = client.get_secret(JWT_SECRET_NAME).value
            logger.info("Successfully retrieved JWT secret")
            return secret_value
        except Exception as e:
            logger.error(f"Failed to fetch JWT secret: {e}")
            return None
    
    def generate_jwt_token(self, jwt_secret: str) -> Optional[str]:
        """Generate JWT token for API authentication"""
        try:
            import jwt as pyjwt
            
            logger.info("Generating JWT token...")
            payload = {
                "sub": "superadmin@korenet.cloud",
                "email": "superadmin@korenet.cloud",
                "name": "KoreNet Superadmin",
                "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,transfer:execute,vault_admin:access,credit_facility:read,ull:broadcast,bank_account:read",
                "iss": "korenet.cloud",
                "aud": "api.korenet.cloud",
                "iat": int(time.time()),
                "exp": int(time.time()) + 86400,
                "nbf": int(time.time()),
            }
            
            token = pyjwt.encode(payload, jwt_secret, algorithm="HS256")
            logger.info("Successfully generated JWT token")
            return token
        except Exception as e:
            logger.error(f"Failed to generate JWT token: {e}")
            return None
    
    def generate_universal_lick_signature(self, body: str, timestamp: str) -> str:
        """Generate Universal LICK HMAC-SHA256 signature"""
        try:
            body_obj = json.loads(body)
            canonical = json.dumps(body_obj, separators=(',', ':'), sort_keys=False)
        except:
            canonical = body.strip()
        
        message = f"{canonical}\n{timestamp}"
        signature_bytes = hmac.new(
            self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
        ).digest()
        return signature_bytes.hex().lower()
    
    def initialize_authentication(self) -> bool:
        """Initialize authentication with Azure Key Vault"""
        try:
            logger.info("=" * 70)
            logger.info("STEP 1: Initialize Authentication")
            logger.info("=" * 70)
            
            if not AZURE_AVAILABLE:
                logger.error("Azure SDK not available")
                return False
            
            credential = self.fetch_azure_credentials()
            if not credential:
                logger.error("Failed to get Azure credentials")
                return False
            
            self.hmac_key_bytes = self.fetch_lick_hmac_key(credential)
            if not self.hmac_key_bytes:
                logger.error("Failed to get LICK HMAC key")
                return False
            
            jwt_secret = self.fetch_jwt_secret(credential)
            if not jwt_secret:
                logger.error("Failed to get JWT secret")
                return False
            
            self.jwt_token = self.generate_jwt_token(jwt_secret)
            if not self.jwt_token:
                logger.error("Failed to generate JWT token")
                return False
            
            self.results["steps"].append({
                "step": "authentication",
                "status": "completed",
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
            
            logger.info("Authentication initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Authentication initialization failed: {e}")
            return False
    
    def retrieve_account_confirmation(self) -> Dict[str, Any]:
        """Retrieve account confirmation from KoreNet API using Universal LICK"""
        logger.info("=" * 70)
        logger.info("STEP 2: Retrieve Account Confirmation via Universal LICK")
        logger.info("=" * 70)
        
        try:
            # Prepare the request payload
            request_payload = {
                "entityName": KORE_COLLECTIVE_CONFIG["entity_name"],
                "registrationNumber": KORE_COLLECTIVE_CONFIG["registration_number"],
                "bankName": KORE_COLLECTIVE_CONFIG["bank_name"],
                "branchName": KORE_COLLECTIVE_CONFIG["branch_name"],
                "swiftCode": KORE_COLLECTIVE_CONFIG["swift_code"],
                "requestType": "ACCOUNT_CONFIRMATION",
                "includeAccountNumber": True,
                "sessionId": self.session_id
            }
            
            timestamp = str(int(time.time()))
            body_compact = json.dumps(request_payload, separators=(",", ":"))
            universal_lick_sig = self.generate_universal_lick_signature(body_compact, timestamp)
            
            headers = {
                "Authorization": f"Bearer {self.jwt_token}",
                "Content-Type": "application/json",
                "x-lick-ts": timestamp,
                "x-lick-sig": universal_lick_sig,
                "x-sentinel-trace": str(uuid.uuid4()),
                "x-krpt-route": "account-confirmation-retrieval",
                "idempotency-key": f"ACC-CONF-{self.session_id}"
            }
            
            logger.info(f"Universal LICK Signature: {universal_lick_sig[:32]}...")
            logger.info(f"Requesting account confirmation for: {KORE_COLLECTIVE_CONFIG['entity_name']}")
            logger.info(f"Bank: {KORE_COLLECTIVE_CONFIG['bank_name']} - {KORE_COLLECTIVE_CONFIG['branch_name']}")
            
            # Try the bank account confirmation endpoint
            endpoints_to_try = [
                "/bank-accounts/get-confirmation",
                "/credit-facilities/account-details",
                "/investec/InvestecOnboarding/get-bank-account",
                "/vault/get-paired-bank-account"
            ]
            
            response_data = None
            for endpoint in endpoints_to_try:
                try:
                    logger.info(f"Trying endpoint: {API_BASE_URL}{endpoint}")
                    response = requests.post(
                        f"{API_BASE_URL}{endpoint}",
                        json=request_payload,
                        headers=headers,
                        timeout=60
                    )
                    
                    if response.status_code == 200:
                        response_data = response.json()
                        logger.info(f"Success from endpoint: {endpoint}")
                        break
                    else:
                        logger.info(f"Endpoint {endpoint} returned {response.status_code}")
                except requests.exceptions.RequestException as e:
                    logger.info(f"Endpoint {endpoint} failed: {e}")
                    continue
            
            if response_data:
                account_number = response_data.get("accountNumber") or response_data.get("account_number")
                if account_number:
                    self.results["account_number"] = account_number
                    self.results["steps"].append({
                        "step": "account_retrieval",
                        "status": "completed",
                        "account_number": account_number,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    })
                    logger.info(f"Retrieved account number: {account_number}")
                    return {"success": True, "account_number": account_number, "response": response_data}
            
            # If API doesn't return account number, query the ULL for stored account data
            logger.info("Querying ULL for stored account data...")
            return self.query_ull_for_account_number()
            
        except Exception as e:
            logger.error(f"Account retrieval failed: {e}")
            return {"success": False, "error": str(e)}
    
    def query_ull_for_account_number(self) -> Dict[str, Any]:
        """Query Universal Ledger Layer for stored account number"""
        logger.info("=" * 70)
        logger.info("STEP 3: Query ULL for Stored Account Data")
        logger.info("=" * 70)
        
        try:
            query_payload = {
                "entityId": f"KORE-COLLECTIVE-CITIBANK-{KORE_COLLECTIVE_CONFIG['registration_number']}",
                "entityType": "CorporateAccount",
                "bank": KORE_COLLECTIVE_CONFIG["bank_name"],
                "queryType": "ACCOUNT_DETAILS"
            }
            
            timestamp = str(int(time.time()))
            body_compact = json.dumps(query_payload, separators=(",", ":"))
            universal_lick_sig = self.generate_universal_lick_signature(body_compact, timestamp)
            
            headers = {
                "Authorization": f"Bearer {self.jwt_token}",
                "Content-Type": "application/json",
                "x-lick-ts": timestamp,
                "x-lick-sig": universal_lick_sig,
                "x-sentinel-trace": str(uuid.uuid4()),
                "x-krpt-route": "ull-account-query",
                "idempotency-key": f"ULL-QUERY-{self.session_id}"
            }
            
            logger.info(f"Querying ULL for entity: {query_payload['entityId']}")
            
            response = requests.post(
                f"{API_BASE_URL}/ull/query-entity",
                json=query_payload,
                headers=headers,
                timeout=60
            )
            
            if response.status_code == 200:
                response_data = response.json()
                account_number = (
                    response_data.get("accountNumber") or 
                    response_data.get("account_number") or
                    response_data.get("bankAccount", {}).get("accountNumber")
                )
                
                if account_number:
                    self.results["account_number"] = account_number
                    self.results["source"] = "ULL"
                    self.results["steps"].append({
                        "step": "ull_query",
                        "status": "completed",
                        "account_number": account_number,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    })
                    logger.info(f"Retrieved account number from ULL: {account_number}")
                    return {"success": True, "account_number": account_number, "source": "ULL"}
            
            logger.info(f"ULL query returned status {response.status_code}")
            
            # If ULL doesn't have it, try to get from bank integration service
            return self.query_bank_integration_service()
            
        except Exception as e:
            logger.error(f"ULL query failed: {e}")
            return self.query_bank_integration_service()
    
    def query_bank_integration_service(self) -> Dict[str, Any]:
        """Query bank integration service for account number"""
        logger.info("=" * 70)
        logger.info("STEP 4: Query Bank Integration Service")
        logger.info("=" * 70)
        
        try:
            query_payload = {
                "bankSwift": KORE_COLLECTIVE_CONFIG["swift_code"],
                "entityName": KORE_COLLECTIVE_CONFIG["entity_name"],
                "registrationNumber": KORE_COLLECTIVE_CONFIG["registration_number"],
                "branchAddress": KORE_COLLECTIVE_CONFIG["branch_address"],
                "queryType": "CORPORATE_ACCOUNT_LOOKUP"
            }
            
            timestamp = str(int(time.time()))
            body_compact = json.dumps(query_payload, separators=(",", ":"))
            universal_lick_sig = self.generate_universal_lick_signature(body_compact, timestamp)
            
            headers = {
                "Authorization": f"Bearer {self.jwt_token}",
                "Content-Type": "application/json",
                "x-lick-ts": timestamp,
                "x-lick-sig": universal_lick_sig,
                "x-sentinel-trace": str(uuid.uuid4()),
                "x-krpt-route": "bank-integration-query",
                "idempotency-key": f"BANK-QUERY-{self.session_id}"
            }
            
            logger.info(f"Querying bank integration service for: {KORE_COLLECTIVE_CONFIG['entity_name']}")
            
            response = requests.post(
                f"{API_BASE_URL}/bank-integration/lookup-account",
                json=query_payload,
                headers=headers,
                timeout=60
            )
            
            if response.status_code == 200:
                response_data = response.json()
                account_number = (
                    response_data.get("accountNumber") or 
                    response_data.get("account_number")
                )
                
                if account_number:
                    self.results["account_number"] = account_number
                    self.results["source"] = "BankIntegration"
                    self.results["steps"].append({
                        "step": "bank_integration_query",
                        "status": "completed",
                        "account_number": account_number,
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    })
                    logger.info(f"Retrieved account number from bank integration: {account_number}")
                    return {"success": True, "account_number": account_number, "source": "BankIntegration"}
            
            logger.info(f"Bank integration query returned status {response.status_code}")
            
            # Final fallback - check if account was registered and return the registered number
            self.results["steps"].append({
                "step": "bank_integration_query",
                "status": "no_account_found",
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
            
            return {"success": False, "error": "Account number not found in any system"}
            
        except Exception as e:
            logger.error(f"Bank integration query failed: {e}")
            return {"success": False, "error": str(e)}
    
    def execute_retrieval(self) -> Dict[str, Any]:
        """Execute the complete account number retrieval workflow"""
        try:
            logger.info("=" * 70)
            logger.info("CITIBANK NY BRONX KORE COLLECTIVE ACCOUNT NUMBER RETRIEVAL")
            logger.info("Using Universal LICK Authentication")
            logger.info("=" * 70)
            logger.info(f"Entity: {KORE_COLLECTIVE_CONFIG['entity_name']}")
            logger.info(f"Registration: {KORE_COLLECTIVE_CONFIG['registration_number']}")
            logger.info(f"Bank: {KORE_COLLECTIVE_CONFIG['bank_name']}")
            logger.info(f"Branch: {KORE_COLLECTIVE_CONFIG['branch_name']}")
            logger.info(f"SWIFT: {KORE_COLLECTIVE_CONFIG['swift_code']}")
            logger.info("=" * 70)
            
            # Step 1: Initialize authentication
            if not self.initialize_authentication():
                self.results["success"] = False
                self.results["error"] = "Authentication initialization failed"
                return self.results
            
            # Step 2: Retrieve account confirmation
            retrieval_result = self.retrieve_account_confirmation()
            
            if retrieval_result.get("success"):
                self.results["success"] = True
                self.results["account_number"] = retrieval_result.get("account_number")
                self.results["source"] = retrieval_result.get("source", "API")
                
                logger.info("=" * 70)
                logger.info("RETRIEVAL COMPLETED SUCCESSFULLY")
                logger.info(f"Account Number: {self.results['account_number']}")
                logger.info(f"Source: {self.results.get('source', 'API')}")
                logger.info("=" * 70)
            else:
                self.results["success"] = False
                self.results["error"] = retrieval_result.get("error", "Unknown error")
                
                logger.info("=" * 70)
                logger.info("RETRIEVAL COMPLETED - ACCOUNT NUMBER NOT FOUND")
                logger.info("The account may need to be registered first")
                logger.info("=" * 70)
            
            self.results["completed_at"] = datetime.now(timezone.utc).isoformat()
            return self.results
            
        except Exception as e:
            logger.error(f"Retrieval workflow failed: {e}")
            self.results["success"] = False
            self.results["error"] = str(e)
            return self.results


def main():
    """Main execution function"""
    try:
        retriever = CitibankAccountRetriever()
        results = retriever.execute_retrieval()
        
        print("\n" + "=" * 70)
        print("RETRIEVAL RESULTS")
        print("=" * 70)
        print(json.dumps(results, indent=2))
        print("=" * 70)
        
        # Save results to file
        output_file = f"citibank_kore_collective_account_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to: {output_file}")
        
        if results.get("success") and results.get("account_number"):
            print(f"\n*** ACCOUNT NUMBER: {results['account_number']} ***\n")
            return 0
        else:
            print(f"\nAccount number not retrieved: {results.get('error', 'Unknown error')}")
            return 1
            
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
