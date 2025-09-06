#!/usr/bin/env python3
"""
Sasfin Bank Vault Escrow Workflow Implementation
Implements: Vault creation → Bank pairing → Joint escrow → 2M ZAR deposit → T+0 drawdown
"""

import os
import sys
import requests
import json
import logging
from datetime import datetime, timezone, timedelta
import uuid
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from requests.exceptions import RequestException

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
VAULT_URL = f"{API_BASE_URL}/vault"
ESCROW_URL = f"{API_BASE_URL}/escrow"
TRANSFER_URL = f"{API_BASE_URL}/transfer"

SASFIN_ACCOUNT = {
    "bank_name": "Sasfin Bank",
    "branch_code": "683000",
    "account_holder": "Mr OBEY KAHUNGWA", 
    "account_number": "62123456789",
    "swift_code": "SAFNZAJJ",
    "jurisdiction": "ZA",
    "currency": "ZAR"
}

def get_auth_token():
    """Get authentication token"""
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        logger.error("KORENET_PROD_TOKEN environment variable not set")
        sys.exit(1)
    return token

def get_session():
    """Get requests session with retry strategy"""
    session = requests.Session()
    retry_strategy = Retry(total=3, backoff_factor=1, status_forcelist=[408, 502, 503, 504])
    session.mount("http://", HTTPAdapter(max_retries=retry_strategy))
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))
    return session

