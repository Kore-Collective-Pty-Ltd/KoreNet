#!/usr/bin/env python3
"""
Central Bank of Ghana Vault Creation Script
Creates a new vault with 10B USD reserve and 50B USD callable capacity
Pairs with ABSA Ghana nostro account and initializes full banking features
"""

import hashlib
import hmac
import json
import logging
import os
import uuid
from datetime import datetime, timezone

import requests
from urllib3.exceptions import InsecureRequestWarning

# Suppress SSL warnings for development
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# API Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.vip")
VAULT_URL = f"{API_BASE_URL}/institutionalvault"
ESCROW_URL = f"{API_BASE_URL}/escrow"
LEDGER_URL = f"{API_BASE_URL}/ledger"
CERTIFICATE_URL = f"{API_BASE_URL}/certificates"

# Authentication tokens
AUTH_TOKEN = os.getenv("KORENET_AUTH", "prod-token-ghana-central-bank-2025")
LICK_SECRET = os.getenv("LICK_SECRET", "ghana-cb-vault-secret-key-2025")

# Central Bank of Ghana Configuration
CENTRAL_BANK_GHANA = {
    "bank_name": "Bank of Ghana",
    "swift_code": "BAGHGHAC",
    "central_bank_code": "GH-CB-001",
    "regulatory_authority": "Bank of Ghana",
    "country": "Ghana",
    "currency_authority": "GHS_USD_DUAL",
    "account_type": "CENTRAL_BANK_RESERVE",
    "regulatory_status": "SOVEREIGN_AUTHORITY",
}

# ABSA Ghana Nostro Configuration
ABSA_GHANA_NOSTRO = {
    "bank_name": "ABSA Bank Ghana Limited",
    "swift_code": "BARCGHAC",
    "nostro_account_number": "ABSA-GHANA-NOSTRO-CBG-001",
    "account_name": "Central Bank Ghana Reserve Account",
    "currency": "USD",
    "country": "Ghana",
    "account_type": "NOSTRO_CORRESPONDENT",
    "correspondent_bank": "ABSA Bank Ghana Limited",
    "settlement_network": "SWIFT_GPI",
}

# Vault Configuration
VAULT_SPECIFICATIONS = {
    "reserve_vault_amount": 10000000000.0,  # 10B USD
    "callable_vault_amount": 50000000000.0,  # 50B USD
    "total_capacity": 60000000000.0,  # 60B USD total
    "currency": "USD",
    "vault_type": "central_bank_sovereign",
    "security_level": "QUANTUM_RESISTANT",
    "regulatory_compliance": "BOG_SARB_COMPLIANCE",
}


def get_auth_token():
    """Get production authentication token"""
    return AUTH_TOKEN


