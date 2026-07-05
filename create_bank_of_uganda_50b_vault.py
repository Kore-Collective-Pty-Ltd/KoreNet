#!/usr/bin/env python3
"""
Bank of Uganda Sovereign Vault Infrastructure Creation Script
Creates comprehensive vault infrastructure for Bank of Uganda with dual-currency structure:

USD Vaults:
- Reserve Vault: 15B USD
- Callable Institutional Vault: 20B USD  
- Infinity Vault: 15B USD
Total USD: 50B USD capacity

UGX Vaults (Ugandan Debt Settlement):
- UGX Sovereign Debt Settlement Vault: 115T UGX
Total UGX: 115,000,000,000,000 UGX
"""

import requests
import json
import logging
from datetime import datetime
import os

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

KORENET_API_BASE = "https://api.korenet.cloud/v1"
KORENET_BEARER_TOKEN = os.getenv("KORENET_PROD_TOKEN", "your-bearer-token-here")


def create_bank_of_uganda_vault_infrastructure():
    """Create comprehensive Bank of Uganda vault infrastructure"""

    headers = {
        "Authorization": f"Bearer {KORENET_BEARER_TOKEN}",
        "Content-Type": "application/json",
    }

    session = requests.Session()
    session.headers.update(headers)

    try:
        logger.info("Creating Bank of Uganda Reserve Vault (15B USD)...")
        reserve_vault_payload = {
            "vault_id": "bank-of-uganda-reserve-15b-001",
            "vault_name": "Bank of Uganda Reserve Vault - 15B USD",
            "vault_type": "SOVEREIGN_RESERVE",
            "jurisdiction": "UGANDA",
            "currency": "USD",
            "initial_balance": 15000000000.00,
            "bank_details": {
                "bank_name": "Bank of Uganda",
                "swift_code": "UGBAUGKA",
                "local_bank_id": "UG123456789",
                "branch_code": "001",
                "regulatory_framework": "BANK_OF_UGANDA_ACT_2000",
            },
            "vault_features": {
                "multi_signature": True,
                "compliance_monitoring": True,
                "regulatory_reporting": True,
                "audit_trail": True,
                "real_time_settlement": True,
            },
            "signing_authorities": [
                "Governor of Bank of Uganda",
                "Deputy Governor",
                "General Benjii",
                "BW Maiden",
            ],
        }

        reserve_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/create-sovereign",
            json=reserve_vault_payload,
        )
        logger.info(f"Reserve Vault Response: {reserve_response.status_code}")

        logger.info("Creating Bank of Uganda Callable Institutional Vault (20B USD)...")
        callable_vault_payload = {
            "vault_id": "bank-of-uganda-callable-20b-001",
            "vault_name": "Bank of Uganda Callable Institutional Vault - 20B USD",
            "vault_type": "CALLABLE_INSTITUTIONAL",
            "jurisdiction": "UGANDA",
            "currency": "USD",
            "initial_balance": 20000000000.00,
            "bank_details": {
                "bank_name": "Bank of Uganda",
                "swift_code": "UGBAUGKA",
                "local_bank_id": "UG123456789",
                "branch_code": "002",
                "regulatory_framework": "BANK_OF_UGANDA_ACT_2000",
            },
            "vault_features": {
                "callable_on_demand": True,
                "institutional_access": True,
                "compliance_monitoring": True,
                "regulatory_reporting": True,
                "audit_trail": True,
                "real_time_settlement": True,
            },
            "signing_authorities": [
                "Governor of Bank of Uganda",
                "Deputy Governor",
                "General Benjii",
                "BW Maiden",
            ],
        }

        callable_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/create-institutional",
            json=callable_vault_payload,
        )
        logger.info(f"Callable Vault Response: {callable_response.status_code}")

        logger.info("Creating Bank of Uganda Infinity Vault (15B USD)...")
        infinity_vault_payload = {
            "vault_id": "bank-of-uganda-infinity-15b-001",
            "vault_name": "Bank of Uganda Infinity Vault - 15B USD",
            "vault_type": "INFINITY_VAULT",
            "jurisdiction": "UGANDA",
            "currency": "USD",
            "initial_balance": 15000000000.00,
            "bank_details": {
                "bank_name": "Bank of Uganda",
                "swift_code": "UGBAUGKA",
                "local_bank_id": "UG123456789",
                "branch_code": "003",
                "regulatory_framework": "BANK_OF_UGANDA_ACT_2000",
            },
            "vault_features": {
                "unlimited_capacity": True,
                "sovereign_backing": True,
                "compliance_monitoring": True,
                "regulatory_reporting": True,
                "audit_trail": True,
                "real_time_settlement": True,
            },
            "signing_authorities": [
                "Governor of Bank of Uganda",
                "Deputy Governor",
                "General Benjii",
                "BW Maiden",
            ],
        }

        infinity_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/create-infinity",
            json=infinity_vault_payload,
        )
        logger.info(f"Infinity Vault Response: {infinity_response.status_code}")

        logger.info("Creating Bank of Uganda UGX Sovereign Debt Settlement Vault (115T UGX)...")
        ugx_debt_vault_payload = {
            "vault_id": "bank-of-uganda-ugx-debt-settlement-115t-001",
            "vault_name": "Bank of Uganda UGX Sovereign Debt Settlement Vault - 115T UGX",
            "vault_type": "SOVEREIGN_DEBT_SETTLEMENT",
            "jurisdiction": "UGANDA",
            "currency": "UGX",
            "initial_balance": 115000000000000.00,
            "bank_details": {
                "bank_name": "Bank of Uganda",
                "swift_code": "UGBAUGKA",
                "local_bank_id": "UG123456789",
                "branch_code": "004",
                "regulatory_framework": "BANK_OF_UGANDA_ACT_2000",
            },
            "vault_features": {
                "debt_settlement": True,
                "sovereign_backing": True,
                "multi_signature": True,
                "compliance_monitoring": True,
                "regulatory_reporting": True,
                "audit_trail": True,
                "real_time_settlement": True,
            },
            "signing_authorities": [
                "Governor of Bank of Uganda",
                "Deputy Governor",
                "General Benjii",
                "BW Maiden",
            ],
            "purpose": "Settlement of Ugandan Sovereign Debt Obligations",
        }

        ugx_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/create-sovereign",
            json=ugx_debt_vault_payload,
        )
        logger.info(f"UGX Debt Settlement Vault Response: {ugx_response.status_code}")

        logger.info("Registering vault infrastructure with Bank of Uganda...")
        registration_payload = {
            "registration_type": "SOVEREIGN_VAULT_INFRASTRUCTURE",
            "total_usd_capacity": 50000000000.00,
            "total_ugx_capacity": 115000000000000.00,
            "currencies": ["USD", "UGX"],
            "vault_structure": {
                "reserve_vault": "bank-of-uganda-reserve-15b-001",
                "callable_vault": "bank-of-uganda-callable-20b-001",
                "infinity_vault": "bank-of-uganda-infinity-15b-001",
                "ugx_debt_settlement_vault": "bank-of-uganda-ugx-debt-settlement-115t-001",
            },
            "purpose": "Sovereign Vault Infrastructure & Ugandan Debt Settlement",
            "regulatory_compliance": {
                "bank_of_uganda_approval": True,
                "regulatory_framework": "BANK_OF_UGANDA_ACT_2000",
                "compliance_officer": "General Benjii",
                "registration_date": datetime.now().isoformat(),
            },
        }

        registration_response = session.post(
            f"{KORENET_API_BASE}/admin/regulatory/register-uganda",
            json=registration_payload,
        )
        logger.info(f"Registration Response: {registration_response.status_code}")

        logger.info("Enabling production features for Bank of Uganda vaults...")
        production_features = {
            "vault_ids": [
                "bank-of-uganda-reserve-15b-001",
                "bank-of-uganda-callable-20b-001",
                "bank-of-uganda-infinity-15b-001",
                "bank-of-uganda-ugx-debt-settlement-115t-001",
            ],
            "features": [
                "real_time_settlement",
                "regulatory_reporting",
                "compliance_monitoring",
                "audit_trail",
                "multi_signature",
                "sovereign_backing",
            ],
        }

        features_response = session.post(
            f"{KORENET_API_BASE}/admin/vaults/enable-production",
            json=production_features,
        )
        logger.info(f"Production Features Response: {features_response.status_code}")

        logger.info(
            "Bank of Uganda vault infrastructure creation completed: $50B USD + 115T UGX!"
        )

        return {
            "reserve_vault": reserve_response.status_code,
            "callable_vault": callable_response.status_code,
            "infinity_vault": infinity_response.status_code,
            "ugx_debt_settlement_vault": ugx_response.status_code,
            "registration": registration_response.status_code,
            "production_features": features_response.status_code,
        }

    except Exception as e:
        logger.error(f"Error creating Bank of Uganda vault infrastructure: {str(e)}")
        return {"error": str(e)}


if __name__ == "__main__":
    result = create_bank_of_uganda_vault_infrastructure()
    print(json.dumps(result, indent=2))
