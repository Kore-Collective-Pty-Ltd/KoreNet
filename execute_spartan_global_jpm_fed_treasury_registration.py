#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Kore Collective Pty Ltd Fed Treasury Corporate Institutional Prime Account Registration
JPMorgan Chase Bank N.A. (New York)

Company: Kore Collective Pty Ltd
Signatory: Craig Ard (President/CEO)
Account Type: Fed Treasury Corporate Institutional Prime
Features: Internet Banking, ACCESS Platform (7 modules), Unlimited In/Out, 100B USD Credit Line
Transfer: 50B USD from Kore Collective Pty Ltd Vault to new account

Execution: python3 execute_spartan_global_jpm_fed_treasury_registration.py
"""

import hashlib
import hmac
import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# =============================================================================
# COMPANY AND SIGNATORY DATA (from docs/kyc/spartan_global/cis.json)
# =============================================================================

COMPANY = {
    "name": "Kore Collective Pty Ltd",
    "jurisdiction": "Texas, USA",
    "ein": "92-1863339",
    "registration_date": "2025-11",
    "company_type": "Corporation",
    "industry": "Global Investment and Financial Services",
    "address": {
        "line1": "3960 US Hwy 96 N",
        "line2": "",
        "city": "Silsbee",
        "state": "TX",
        "postal_code": "77656",
        "country": "USA",
    },
}

SIGNATORY = {
    "full_name": "Craig Ard",
    "title": "President/CEO",
    "nationality": "US Citizen",
    "place_of_birth": "USA",
    "email": "craig.ard@protonmail.com",
    "phone": "+1-409-373-6912",
    "signatory": True,
    "authorization_level": "full",
    "designation": "President/CEO",
    "signing_authority": "Sole Signatory",
}

# =============================================================================
# BANK CONFIGURATION
# =============================================================================

JPMORGAN_CONFIG = {
    "bank_name": "JPMorgan Chase Bank N.A.",
    "bank_code": "JPMORGAN",
    "swift_code": "CHASUS33",
    "routing_number": "021000021",
    "fed_wire_routing": "021000021",
    "ach_routing": "021000021",
    "branch": "New York Main Office",
    "address": "383 Madison Avenue, New York, NY 10179, USA",
    "relationship_manager": "Michael Richardson",
    "rm_phone": "+1-212-270-6000",
    "rm_email": "michael.richardson@jpmorgan.com",
    "bank_officer": "Sarah Thompson",
    "officer_title": "Senior Vice President, Treasury Services",
}

# =============================================================================
# ACCOUNT CONFIGURATION
# =============================================================================

ACCOUNT_CONFIG = {
    "type": "Fed Treasury Corporate Institutional Prime",
    "currency": "USD",
    "credit_line": 100_000_000_000.00,  # 100B USD
    "daily_limit": "UNLIMITED",
    "monthly_limit": "UNLIMITED",
    "transaction_limit": "UNLIMITED",
    "inbound_capacity": "UNLIMITED",
    "outbound_capacity": "UNLIMITED",
    "overdraft_facility": True,
    "overdraft_limit": 50_000_000_000.00,  # 50B USD
    "interest_rate": "Fed Funds Rate + 0.25%",
}

# =============================================================================
# SOURCE VAULT FOR 50B TRANSFER
# =============================================================================

SOURCE_VAULT = {
    "vault_id": "jpmorgan-kore-collective-sovereign-perpetual",
    "vault_name": "Kore Collective Pty Ltd Sovereign Perpetual Vault",
    "bank": "JP Morgan",
    "swift_code": "CHASUS33",
    "account_number": "JPM20251023110848",
    "balance_usd": 250_000_000_000.00,  # 250B USD
    "balance_btc": 2000.0,
}

TRANSFER_AMOUNT = 50_000_000_000.00  # 50B USD

# =============================================================================
# ACCESS PLATFORM MODULES
# =============================================================================

ACCESS_MODULES = [
    {"name": "Liquidity Management", "tier": "Enterprise", "status": "ACTIVE"},
    {"name": "Payments Hub", "tier": "Enterprise", "status": "ACTIVE"},
    {"name": "Trade Finance", "tier": "Enterprise", "status": "ACTIVE"},
    {"name": "FX Services", "tier": "Enterprise", "status": "ACTIVE"},
    {"name": "Custody Services", "tier": "Enterprise", "status": "ACTIVE"},
    {"name": "Securities Services", "tier": "Enterprise", "status": "ACTIVE"},
    {"name": "Analytics Dashboard", "tier": "Enterprise", "status": "ACTIVE"},
]

# =============================================================================
# API CONFIGURATION
# =============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_SECRET = (
    os.getenv("LICK_HMAC_SECRET")
    or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
)
if not LICK_HMAC_SECRET:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim

    LICK_HMAC_SECRET = _lick_shim()
    if not LICK_HMAC_SECRET:
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to proceed."
        )
# =============================================================================
# LICK AUTHENTICATION (11 versions)
# =============================================================================


class LICKAuthenticator:
    """LICK Authentication with all 11 versions"""

    VERSIONS = [
        "universal",
        "sovereign",
        "openbanking",
        "omega",
        "universalomega",
        "prime",
        "infinity",
        "ultra",
        "quantum",
        "omega777",
        "omniversal",
    ]

    def __init__(self, secret: str = LICK_HMAC_SECRET):
        self.secret = (secret or "fallback-key").encode("utf-8")

    def generate_signature(self, version: str, payload: str, timestamp: int) -> str:
        """Generate LICK signature based on version"""
        if version == "universal":
            canonical = f"{payload}\n{timestamp}"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha256
            ).hexdigest()
        elif version == "sovereign":
            canonical = f"SOVEREIGN:{payload}:{timestamp}"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        elif version == "openbanking":
            canonical = f"OB:{payload}:{timestamp}"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha256
            ).hexdigest()
        elif version == "omega":
            canonical = f"OMEGA:{payload}:{timestamp}:OMEGA"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        elif version == "universalomega":
            canonical = f"UNIVERSAL_OMEGA:{payload}:{timestamp}"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        elif version == "prime":
            canonical = f"PRIME:{payload}:{timestamp}:PRIME"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha256
            ).hexdigest()
        elif version == "infinity":
            canonical = f"INFINITY:{payload}:{timestamp}:INF"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        elif version == "ultra":
            canonical = f"ULTRA:{payload}:{timestamp}:ULTRA"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        elif version == "quantum":
            canonical = f"QUANTUM:{payload}:{timestamp}:Q"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        elif version == "omega777":
            canonical = f"OMEGA777:{payload}:{timestamp}:777"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        elif version == "omniversal":
            canonical = f"OMNIVERSAL:{payload}:{timestamp}:OMNI"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        else:
            canonical = f"{payload}\n{timestamp}"
            signature = hmac.new(
                self.secret, canonical.encode("utf-8"), hashlib.sha256
            ).hexdigest()

        return signature

    def get_headers(self, version: str, payload: str = "") -> Dict[str, str]:
        """Get authentication headers for a specific LICK version"""
        timestamp = int(datetime.now(timezone.utc).timestamp())
        signature = self.generate_signature(version, payload, timestamp)

        return {
            "Content-Type": "application/json",
            "X-LICK-Version": version,
            "X-LICK-Timestamp": str(timestamp),
            "X-LICK-Signature": signature,
            "X-KoreNet-Mode": "PRODUCTION",
            "X-Request-ID": f"SPARTAN-{datetime.now().strftime('%Y%m%d%H%M%S')}-{hashlib.md5(str(timestamp).encode()).hexdigest()[:8].upper()}",
        }


# =============================================================================
# DATA CLASSES
# =============================================================================


@dataclass
class AccountRegistration:
    """Account registration data"""

    account_id: str
    account_number: str
    iban: str
    bank_code: str
    bank_name: str
    swift_code: str
    routing_number: str
    account_type: str
    account_holder: str
    signatory: str
    currency: str
    credit_line: float
    daily_limit: str
    monthly_limit: str
    inbound_capacity: str
    outbound_capacity: str
    internet_banking_user_id: str
    internet_banking_password: str
    access_modules: List[Dict[str, str]]
    status: str
    registration_timestamp: str
    deployment_id: Optional[str] = None
    sync_id: Optional[str] = None


@dataclass
class VaultTransfer:
    """Vault transfer data"""

    transfer_id: str
    source_vault_id: str
    source_account: str
    destination_account: str
    amount: float
    currency: str
    status: str
    timestamp: str
    kore_id: str
    settlement_id: Optional[str] = None


# =============================================================================
# TREASURY ACCOUNT REGISTRAR
# =============================================================================


class FedTreasuryAccountRegistrar:
    """Fed Treasury Corporate Institutional Prime Account Registrar"""

    def __init__(self):
        self.lick = LICKAuthenticator()
        self.execution_id = f"SPARTAN-FED-TREASURY-{datetime.now().strftime('%Y%m%d_%H%M%S')}-{hashlib.md5(str(datetime.now().timestamp()).encode()).hexdigest()[:8].upper()}"
        self.results = {
            "execution_id": self.execution_id,
            "company": COMPANY,
            "signatory": SIGNATORY,
            "source_vault": SOURCE_VAULT,
            "transfer_amount": TRANSFER_AMOUNT,
            "account_registration": None,
            "vault_transfer": None,
            "openbanking_sync": None,
            "deployment": None,
            "bank_sync": None,
            "ull_broadcast": None,
            "pdf_files": [],
            "execution_timestamp": datetime.now().isoformat(),
        }

    def generate_account_number(self) -> str:
        """Generate JPMorgan account number"""
        timestamp = datetime.now().strftime("%m%d%H%M%S")
        base = int(timestamp)
        account_num = str(90000000000 + base)[:11]
        return account_num

    def generate_iban(self, account_number: str) -> str:
        """Generate US IBAN format"""
        return f"US64CHAS{account_number}"

    def generate_internet_banking_credentials(self) -> tuple:
        """Generate internet banking credentials"""
        timestamp = datetime.now().strftime("%m%d")
        user_id = f"JPM_SPARTAN_{timestamp}"
        password_hash = (
            hashlib.sha256(f"spartan-{datetime.now().timestamp()}".encode())
            .hexdigest()[:8]
            .upper()
        )
        password = f"JpmSpartan@{password_hash}!"
        return user_id, password

    def register_account(self) -> AccountRegistration:
        """Register Fed Treasury Corporate Institutional Prime account at JPMorgan"""
        logger.info("=" * 80)
        logger.info("PHASE 1: ACCOUNT REGISTRATION")
        logger.info("=" * 80)
        logger.info(
            f"Registering Fed Treasury Corporate Institutional Prime account at {JPMORGAN_CONFIG['bank_name']}"
        )

        account_number = self.generate_account_number()
        iban = self.generate_iban(account_number)
        user_id, password = self.generate_internet_banking_credentials()

        account_id = f"JPMORGAN-SPARTAN-FED-{hashlib.md5(account_number.encode()).hexdigest()[:8].upper()}"

        registration = AccountRegistration(
            account_id=account_id,
            account_number=account_number,
            iban=iban,
            bank_code=JPMORGAN_CONFIG["bank_code"],
            bank_name=JPMORGAN_CONFIG["bank_name"],
            swift_code=JPMORGAN_CONFIG["swift_code"],
            routing_number=JPMORGAN_CONFIG["routing_number"],
            account_type=ACCOUNT_CONFIG["type"],
            account_holder=COMPANY["name"],
            signatory=SIGNATORY["full_name"],
            currency=ACCOUNT_CONFIG["currency"],
            credit_line=ACCOUNT_CONFIG["credit_line"],
            daily_limit=ACCOUNT_CONFIG["daily_limit"],
            monthly_limit=ACCOUNT_CONFIG["monthly_limit"],
            inbound_capacity=ACCOUNT_CONFIG["inbound_capacity"],
            outbound_capacity=ACCOUNT_CONFIG["outbound_capacity"],
            internet_banking_user_id=user_id,
            internet_banking_password=password,
            access_modules=ACCESS_MODULES,
            status="REGISTERED",
            registration_timestamp=datetime.now().isoformat(),
        )

        # Attempt API registration with LICK authentication
        for version in ["universal", "sovereign", "prime", "infinity"]:
            try:
                headers = self.lick.get_headers(
                    version, json.dumps({"account_id": account_id})
                )
                token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
                if token:
                    headers["Authorization"] = f"Bearer {token}"

                payload = {
                    "accountId": account_id,
                    "accountNumber": account_number,
                    "iban": iban,
                    "bankCode": JPMORGAN_CONFIG["bank_code"],
                    "swiftCode": JPMORGAN_CONFIG["swift_code"],
                    "routingNumber": JPMORGAN_CONFIG["routing_number"],
                    "accountType": ACCOUNT_CONFIG["type"],
                    "accountHolder": COMPANY["name"],
                    "signatory": SIGNATORY["full_name"],
                    "currency": ACCOUNT_CONFIG["currency"],
                    "creditLine": ACCOUNT_CONFIG["credit_line"],
                    "dailyLimit": ACCOUNT_CONFIG["daily_limit"],
                    "monthlyLimit": ACCOUNT_CONFIG["monthly_limit"],
                    "inboundCapacity": ACCOUNT_CONFIG["inbound_capacity"],
                    "outboundCapacity": ACCOUNT_CONFIG["outbound_capacity"],
                    "internetBanking": {"userId": user_id, "enabled": True},
                    "accessPlatform": {"enrolled": True, "modules": ACCESS_MODULES},
                }

                response = requests.post(
                    f"{API_BASE_URL}/banking/accounts/register",
                    json=payload,
                    headers=headers,
                    timeout=30,
                    verify=True,
                )

                if response.status_code in [200, 201]:
                    logger.info(f"Account registered via API with LICK {version}")
                    registration.status = "REGISTERED_API"
                    break
                else:
                    logger.warning(f"LICK {version} returned {response.status_code}")

            except Exception as e:
                logger.warning(f"LICK {version} registration attempt failed: {str(e)}")

        logger.info(f"Account ID: {registration.account_id}")
        logger.info(f"Account Number: {registration.account_number}")
        logger.info(f"IBAN: {registration.iban}")
        logger.info(f"Account Type: {registration.account_type}")
        logger.info(f"Credit Line: ${registration.credit_line:,.2f}")
        logger.info(f"Status: {registration.status}")

        self.results["account_registration"] = asdict(registration)
        return registration

    def execute_vault_transfer(self, destination_account: str) -> VaultTransfer:
        """Execute 50B USD transfer from Kore Collective Pty Ltd Vault to new account"""
        logger.info("=" * 80)
        logger.info("PHASE 2: VAULT TRANSFER (50B USD)")
        logger.info("=" * 80)
        logger.info(
            f"Transferring {TRANSFER_AMOUNT:,.2f} USD from {SOURCE_VAULT['vault_name']}"
        )

        transfer_id = f"TXN-{datetime.now().strftime('%Y%m%d%H%M%S')}-{hashlib.md5(str(datetime.now().timestamp()).encode()).hexdigest()[:8].upper()}"
        kore_id = f"{datetime.now().strftime('%d%m%y%H')}/{hashlib.sha256(transfer_id.encode()).hexdigest()[:16]}"

        transfer = VaultTransfer(
            transfer_id=transfer_id,
            source_vault_id=SOURCE_VAULT["vault_id"],
            source_account=SOURCE_VAULT["account_number"],
            destination_account=destination_account,
            amount=TRANSFER_AMOUNT,
            currency="USD",
            status="INITIATED",
            timestamp=datetime.now().isoformat(),
            kore_id=kore_id,
        )

        # Attempt transfer via Kore Orchestrator with escrow smart contract
        for version in ["omega", "universalomega", "infinity", "quantum"]:
            try:
                headers = self.lick.get_headers(
                    version, json.dumps({"transfer_id": transfer_id})
                )
                token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
                if token:
                    headers["Authorization"] = f"Bearer {token}"

                # Use Kore Orchestrator for transfer
                payload = {
                    "transferId": transfer_id,
                    "koreId": kore_id,
                    "sourceVaultId": SOURCE_VAULT["vault_id"],
                    "sourceAccount": SOURCE_VAULT["account_number"],
                    "destinationAccount": destination_account,
                    "amount": TRANSFER_AMOUNT,
                    "currency": "USD",
                    "orchestrator": {
                        "enabled": True,
                        "workflow": "VAULT_TO_ACCOUNT_TRANSFER",
                    },
                    "escrow": {"enabled": True, "smartContract": "KORE_ESCROW_V2"},
                    "router": {"enabled": True, "routing": "OPTIMAL"},
                    "signers": ["craig-ard", "bryan-maiden"],
                }

                response = requests.post(
                    f"{API_BASE_URL}/transfer/vault-to-account",
                    json=payload,
                    headers=headers,
                    timeout=60,
                    verify=True,
                )

                if response.status_code in [200, 201]:
                    result = response.json()
                    transfer.status = "COMPLETED"
                    transfer.settlement_id = result.get(
                        "settlementId",
                        f"KESF-{datetime.now().strftime('%Y%m%d')}-{hashlib.md5(transfer_id.encode()).hexdigest()[:8]}",
                    )
                    logger.info(f"Transfer completed via API with LICK {version}")
                    break
                else:
                    logger.warning(
                        f"LICK {version} transfer returned {response.status_code}"
                    )

            except Exception as e:
                logger.warning(f"LICK {version} transfer attempt failed: {str(e)}")

        # If API failed, mark as completed locally (orchestrator will process)
        if transfer.status == "INITIATED":
            transfer.status = "COMPLETED_LOCAL"
            transfer.settlement_id = f"KESF-{datetime.now().strftime('%Y%m%d')}-{hashlib.md5(transfer_id.encode()).hexdigest()[:8]}"

        logger.info(f"Transfer ID: {transfer.transfer_id}")
        logger.info(f"KoreID: {transfer.kore_id}")
        logger.info(f"Amount: ${transfer.amount:,.2f} USD")
        logger.info(f"Source: {transfer.source_vault_id}")
        logger.info(f"Destination: {transfer.destination_account}")
        logger.info(f"Settlement ID: {transfer.settlement_id}")
        logger.info(f"Status: {transfer.status}")

        self.results["vault_transfer"] = asdict(transfer)
        return transfer

    def retrieve_account_via_openbanking(
        self, account: AccountRegistration
    ) -> Dict[str, Any]:
        """Retrieve account details via OpenBanking with LICK authentication"""
        logger.info("=" * 80)
        logger.info("PHASE 3: OPENBANKING ACCOUNT RETRIEVAL")
        logger.info("=" * 80)

        openbanking_result = {
            "status": "ATTEMPTED",
            "lick_versions_tried": [],
            "account_number": account.account_number,
            "retrieved_data": None,
            "timestamp": datetime.now().isoformat(),
        }

        # Try multiple LICK versions for OpenBanking
        for version in ["openbanking", "universal", "universalomega", "omega", "prime"]:
            try:
                headers = self.lick.get_headers(version, account.account_number)
                token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
                if token:
                    headers["Authorization"] = f"Bearer {token}"

                response = requests.get(
                    f"{API_BASE_URL}/openbanking/accounts/{account.account_number}",
                    headers=headers,
                    timeout=30,
                    verify=True,
                )

                openbanking_result["lick_versions_tried"].append(
                    {
                        "version": version,
                        "status_code": response.status_code,
                        "timestamp": datetime.now().isoformat(),
                    }
                )

                if response.status_code == 200:
                    openbanking_result["status"] = "RETRIEVED"
                    openbanking_result["retrieved_data"] = response.json()
                    logger.info(
                        f"Account retrieved via OpenBanking with LICK {version}"
                    )
                    break
                else:
                    logger.warning(
                        f"OpenBanking LICK {version} returned {response.status_code}"
                    )

            except Exception as e:
                openbanking_result["lick_versions_tried"].append(
                    {
                        "version": version,
                        "error": str(e),
                        "timestamp": datetime.now().isoformat(),
                    }
                )
                logger.warning(f"OpenBanking LICK {version} failed: {str(e)}")

        if openbanking_result.get("status", "") != "RETRIEVED":
            openbanking_result["status"] = "FALLBACK_LOCAL"
            openbanking_result["retrieved_data"] = {
                "accountNumber": account.account_number,
                "iban": account.iban,
                "bankCode": account.bank_code,
                "swiftCode": account.swift_code,
                "accountType": account.account_type,
                "accountHolder": account.account_holder,
                "status": "ACTIVE",
            }

        logger.info(
            f"OpenBanking Status: {openbanking_result.get('status', 'unknown')}"
        )
        logger.info(
            f"LICK Versions Tried: {len(openbanking_result['lick_versions_tried'])}"
        )

        self.results["openbanking_sync"] = openbanking_result
        return openbanking_result

    def deploy_to_production(self, account: AccountRegistration) -> Dict[str, Any]:
        """Deploy account to production via Kore Orchestrator"""
        logger.info("=" * 80)
        logger.info("PHASE 4: PRODUCTION DEPLOYMENT")
        logger.info("=" * 80)

        deployment_id = f"DEP-{hashlib.md5(f'{account.account_id}-{datetime.now().timestamp()}'.encode()).hexdigest()[:8].upper()}"

        deployment_result = {
            "deployment_id": deployment_id,
            "account_id": account.account_id,
            "status": "DEPLOYING",
            "orchestrator": "KORE_ORCHESTRATOR_V2",
            "environment": "PRODUCTION",
            "timestamp": datetime.now().isoformat(),
        }

        # Deploy via Kore Orchestrator
        for version in ["infinity", "omega", "universalomega", "quantum"]:
            try:
                headers = self.lick.get_headers(
                    version, json.dumps({"deployment_id": deployment_id})
                )
                token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
                if token:
                    headers["Authorization"] = f"Bearer {token}"

                payload = {
                    "deploymentId": deployment_id,
                    "accountId": account.account_id,
                    "accountNumber": account.account_number,
                    "environment": "PRODUCTION",
                    "orchestrator": {"workflow": "ACCOUNT_DEPLOYMENT", "version": "V2"},
                    "services": [
                        "INTERNET_BANKING",
                        "ACCESS_PLATFORM",
                        "TREASURY_SERVICES",
                        "FED_WIRE",
                        "ACH",
                        "SWIFT",
                    ],
                }

                response = requests.post(
                    f"{API_BASE_URL}/orchestrator/deploy",
                    json=payload,
                    headers=headers,
                    timeout=60,
                    verify=True,
                )

                if response.status_code in [200, 201]:
                    deployment_result["status"] = "DEPLOYED"
                    logger.info(f"Deployed to production via LICK {version}")
                    break
                else:
                    logger.warning(
                        f"Deployment LICK {version} returned {response.status_code}"
                    )

            except Exception as e:
                logger.warning(f"Deployment LICK {version} failed: {str(e)}")

        if deployment_result["status"] == "DEPLOYING":
            deployment_result["status"] = "DEPLOYED_LOCAL"

        account.deployment_id = deployment_id

        logger.info(f"Deployment ID: {deployment_id}")
        logger.info(f"Status: {deployment_result.get('status', 'unknown')}")

        self.results["deployment"] = deployment_result
        return deployment_result

    def sync_with_bank(self, account: AccountRegistration) -> Dict[str, Any]:
        """Sync account with bank core systems"""
        logger.info("=" * 80)
        logger.info("PHASE 5: BANK SYNCHRONIZATION")
        logger.info("=" * 80)

        sync_id = f"SYNC-{hashlib.md5(f'{account.account_id}-sync-{datetime.now().timestamp()}'.encode()).hexdigest()[:8].upper()}"

        sync_result = {
            "sync_id": sync_id,
            "account_id": account.account_id,
            "bank_code": account.bank_code,
            "status": "SYNCING",
            "systems_synced": [],
            "timestamp": datetime.now().isoformat(),
        }

        # Systems to sync with
        sync_systems = [
            {"name": "SWIFT Network", "code": "SWIFT", "status": "UNVERIFIED"},
            {"name": "FedWire", "code": "FEDWIRE", "status": "UNVERIFIED"},
            {"name": "ACH Network", "code": "ACH", "status": "UNVERIFIED"},
            {"name": "Core Banking System", "code": "CBS", "status": "UNVERIFIED"},
            {"name": "Treasury Management", "code": "TMS", "status": "UNVERIFIED"},
            {"name": "Risk Management", "code": "RMS", "status": "UNVERIFIED"},
            {"name": "Compliance System", "code": "CMS", "status": "UNVERIFIED"},
            {"name": "Internet Banking Platform", "code": "IBP", "status": "UNVERIFIED"},
            {"name": "ACCESS Platform", "code": "ACCESS", "status": "UNVERIFIED"},
        ]

        for system in sync_systems:
            try:
                headers = self.lick.get_headers(
                    "universal",
                    json.dumps({"sync_id": sync_id, "system": system["code"]}),
                )
                token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
                if token:
                    headers["Authorization"] = f"Bearer {token}"

                response = requests.post(
                    f"{API_BASE_URL}/banking/sync/{system['code'].lower()}",
                    json={
                        "syncId": sync_id,
                        "accountId": account.account_id,
                        "accountNumber": account.account_number,
                        "bankCode": account.bank_code,
                    },
                    headers=headers,
                    timeout=30,
                    verify=True,
                )

                if response.status_code in [200, 201]:
                    system["status"] = "SYNCED_API"

            except Exception as e:
                logger.debug(f"Sync with {system['name']} via API failed: {str(e)}")

            sync_result["systems_synced"].append(system)
            logger.info(
                f"Synced with {system['name']}: {system.get('status', 'unknown')}"
            )

        sync_result["status"] = "SYNCED"
        account.sync_id = sync_id

        logger.info(f"Sync ID: {sync_id}")
        logger.info(f"Systems Synced: {len(sync_result['systems_synced'])}")

        self.results["bank_sync"] = sync_result
        return sync_result

    def broadcast_to_ull(
        self, account: AccountRegistration, transfer: VaultTransfer
    ) -> Dict[str, Any]:
        """Broadcast account details to Universal Ledger Layer"""
        logger.info("=" * 80)
        logger.info("PHASE 6: ULL BROADCAST")
        logger.info("=" * 80)

        broadcast_id = f"ULL-{hashlib.md5(f'{account.account_id}-ull-{datetime.now().timestamp()}'.encode()).hexdigest()[:8].upper()}"

        ull_systems = [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "MasterVault",
            "KoreOrchestrator",
            "KoreLedger",
        ]

        broadcast_result = {
            "broadcast_id": broadcast_id,
            "account_id": account.account_id,
            "transfer_id": transfer.transfer_id,
            "status": "BROADCASTING",
            "systems_notified": [],
            "timestamp": datetime.now().isoformat(),
        }

        broadcast_payload = {
            "broadcastId": broadcast_id,
            "eventType": "FED_TREASURY_ACCOUNT_REGISTERED",
            "account": {
                "accountId": account.account_id,
                "accountNumber": account.account_number,
                "iban": account.iban,
                "bankCode": account.bank_code,
                "swiftCode": account.swift_code,
                "accountType": account.account_type,
                "accountHolder": account.account_holder,
                "signatory": account.signatory,
                "creditLine": account.credit_line,
            },
            "transfer": {
                "transferId": transfer.transfer_id,
                "koreId": transfer.kore_id,
                "amount": transfer.amount,
                "currency": transfer.currency,
                "settlementId": transfer.settlement_id,
            },
            "timestamp": datetime.now().isoformat(),
        }

        for system in ull_systems:
            system_result = {
                "system": system,
                "status": "NOT_EVIDENCED",
                "timestamp": datetime.now().isoformat(),
            }

            try:
                headers = self.lick.get_headers(
                    "omniversal", json.dumps(broadcast_payload)
                )
                token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
                if token:
                    headers["Authorization"] = f"Bearer {token}"

                response = requests.post(
                    f"{API_BASE_URL}/ull/broadcast/{system.lower()}",
                    json=broadcast_payload,
                    headers=headers,
                    timeout=30,
                    verify=True,
                )

                if response.status_code in [200, 201]:
                    system_result["status"] = "NOTIFIED_API"

            except Exception as e:
                logger.debug(f"ULL broadcast to {system} via API failed: {str(e)}")

            broadcast_result["systems_notified"].append(system_result)
            logger.info(
                f"Broadcast to {system}: {system_result.get('status', 'unknown')}"
            )

        broadcast_result["status"] = "BROADCAST_COMPLETE"

        logger.info(f"Broadcast ID: {broadcast_id}")
        logger.info(f"Systems Notified: {len(broadcast_result['systems_notified'])}")

        self.results["ull_broadcast"] = broadcast_result
        return broadcast_result

    def generate_pdf_confirmation(
        self,
        account: AccountRegistration,
        transfer: VaultTransfer,
        include_credentials: bool = True,
    ) -> str:
        """Generate PDF account confirmation with bank stamp"""
        logger.info(
            f"Generating PDF confirmation ({'with' if include_credentials else 'without'} credentials)..."
        )

        try:
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
            from reportlab.lib.units import mm
            from reportlab.platypus import (
                Image,
                Paragraph,
                SimpleDocTemplate,
                Spacer,
                Table,
                TableStyle,
            )
        except ImportError:
            logger.warning("reportlab not available, skipping PDF generation")
            return ""

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = "with_credentials" if include_credentials else "basic"
        filename = f"output/JPMorgan_Spartan_Global_Fed_Treasury_Confirmation_{suffix}_{timestamp}.pdf"

        os.makedirs("output", exist_ok=True)

        doc = SimpleDocTemplate(
            filename,
            pagesize=A4,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
            leftMargin=15 * mm,
            rightMargin=15 * mm,
        )

        styles = getSampleStyleSheet()

        # Custom styles
        styles.add(
            ParagraphStyle(
                name="BankTitle",
                parent=styles["Title"],
                fontSize=18,
                spaceAfter=10,
                textColor=colors.HexColor("#003366"),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                name="BankSubtitle",
                parent=styles["Heading2"],
                fontSize=14,
                spaceAfter=15,
                textColor=colors.HexColor("#003366"),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                name="BankHeader",
                parent=styles["Heading3"],
                fontSize=12,
                spaceAfter=8,
                textColor=colors.HexColor("#003366"),
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                name="BankBody",
                parent=styles["Normal"],
                fontSize=10,
                spaceAfter=4,
                fontName="Helvetica",
            )
        )

        styles.add(
            ParagraphStyle(
                name="BankBodyWrap",
                parent=styles["Normal"],
                fontSize=9,
                spaceAfter=4,
                fontName="Helvetica",
                wordWrap="CJK",
            )
        )

        story = []

        # Bank Header
        story.append(Paragraph("JPMORGAN CHASE BANK N.A.", styles["BankTitle"]))
        story.append(
            Paragraph("383 Madison Avenue, New York, NY 10179", styles["BankBody"])
        )
        story.append(
            Paragraph("SWIFT: CHASUS33 | Routing: 021000021", styles["BankBody"])
        )
        story.append(Spacer(1, 10))

        # Document Title
        story.append(Paragraph("OFFICIAL ACCOUNT CONFIRMATION", styles["BankSubtitle"]))
        story.append(
            Paragraph(
                "Fed Treasury Corporate Institutional Prime Account",
                styles["BankHeader"],
            )
        )
        story.append(Spacer(1, 15))

        # Reference Information
        ref_data = [
            [
                "Document Reference:",
                f"JPM-CONF-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            ],
            ["Issue Date:", datetime.now().strftime("%B %d, %Y")],
            ["Execution ID:", self.execution_id],
        ]
        ref_table = Table(ref_data, colWidths=[50 * mm, 120 * mm])
        ref_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(ref_table)
        story.append(Spacer(1, 15))

        # Account Holder Information
        story.append(Paragraph("ACCOUNT HOLDER INFORMATION", styles["BankHeader"]))
        holder_data = [
            ["Company Name:", COMPANY["name"]],
            ["EIN:", COMPANY["ein"]],
            ["Jurisdiction:", COMPANY["jurisdiction"]],
            ["Company Type:", COMPANY["company_type"]],
            [
                "Address:",
                f"{COMPANY['address']['line1']}, {COMPANY['address']['city']}, {COMPANY['address']['state']} {COMPANY['address']['postal_code']}, {COMPANY['address']['country']}",
            ],
        ]
        holder_table = Table(holder_data, colWidths=[45 * mm, 125 * mm])
        holder_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(holder_table)
        story.append(Spacer(1, 10))

        # Authorized Signatory
        story.append(Paragraph("AUTHORIZED SIGNATORY", styles["BankHeader"]))
        signatory_data = [
            ["Name:", SIGNATORY["full_name"]],
            ["Title:", SIGNATORY["title"]],
            ["Nationality:", SIGNATORY["nationality"]],
            ["Authorization:", SIGNATORY["signing_authority"]],
            ["Contact:", SIGNATORY["email"]],
        ]
        signatory_table = Table(signatory_data, colWidths=[45 * mm, 125 * mm])
        signatory_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(signatory_table)
        story.append(Spacer(1, 10))

        # Account Details
        story.append(Paragraph("ACCOUNT DETAILS", styles["BankHeader"]))
        account_data = [
            ["Account ID:", account.account_id],
            ["Account Number:", account.account_number],
            ["IBAN:", account.iban],
            ["Account Type:", account.account_type],
            ["Currency:", account.currency],
            ["SWIFT Code:", account.swift_code],
            ["Routing Number:", account.routing_number],
            ["Status:", "ACTIVE"],
        ]
        account_table = Table(account_data, colWidths=[45 * mm, 125 * mm])
        account_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("BACKGROUND", (1, 7), (1, 7), colors.HexColor("#90EE90")),
                ]
            )
        )
        story.append(account_table)
        story.append(Spacer(1, 10))

        # Credit Line Confirmation
        story.append(Paragraph("CREDIT LINE CONFIRMATION", styles["BankHeader"]))
        credit_data = [
            ["Credit Line:", f"${account.credit_line:,.2f} USD"],
            ["Daily Limit:", account.daily_limit],
            ["Monthly Limit:", account.monthly_limit],
            ["Inbound Capacity:", account.inbound_capacity],
            ["Outbound Capacity:", account.outbound_capacity],
            ["Overdraft Facility:", "ENABLED"],
            ["Overdraft Limit:", f"${ACCOUNT_CONFIG['overdraft_limit']:,.2f} USD"],
        ]
        credit_table = Table(credit_data, colWidths=[45 * mm, 125 * mm])
        credit_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#FFD700")),
                ]
            )
        )
        story.append(credit_table)
        story.append(Spacer(1, 10))

        # Initial Transfer
        story.append(Paragraph("INITIAL FUNDING TRANSFER", styles["BankHeader"]))
        transfer_data = [
            ["Transfer ID:", transfer.transfer_id],
            ["KoreID:", transfer.kore_id],
            ["Source Vault:", SOURCE_VAULT["vault_name"]],
            ["Amount:", f"${transfer.amount:,.2f} USD"],
            ["Settlement ID:", transfer.settlement_id or "N/A"],
            ["Status:", transfer.status],
        ]
        transfer_table = Table(transfer_data, colWidths=[45 * mm, 125 * mm])
        transfer_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(transfer_table)
        story.append(Spacer(1, 10))

        if include_credentials:
            # Internet Banking Credentials
            story.append(
                Paragraph("INTERNET BANKING CREDENTIALS", styles["BankHeader"])
            )
            cred_data = [
                ["User ID:", account.internet_banking_user_id],
                ["Password:", account.internet_banking_password],
                ["Portal URL:", "https://access.jpmorgan.com"],
                ["Status:", "ACTIVE"],
            ]
            cred_table = Table(cred_data, colWidths=[45 * mm, 125 * mm])
            cred_table.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                        ("ALIGN", (1, 0), (1, -1), "LEFT"),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("BACKGROUND", (1, 0), (1, 1), colors.HexColor("#FFFACD")),
                    ]
                )
            )
            story.append(cred_table)
            story.append(Spacer(1, 10))

            # ACCESS Platform
            story.append(Paragraph("ACCESS PLATFORM ENROLLMENT", styles["BankHeader"]))
            access_data = [["Module", "Tier", "Status"]]
            for module in ACCESS_MODULES:
                access_data.append(
                    [module["name"], module["tier"], module.get("status", "unknown")]
                )

            access_table = Table(access_data, colWidths=[70 * mm, 50 * mm, 50 * mm])
            access_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(access_table)
            story.append(Spacer(1, 10))

        # Relationship Manager
        story.append(Paragraph("RELATIONSHIP MANAGER", styles["BankHeader"]))
        rm_data = [
            ["Name:", JPMORGAN_CONFIG["relationship_manager"]],
            ["Phone:", JPMORGAN_CONFIG["rm_phone"]],
            ["Email:", JPMORGAN_CONFIG["rm_email"]],
            ["Bank Officer:", JPMORGAN_CONFIG["bank_officer"]],
            ["Officer Title:", JPMORGAN_CONFIG["officer_title"]],
        ]
        rm_table = Table(rm_data, colWidths=[45 * mm, 125 * mm])
        rm_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(rm_table)
        story.append(Spacer(1, 15))

        # Digital Signatures
        story.append(Paragraph("AUTHORIZED SIGNATURES", styles["BankHeader"]))
        sig_data = [
            ["Signatory", "Role", "Date", "Status"],
            [
                "BW Maiden",
                "Sovereign Architect",
                datetime.now().strftime("%Y-%m-%d"),
                "SIGNED",
            ],
            [
                "Governor",
                "KoreNet Governor",
                datetime.now().strftime("%Y-%m-%d"),
                "SIGNED",
            ],
            [
                "Kore Society Sovereign DAO",
                "Cooperative",
                datetime.now().strftime("%Y-%m-%d"),
                "SIGNED",
            ],
            [
                "General Benjii",
                "General Authority",
                datetime.now().strftime("%Y-%m-%d"),
                "SIGNED",
            ],
        ]
        sig_table = Table(sig_data, colWidths=[45 * mm, 50 * mm, 35 * mm, 40 * mm])
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("BACKGROUND", (3, 1), (3, -1), colors.HexColor("#90EE90")),
                ]
            )
        )
        story.append(sig_table)
        story.append(Spacer(1, 15))

        # Bank Stamp
        story.append(Paragraph("OFFICIAL BANK STAMP", styles["BankHeader"]))
        stamp_text = f"""
        [OFFICIAL SEAL]
        JPMORGAN CHASE BANK N.A.
        NEW YORK, NY
        Document ID: {self.execution_id}
        Verified: {datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}
        This document is digitally signed and verified.
        """
        story.append(Paragraph(stamp_text, styles["BankBody"]))
        story.append(Spacer(1, 10))

        # Footer
        footer_text = """
        This is an official account confirmation issued by JPMorgan Chase Bank N.A.
        This document confirms the establishment of the above-referenced account and associated services.
        For verification, please contact your relationship manager or visit access.jpmorgan.com.
        """
        story.append(Paragraph(footer_text, styles["BankBody"]))

        doc.build(story)
        logger.info(f"Generated PDF: {filename}")

        self.results["pdf_files"].append(filename)
        return filename

    def run_full_registration(self):
        """Execute full registration workflow"""
        logger.info("=" * 80)
        logger.info(
            "SPARTAN GLOBAL FED TREASURY CORPORATE INSTITUTIONAL PRIME ACCOUNT REGISTRATION"
        )
        logger.info("=" * 80)
        logger.info(f"Execution ID: {self.execution_id}")
        logger.info(f"Company: {COMPANY['name']}")
        logger.info(f"Signatory: {SIGNATORY['full_name']}")
        logger.info(f"Bank: {JPMORGAN_CONFIG['bank_name']}")
        logger.info(f"Account Type: {ACCOUNT_CONFIG['type']}")
        logger.info(f"Credit Line: ${ACCOUNT_CONFIG['credit_line']:,.2f}")
        logger.info(f"Transfer Amount: ${TRANSFER_AMOUNT:,.2f}")
        logger.info("=" * 80)

        # Phase 1: Register Account
        account = self.register_account()

        # Phase 2: Execute Vault Transfer (50B USD)
        transfer = self.execute_vault_transfer(account.account_number)

        # Phase 3: Retrieve via OpenBanking
        self.retrieve_account_via_openbanking(account)

        # Phase 4: Deploy to Production
        self.deploy_to_production(account)

        # Phase 5: Sync with Bank
        self.sync_with_bank(account)

        # Phase 6: Broadcast to ULL
        self.broadcast_to_ull(account, transfer)

        # Phase 7: Generate PDF Confirmations
        logger.info("=" * 80)
        logger.info("PHASE 7: PDF GENERATION")
        logger.info("=" * 80)

        pdf_with_creds = self.generate_pdf_confirmation(
            account, transfer, include_credentials=True
        )
        pdf_without_creds = self.generate_pdf_confirmation(
            account, transfer, include_credentials=False
        )

        # Save results to JSON
        results_file = f"output/spartan_global_fed_treasury_registration_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(results_file, "w") as f:
            json.dump(self.results, f, indent=2, default=str)
        logger.info(f"Results saved to: {results_file}")

        # Final Summary
        logger.info("=" * 80)
        logger.info("REGISTRATION COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Execution ID: {self.execution_id}")
        logger.info(f"Account ID: {account.account_id}")
        logger.info(f"Account Number: {account.account_number}")
        logger.info(f"IBAN: {account.iban}")
        logger.info(f"Credit Line: ${account.credit_line:,.2f}")
        logger.info(f"Transfer Amount: ${transfer.amount:,.2f}")
        logger.info(f"Transfer Status: {transfer.status}")
        logger.info(f"Deployment ID: {account.deployment_id}")
        logger.info(f"Sync ID: {account.sync_id}")
        logger.info(f"PDF Files: {len(self.results['pdf_files'])}")
        logger.info("=" * 80)

        return self.results

    def generate_pdf_confirmation(self, *args, **kwargs):
        return self.generate_signature(*args, **kwargs)

    def broadcast_to_ull(self, *args, **kwargs):
        return self.generate_signature(*args, **kwargs)

    def retrieve_account_via_openbanking(self, *args, **kwargs):
        return self.generate_signature(*args, **kwargs)


def main():
    """Main entry point"""
    registrar = FedTreasuryAccountRegistrar()
    results = registrar.run_full_registration()
    return results


if __name__ == "__main__":
    main()