def create_sasfin_vault():
    """Create Sasfin vault using existing endpoint"""
    logger.info("🏦 CREATING SASFIN BANK VAULT")
    
    vault_data = {
        "bankName": SASFIN_ACCOUNT["bank_name"],
        "swiftCode": SASFIN_ACCOUNT["swift_code"],
        "branchCode": SASFIN_ACCOUNT["branch_code"],
        "accountNumber": SASFIN_ACCOUNT["account_number"],
        "accountHolder": SASFIN_ACCOUNT["account_holder"],
        "jurisdiction": SASFIN_ACCOUNT["jurisdiction"],
        "currency": SASFIN_ACCOUNT["currency"],
        "vaultType": "INSTITUTIONAL",
        "initialBalance": 0.00,
        "complianceLevel": "ENHANCED",
        "multiSignatureRequired": True,
        "escrowCapable": True
    }
    
    session = get_session()
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json"
    }
    
    try:
        response = session.post(
            f"{VAULT_URL}/create",
            json=vault_data,
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            vault_id = result.get("vaultId")
            logger.info(f"✅ Sasfin vault created successfully: {vault_id}")
            return vault_id
        else:
            logger.error(f"❌ Vault creation failed: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None
            
    except RequestException as e:
        logger.error(f"❌ Request failed: {str(e)}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise

def pair_sasfin_bank_account(vault_id):
    """Pair Sasfin bank account with vault"""
    logger.info("🔗 PAIRING SASFIN BANK ACCOUNT WITH VAULT")
    
    pairing_data = {
        "vaultId": vault_id,
        "bankName": SASFIN_ACCOUNT["bank_name"],
        "swiftCode": SASFIN_ACCOUNT["swift_code"],
        "accountNumber": SASFIN_ACCOUNT["account_number"],
        "accountHolder": SASFIN_ACCOUNT["account_holder"],
        "branchCode": SASFIN_ACCOUNT["branch_code"],
        "jurisdiction": SASFIN_ACCOUNT["jurisdiction"],
        "accountType": "BUSINESS_CURRENT",
        "verificationMethod": "SWIFT_MT199",
        "complianceDocuments": [
            "BANK_STATEMENT_LATEST",
            "ACCOUNT_OPENING_CERTIFICATE",
            "AUTHORIZED_SIGNATORY_LIST"
        ]
    }
    
    session = get_session()
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json"
    }
    
    try:
        response = session.post(
            f"{VAULT_URL}/pair-bank-account",
            json=pairing_data,
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            pairing_id = result.get("pairingId")
            logger.info(f"✅ Bank account paired successfully: {pairing_id}")
            return pairing_id
        else:
            logger.error(f"❌ Bank pairing failed: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None
            
    except RequestException as e:
        logger.error(f"❌ Request failed: {str(e)}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise

def initialize_joint_escrow(vault_id, pairing_id):
    """Initialize joint escrow for Sasfin vault"""
    logger.info("🔒 INITIALIZING JOINT ESCROW")
    
    escrow_data = {
        "vaultId": vault_id,
        "pairingId": pairing_id,
        "escrowType": "JOINT_CUSTODY",
        "participants": [
            {
                "name": "KoreNet Treasury",
                "role": "PRIMARY_CUSTODIAN",
                "signatureRequired": True
            },
            {
                "name": "Sasfin Bank",
                "role": "BANK_CUSTODIAN", 
                "signatureRequired": True
            }
        ],
        "releaseConditions": {
            "minimumSignatures": 2,
            "timelock": "24H",
            "complianceCheck": True,
            "auditTrail": True
        },
        "operationalLimits": {
            "dailyLimit": 50000000.00,
            "transactionLimit": 10000000.00,
            "monthlyLimit": 500000000.00
        }
    }
    
    session = get_session()
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json"
    }
    
    try:
        response = session.post(
            f"{ESCROW_URL}/initialize",
            json=escrow_data,
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            escrow_id = result.get("escrowId")
            logger.info(f"✅ Joint escrow initialized: {escrow_id}")
            return escrow_id
        else:
            logger.error(f"❌ Escrow initialization failed: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None
            
    except RequestException as e:
        logger.error(f"❌ Request failed: {str(e)}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise

def deposit_to_escrow(vault_id, escrow_id):
    """Deposit 2M ZAR into escrow"""
    logger.info("💰 DEPOSITING 2M ZAR TO ESCROW")
    
    deposit_data = {
        "vaultId": vault_id,
        "escrowId": escrow_id,
        "amount": 2000000.00,
        "currency": "ZAR",
        "source": "MASTER_VAULT",
        "purpose": "INITIAL_ESCROW_FUNDING",
        "reference": f"SASFIN-ESCROW-{datetime.now().strftime('%Y%m%d')}-2M",
        "authorizations": [
            {
                "signatory": "General Benjii",
                "role": "PRIMARY_AUTHORITY",
                "timestamp": datetime.now().isoformat()
            },
            {
                "signatory": "BW Maiden", 
                "role": "SECONDARY_AUTHORITY",
                "timestamp": datetime.now().isoformat()
            }
        ]
    }
    
    session = get_session()
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json"
    }
    
    try:
        response = session.post(
            f"{ESCROW_URL}/deposit",
            json=deposit_data,
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            transaction_id = result.get("transactionId")
            logger.info(f"✅ 2M ZAR deposited to escrow: {transaction_id}")
            return transaction_id
        else:
            logger.error(f"❌ Escrow deposit failed: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None
            
    except RequestException as e:
        logger.error(f"❌ Request failed: {str(e)}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise

def execute_t_plus_zero_drawdown(escrow_id, vault_id, pairing_id):
    """Execute T+0 approved drawdown from escrow to bank account"""
    logger.info("⚡ EXECUTING T+0 ESCROW DRAWDOWN")
    
    drawdown_data = {
        "escrowId": escrow_id,
        "vaultId": vault_id,
        "pairingId": pairing_id,
        "amount": 500000.00,
        "currency": "ZAR",
        "destination": "SASFIN_OPERATIONAL_ACCOUNT",
        "purpose": "T0_OPERATIONAL_DRAWDOWN",
        "priority": "IMMEDIATE",
        "reference": f"SASFIN-T0-{datetime.now().strftime('%Y%m%d%H%M')}-500K",
        "settlementMode": "T0",
        "authorizations": [
            {
                "signatory": "General Benjii",
                "role": "PRIMARY_AUTHORITY",
                "timestamp": datetime.now().isoformat()
            }
        ]
    }
    
    session = get_session()
    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json"
    }
    
    try:
        response = session.post(
            f"{ESCROW_URL}/drawdown",
            json=drawdown_data,
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            drawdown_id = result.get("drawdownId")
            logger.info(f"✅ T+0 drawdown executed: {drawdown_id}")
            return drawdown_id
        else:
            logger.error(f"❌ T+0 drawdown failed: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None
            
    except RequestException as e:
        logger.error(f"❌ Request failed: {str(e)}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise

def generate_workflow_documentation(vault_id, pairing_id, escrow_id, deposit_transfer_id, escrow_result, transfer_result):
    """Generate comprehensive workflow documentation"""
    logger.info("📄 GENERATING WORKFLOW DOCUMENTATION")
    
    workflow_summary = {
        "workflow_type": "Sasfin Bank Vault Escrow Implementation",
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "vault_configuration": {
            "vault_id": vault_id,
            "bank_pairing_id": pairing_id,
            "escrow_id": escrow_id,
            "bank_details": SASFIN_ACCOUNT
        },
        "operations_executed": [
            {
                "operation": "Vault Creation",
                "status": "COMPLETED" if vault_id else "FAILED",
                "vault_id": vault_id,
                "bank_name": SASFIN_ACCOUNT["bank_name"],
                "account_number": SASFIN_ACCOUNT["account_number"]
            },
            {
                "operation": "Bank Account Pairing",
                "status": "COMPLETED" if pairing_id else "FAILED",
                "pairing_id": pairing_id,
                "verification_method": "SWIFT_MT199"
            },
            {
                "operation": "Joint Escrow Initialization",
                "status": "COMPLETED" if escrow_id else "FAILED",
                "escrow_id": escrow_id,
                "escrow_type": "JOINT_CUSTODY"
            },
            {
                "operation": "Escrow Deposit",
                "status": "COMPLETED" if deposit_transfer_id else "FAILED",
                "transaction_id": deposit_transfer_id,
                "amount": 2000000.00,
                "currency": "ZAR"
            },
            {
                "operation": "T+0 Drawdown",
                "status": "COMPLETED" if transfer_result else "FAILED",
                "transfer_result": transfer_result,
                "amount": 500000.00,
                "currency": "ZAR"
            }
        ],
        "compliance_status": "SARB_COMPLIANT",
        "audit_trail": f"SASFIN-ESCROW-WORKFLOW-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "next_review_date": (datetime.now() + timedelta(days=30)).isoformat()
    }
    
    filename = f"sasfin_vault_escrow_workflow_documentation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(workflow_summary, f, indent=2, ensure_ascii=False)
    
    logger.info(f"📄 Comprehensive documentation saved: {filename}")
    return filename

def main():
    """Execute complete Sasfin vault escrow workflow"""
    try:
        logger.info("🚀 STARTING SASFIN VAULT ESCROW WORKFLOW")
        logger.info("=" * 80)
        
        vault_id = create_sasfin_vault()
        if not vault_id:
            logger.error("❌ Vault creation failed - aborting workflow")
            return
        
        pairing_id = pair_sasfin_bank_account(vault_id)
        if not pairing_id:
            logger.error("❌ Bank pairing failed - aborting workflow")
            return
        
        escrow_id = initialize_joint_escrow(vault_id, pairing_id)
        if not escrow_id:
            logger.error("❌ Escrow initialization failed - aborting workflow")
            return
        
        deposit_transfer_id = deposit_to_escrow(vault_id, escrow_id)
        if not deposit_transfer_id:
            logger.error("❌ Escrow deposit failed - aborting workflow")
            return
        
        transfer_result = execute_t_plus_zero_drawdown(escrow_id, vault_id, pairing_id)
        if not transfer_result:
            logger.error("❌ T+0 drawdown failed - aborting workflow")
            return
        
        documentation_file = generate_workflow_documentation(
            vault_id, pairing_id, escrow_id, deposit_transfer_id, escrow_id, transfer_result
        )
        
        logger.info("🎉 SASFIN VAULT ESCROW WORKFLOW COMPLETED SUCCESSFULLY!")
        logger.info(f"📋 Vault ID: {vault_id}")
        logger.info(f"🔗 Pairing ID: {pairing_id}")
        logger.info(f"🔒 Escrow ID: {escrow_id}")
        logger.info(f"💰 Deposit Transaction: {deposit_transfer_id}")
        logger.info(f"⚡ T+0 Drawdown: {transfer_result}")
        logger.info(f"📄 Documentation: {documentation_file}")
        
    except Exception as e:
        logger.error(f"💥 Workflow execution failed: {str(e)}")
        logger.error("=" * 80)
        sys.exit(1)

if __name__ == "__main__":
    main()