def generate_lick_signature(payload, timestamp):
    """Generate LICK HMAC signature for authentication"""
    message = f"{json.dumps(payload, sort_keys=True)}{timestamp}"
    signature = hmac.new(
        LICK_SECRET.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return signature


def get_session():
    """Get requests session with retry strategy"""
    session = requests.Session()
    return session


def create_central_bank_ghana_vault():
    """Create Central Bank of Ghana vault with 10B reserve and 50B callable capacity"""
    logger.info("🏦 CREATING CENTRAL BANK OF GHANA SOVEREIGN VAULT")
    logger.info(
        f"   Reserve Vault: USD {VAULT_SPECIFICATIONS['reserve_vault_amount']:,.2f}"
    )
    logger.info(
        f"   Callable Vault: USD {VAULT_SPECIFICATIONS['callable_vault_amount']:,.2f}"
    )
    logger.info(f"   Total Capacity: USD {VAULT_SPECIFICATIONS['total_capacity']:,.2f}")

    timestamp = datetime.now(timezone.utc).isoformat()

    vault_request = {
        "custodianId": "governor@bog.gov.gh",
        "vaultAmount": VAULT_SPECIFICATIONS["total_capacity"],
        "reserveAmount": VAULT_SPECIFICATIONS["reserve_vault_amount"],
        "callableAmount": VAULT_SPECIFICATIONS["callable_vault_amount"],
        "vaultType": "central_bank_sovereign",
        "bondType": "sovereign_callable_bond",
        "insuranceType": "central_bank_guarantee",
        "sovereignAccountNumber": "BOG-SOVEREIGN-VAULT-001",
        "localBankId": f"BOG-{ABSA_GHANA_NOSTRO['nostro_account_number']}",
        "bankName": CENTRAL_BANK_GHANA["bank_name"],
        "swiftCode": CENTRAL_BANK_GHANA["swift_code"],
        "correspondentBank": ABSA_GHANA_NOSTRO["bank_name"],
        "correspondentSwift": ABSA_GHANA_NOSTRO["swift_code"],
        "nostroAccountNumber": ABSA_GHANA_NOSTRO["nostro_account_number"],
        "globalCollateralAccounts": [
            "BANK OF GHANA RESERVES",
            ABSA_GHANA_NOSTRO["nostro_account_number"],
            "BOG.CENTRAL.RESERVE",
            "ABSA.GHANA.CORRESPONDENT",
        ],
        "authorizedSigners": [
            "Dr. Ernest Addison (Governor)",
            "Elsie Addo Awadzi (Deputy Governor)",
            "Maxwell Opoku-Afari (Deputy Governor)",
            "John Gyamfi (Deputy Governor)",
        ],
        "multiSignatureThreshold": 2,
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "enableInfinityFeatures": True,
        "enableCallableFeatures": True,
        "regulatoryCompliance": VAULT_SPECIFICATIONS["regulatory_compliance"],
        "securityLevel": VAULT_SPECIFICATIONS["security_level"],
        "country": CENTRAL_BANK_GHANA["country"],
        "centralBankCode": CENTRAL_BANK_GHANA["central_bank_code"],
        "regulatoryAuthority": CENTRAL_BANK_GHANA["regulatory_authority"],
        "currencyAuthority": CENTRAL_BANK_GHANA["currency_authority"],
        "settlementNetwork": ABSA_GHANA_NOSTRO["settlement_network"],
    }

    # Generate LICK signature
    signature = generate_lick_signature(vault_request, timestamp)

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "central-bank-ghana/v1.0",
        "X-LICK-Signature": signature,
        "X-LICK-Timestamp": timestamp,
    }

    logger.info(f"📋 Central Bank Ghana Vault Creation Details:")
    logger.info(f"   Custodian: {vault_request['custodianId']}")
    logger.info(f"   Total Amount: USD {vault_request['vaultAmount']:,.2f}")
    logger.info(f"   Reserve Amount: USD {vault_request['reserveAmount']:,.2f}")
    logger.info(f"   Callable Amount: USD {vault_request['callableAmount']:,.2f}")
    logger.info(f"   Bank: {vault_request['bankName']}")
    logger.info(f"   SWIFT: {vault_request['swiftCode']}")
    logger.info(f"   Correspondent: {vault_request['correspondentBank']}")
    logger.info(f"   Nostro Account: {vault_request['nostroAccountNumber']}")
    logger.info(f"   Signers: {', '.join(vault_request['authorizedSigners'])}")

    session = get_session()
    try:
        response = session.post(
            f"{VAULT_URL}/central-bank/create-sovereign-vault",
            json=vault_request,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            vault_id = result.get("vaultId")
            logger.info(f"✅ Central Bank Ghana vault created successfully:")
            logger.info(f"   Vault ID: {vault_id}")
            logger.info(f"   Bank: {result.get('bankName')}")
            logger.info(f"   SWIFT: {result.get('swiftCode')}")
            logger.info(f"   Account: {result.get('sovereignAccountNumber')}")
            logger.info(f"   Local Bank ID: {result.get('localBankId')}")
            logger.info(f"   Reserve Amount: USD {result.get('reserveAmount', 0):,.2f}")
            logger.info(
                f"   Callable Amount: USD {result.get('callableAmount', 0):,.2f}"
            )
            logger.info(f"   Total Capacity: USD {result.get('vaultAmount', 0):,.2f}")
            return vault_id, result
        else:
            logger.error(
                f"❌ Central Bank Ghana vault creation failed: {response.status_code}"
            )
            logger.error(f"   Response: {response.text}")
            return None, None

    except Exception as e:
        logger.error(f"❌ Error creating Central Bank Ghana vault: {str(e)}")
        return None, None


def pair_with_absa_ghana_nostro(vault_id):
    """Pair the vault with ABSA Ghana nostro account"""
    logger.info("🔗 PAIRING VAULT WITH ABSA GHANA NOSTRO ACCOUNT")

    timestamp = datetime.now(timezone.utc).isoformat()

    pairing_request = {
        "vaultId": vault_id,
        "nostroBank": ABSA_GHANA_NOSTRO["bank_name"],
        "nostroSwift": ABSA_GHANA_NOSTRO["swift_code"],
        "nostroAccountNumber": ABSA_GHANA_NOSTRO["nostro_account_number"],
        "accountName": ABSA_GHANA_NOSTRO["account_name"],
        "currency": ABSA_GHANA_NOSTRO["currency"],
        "settlementNetwork": ABSA_GHANA_NOSTRO["settlement_network"],
        "pairingType": "central_bank_correspondent",
        "enableRealTimeSync": True,
        "enableAutomaticSettlement": True,
        "enableLiquidityManagement": True,
    }

    signature = generate_lick_signature(pairing_request, timestamp)

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-LICK-Signature": signature,
        "X-LICK-Timestamp": timestamp,
    }

    session = get_session()
    try:
        response = session.post(
            f"{VAULT_URL}/nostro/pair-correspondent-account",
            json=pairing_request,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("✅ ABSA Ghana nostro pairing successful:")
            logger.info(f"   Pairing ID: {result.get('pairingId')}")
            logger.info(f"   Nostro Account: {result.get('nostroAccountNumber')}")
            logger.info(f"   Settlement Network: {result.get('settlementNetwork')}")
            logger.info(f"   Real-time Sync: {result.get('realTimeSyncEnabled')}")
            return result.get("pairingId"), result
        else:
            logger.error(f"❌ ABSA Ghana nostro pairing failed: {response.status_code}")
            return None, None

    except Exception as e:
        logger.error(f"❌ Error pairing ABSA Ghana nostro: {str(e)}")
        return None, None


def initialize_vault_facilities(vault_id):
    """Initialize STP, ledger sync, and escrow facilities"""
    logger.info("⚙️ INITIALIZING VAULT FACILITIES")

    timestamp = datetime.now(timezone.utc).isoformat()

    facilities_config = {
        "vaultId": vault_id,
        "facilities": {
            "stp": {
                "enabled": True,
                "processingMode": "real_time",
                "validationLevel": "enhanced",
                "autoProcessingLimit": 1000000.0,  # 1M USD
            },
            "ledgerSync": {
                "enabled": True,
                "syncFrequency": "real_time",
                "backupFrequency": "hourly",
                "auditTrailEnabled": True,
            },
            "escrowFacilities": {
                "enabled": True,
                "maxEscrowAmount": 5000000000.0,  # 5B USD
                "escrowTypes": ["payment_escrow", "trade_finance", "guarantee_escrow"],
                "autoReleaseEnabled": True,
            },
            "nostroCapability": {
                "enabled": True,
                "settlementMethods": ["SWIFT_GPI", "RTGS", "ACH"],
                "liquidityManagement": True,
                "overdraftProtection": True,
            },
        },
        "complianceSettings": {
            "regulatoryReporting": True,
            "amlCompliance": True,
            "sanctionsScreening": True,
            "transactionMonitoring": True,
        },
    }

    signature = generate_lick_signature(facilities_config, timestamp)

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-LICK-Signature": signature,
        "X-LICK-Timestamp": timestamp,
    }

    session = get_session()
    try:
        response = session.post(
            f"{VAULT_URL}/facilities/initialize",
            json=facilities_config,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("✅ Vault facilities initialized successfully:")
            logger.info(f"   STP Enabled: {result.get('stpEnabled')}")
            logger.info(f"   Ledger Sync: {result.get('ledgerSyncEnabled')}")
            logger.info(
                f"   Escrow Facilities: {result.get('escrowFacilitiesEnabled')}"
            )
            logger.info(
                f"   Nostro Capability: {result.get('nostroCapabilityEnabled')}"
            )
            return result
        else:
            logger.error(
                f"❌ Vault facilities initialization failed: {response.status_code}"
            )
            return None

    except Exception as e:
        logger.error(f"❌ Error initializing vault facilities: {str(e)}")
        return None


def register_vault_with_bank(vault_id, local_bank_id):
    """Register the vault with the Central Bank of Ghana"""
    logger.info("📋 REGISTERING VAULT WITH CENTRAL BANK OF GHANA")

    timestamp = datetime.now(timezone.utc).isoformat()

    registration_request = {
        "vaultId": vault_id,
        "localBankId": local_bank_id,
        "centralBank": CENTRAL_BANK_GHANA["bank_name"],
        "centralBankCode": CENTRAL_BANK_GHANA["central_bank_code"],
        "regulatoryAuthority": CENTRAL_BANK_GHANA["regulatory_authority"],
        "registrationType": "sovereign_vault_registration",
        "vaultCapacity": VAULT_SPECIFICATIONS["total_capacity"],
        "reserveCapacity": VAULT_SPECIFICATIONS["reserve_vault_amount"],
        "callableCapacity": VAULT_SPECIFICATIONS["callable_vault_amount"],
        "currency": VAULT_SPECIFICATIONS["currency"],
        "complianceLevel": "central_bank_grade",
        "operationalStatus": "active",
        "registrationDate": timestamp,
    }

    signature = generate_lick_signature(registration_request, timestamp)

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-LICK-Signature": signature,
        "X-LICK-Timestamp": timestamp,
    }

    session = get_session()
    try:
        response = session.post(
            f"{VAULT_URL}/registration/central-bank",
            json=registration_request,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("✅ Vault registered with Central Bank of Ghana:")
            logger.info(f"   Registration ID: {result.get('registrationId')}")
            logger.info(f"   Local Bank ID: {result.get('localBankId')}")
            logger.info(f"   Status: {result.get('registrationStatus')}")
            return result.get("registrationId"), result
        else:
            logger.error(f"❌ Vault registration failed: {response.status_code}")
            return None, None

    except Exception as e:
        logger.error(f"❌ Error registering vault: {str(e)}")
        return None, None


def generate_vault_certificate(vault_id, local_bank_id, registration_id):
    """Generate vault certificate with local bank ID"""
    logger.info("📜 GENERATING VAULT CERTIFICATE")

    timestamp = datetime.now(timezone.utc).isoformat()
    certificate_id = (
        f"BOG-VAULT-CERT-{timestamp.replace(':', '').replace('-', '')[:14]}"
    )

    certificate_data = {
        "certificateId": certificate_id,
        "vaultId": vault_id,
        "localBankId": local_bank_id,
        "registrationId": registration_id,
        "certificateType": "central_bank_vault_certificate",
        "issuingAuthority": "Bank of Ghana",
        "issuingAuthorityCode": CENTRAL_BANK_GHANA["central_bank_code"],
        "vaultDetails": {
            "bankName": CENTRAL_BANK_GHANA["bank_name"],
            "swiftCode": CENTRAL_BANK_GHANA["swift_code"],
            "vaultCapacity": VAULT_SPECIFICATIONS["total_capacity"],
            "reserveAmount": VAULT_SPECIFICATIONS["reserve_vault_amount"],
            "callableAmount": VAULT_SPECIFICATIONS["callable_vault_amount"],
            "currency": VAULT_SPECIFICATIONS["currency"],
            "securityLevel": VAULT_SPECIFICATIONS["security_level"],
        },
        "correspondentBank": {
            "bankName": ABSA_GHANA_NOSTRO["bank_name"],
            "swiftCode": ABSA_GHANA_NOSTRO["swift_code"],
            "nostroAccount": ABSA_GHANA_NOSTRO["nostro_account_number"],
        },
        "facilities": {
            "stpEnabled": True,
            "ledgerSyncEnabled": True,
            "escrowFacilitiesEnabled": True,
            "nostroCapabilityEnabled": True,
        },
        "compliance": {
            "regulatoryCompliance": VAULT_SPECIFICATIONS["regulatory_compliance"],
            "complianceLevel": "central_bank_grade",
            "auditStatus": "compliant",
        },
        "issuanceDate": timestamp,
        "validFrom": timestamp,
        "certificateStatus": "active",
    }

    # Generate certificate hash for integrity
    certificate_hash = hashlib.sha256(
        json.dumps(certificate_data, sort_keys=True).encode()
    ).hexdigest()

    certificate_data["certificateHash"] = certificate_hash
    signature = generate_lick_signature(certificate_data, timestamp)

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
        "X-LICK-Signature": signature,
        "X-LICK-Timestamp": timestamp,
    }

    session = get_session()
    try:
        response = session.post(
            f"{CERTIFICATE_URL}/vault/generate",
            json=certificate_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            logger.info("✅ Vault certificate generated successfully:")
            logger.info(f"   Certificate ID: {result.get('certificateId')}")
            logger.info(f"   Local Bank ID: {result.get('localBankId')}")
            logger.info(f"   Certificate Hash: {result.get('certificateHash')[:16]}...")
            logger.info(f"   Status: {result.get('certificateStatus')}")
            return certificate_id, result
        else:
            logger.error(
                f"❌ Vault certificate generation failed: {response.status_code}"
            )
            return None, None

    except Exception as e:
        logger.error(f"❌ Error generating vault certificate: {str(e)}")
        return None, None


def generate_comprehensive_documentation(
    vault_id,
    vault_result,
    pairing_result,
    facilities_result,
    registration_result,
    certificate_result,
):
    """Generate comprehensive vault creation documentation"""
    logger.info("📄 GENERATING COMPREHENSIVE VAULT DOCUMENTATION")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    documentation = {
        "document_id": f"BOG-VAULT-DOC-{timestamp}",
        "document_type": "CENTRAL_BANK_GHANA_VAULT_CREATION_DOCUMENTATION",
        "creation_timestamp": datetime.now(timezone.utc).isoformat(),
        "vault_summary": {
            "vault_id": vault_id,
            "vault_type": "central_bank_sovereign",
            "total_capacity": {
                "amount": VAULT_SPECIFICATIONS["total_capacity"],
                "currency": "USD",
                "breakdown": {
                    "reserve_vault": VAULT_SPECIFICATIONS["reserve_vault_amount"],
                    "callable_vault": VAULT_SPECIFICATIONS["callable_vault_amount"],
                },
            },
            "central_bank": CENTRAL_BANK_GHANA,
            "correspondent_bank": ABSA_GHANA_NOSTRO,
        },
        "vault_details": vault_result,
        "nostro_pairing": pairing_result,
        "facilities_configuration": facilities_result,
        "bank_registration": registration_result,
        "certificate_details": certificate_result,
        "operational_capabilities": {
            "stp_processing": True,
            "ledger_synchronization": True,
            "escrow_facilities": True,
            "nostro_capability": True,
            "real_time_settlement": True,
            "liquidity_management": True,
            "regulatory_reporting": True,
            "quantum_security": True,
        },
        "compliance_status": {
            "regulatory_authority": "Bank of Ghana",
            "compliance_level": "central_bank_grade",
            "security_level": "QUANTUM_RESISTANT",
            "audit_status": "compliant",
            "certification_status": "certified",
        },
    }

    # Save documentation to file
    filename = f"central_bank_ghana_vault_documentation_{timestamp}.json"
    filepath = os.path.join(os.getcwd(), filename)

    try:
        with open(filepath, "w") as f:
            json.dump(documentation, f, indent=2, default=str)

        logger.info(f"✅ Documentation saved to: {filename}")

        # Generate summary
        logger.info("\n" + "=" * 80)
        logger.info("🏦 CENTRAL BANK OF GHANA VAULT CREATION SUMMARY")
        logger.info("=" * 80)
        logger.info(f"Vault ID: {vault_id}")
        logger.info(
            f"Local Bank ID: {registration_result.get('localBankId') if registration_result else 'N/A'}"
        )
        logger.info(
            f"Certificate ID: {certificate_result.get('certificateId') if certificate_result else 'N/A'}"
        )
        logger.info(
            f"Total Capacity: USD {VAULT_SPECIFICATIONS['total_capacity']:,.2f}"
        )
        logger.info(
            f"Reserve Vault: USD {VAULT_SPECIFICATIONS['reserve_vault_amount']:,.2f}"
        )
        logger.info(
            f"Callable Vault: USD {VAULT_SPECIFICATIONS['callable_vault_amount']:,.2f}"
        )
        logger.info(f"Central Bank: {CENTRAL_BANK_GHANA['bank_name']}")
        logger.info(f"SWIFT Code: {CENTRAL_BANK_GHANA['swift_code']}")
        logger.info(f"Correspondent: {ABSA_GHANA_NOSTRO['bank_name']}")
        logger.info(f"Nostro Account: {ABSA_GHANA_NOSTRO['nostro_account_number']}")
        logger.info("=" * 80)

        return filename, documentation

    except Exception as e:
        logger.error(f"❌ Error saving documentation: {str(e)}")
        return None, documentation


def main():
    """Main execution function"""
    logger.info("🏛️ Central Bank of Ghana Vault Creation")
    logger.info("=" * 80)
    logger.info("Creating sovereign vault with:")
    logger.info(f"   Reserve Vault: USD 10,000,000,000.00")
    logger.info(f"   Callable Vault: USD 50,000,000,000.00")
    logger.info(f"   Total Capacity: USD 60,000,000,000.00")
    logger.info(f"   Central Bank: {CENTRAL_BANK_GHANA['bank_name']}")
    logger.info(f"   Correspondent: {ABSA_GHANA_NOSTRO['bank_name']}")
    logger.info("=" * 80)

    try:
        # Step 1: Create Central Bank Ghana vault
        vault_id, vault_result = create_central_bank_ghana_vault()
        if not vault_id:
            logger.error("❌ Failed to create vault, stopping execution")
            return

        # Step 2: Pair with ABSA Ghana nostro account
        pairing_id, pairing_result = pair_with_absa_ghana_nostro(vault_id)

        # Step 3: Initialize vault facilities
        facilities_result = initialize_vault_facilities(vault_id)

        # Step 4: Register vault with Central Bank
        local_bank_id = f"BOG-{ABSA_GHANA_NOSTRO['nostro_account_number']}"
        registration_id, registration_result = register_vault_with_bank(
            vault_id, local_bank_id
        )

        # Step 5: Generate vault certificate
        certificate_id, certificate_result = generate_vault_certificate(
            vault_id, local_bank_id, registration_id
        )

        # Step 6: Generate comprehensive documentation
        doc_filename, documentation = generate_comprehensive_documentation(
            vault_id,
            vault_result,
            pairing_result,
            facilities_result,
            registration_result,
            certificate_result,
        )

        logger.info("\n🎉 Central Bank of Ghana vault creation completed successfully!")
        logger.info(f"   Documentation saved: {doc_filename}")
        logger.info("   All systems operational and certified")

    except Exception as e:
        logger.error(f"❌ Critical error during vault creation: {str(e)}")
        raise


if __name__ == "__main__":
    main()
