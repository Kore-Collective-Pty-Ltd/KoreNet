#!/usr/bin/env python3
"""
2B USD Joint Escrow Facility Creation Script
Creates multi-party escrow facility with Real Sunnex Limited, Alpha Refinery Limited, and Stanbic Uganda
Total escrow amount: 2B USD with multi-signature requirements
"""

import requests
import json
import logging
from datetime import datetime, timedelta
import os

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

KORENET_API_BASE = "https://api.korenet.cloud/v1"
KORENET_BEARER_TOKEN = os.getenv("KORENET_PROD_TOKEN", "your-bearer-token-here")


def create_2b_usd_joint_escrow_facility():
    """Create 2B USD joint escrow facility with multi-party structure"""

    headers = {
        "Authorization": f"Bearer {KORENET_BEARER_TOKEN}",
        "Content-Type": "application/json",
    }

    session = requests.Session()
    session.headers.update(headers)

    try:
        logger.info("Creating 2B USD Joint Escrow Facility...")
        escrow_payload = {
            "escrow_id": "joint-escrow-2b-usd-20250917",
            "escrow_name": "Real Sunnex Alpha Refinery Stanbic Uganda Joint Escrow - 2B USD",
            "escrow_type": "MULTI_PARTY_JOINT_ESCROW",
            "total_amount": 2000000000.00,
            "currency": "USD",
            "jurisdiction": "UGANDA",
            "parties": [
                {
                    "party_name": "REAL SUNNEX LIMITED",
                    "party_type": "CORPORATE_ENTITY",
                    "account_number": "9030018774606",
                    "bank_name": "Stanbic Bank Uganda Limited",
                    "swift_code": "SBICUGKX",
                    "contribution_amount": 666666666.67,
                    "contribution_percentage": 33.33,
                    "signing_authority": "Managing Director",
                    "address": "Lugogo, Kampala, Uganda",
                },
                {
                    "party_name": "ALPHA REFINERY LIMITED",
                    "party_type": "CORPORATE_ENTITY",
                    "account_number": "9030025516612",
                    "bank_name": "Stanbic Bank Uganda Limited",
                    "swift_code": "SBICUGKX",
                    "contribution_amount": 666666666.67,
                    "contribution_percentage": 33.33,
                    "signing_authority": "Chief Executive Officer",
                    "address": "Plot 3A, Speke Road Lane, Lugogo, Kampala Uganda",
                },
                {
                    "party_name": "STANBIC BANK UGANDA LIMITED",
                    "party_type": "FINANCIAL_INSTITUTION",
                    "account_number": "STANBIC-ESCROW-001",
                    "bank_name": "Stanbic Bank Uganda Limited",
                    "swift_code": "SBICUGKX",
                    "contribution_amount": 666666666.66,
                    "contribution_percentage": 33.34,
                    "signing_authority": "Managing Director",
                    "address": "Crested Towers, Hannington Road, Kampala, Uganda",
                },
            ],
            "escrow_terms": {
                "duration_months": 24,
                "start_date": datetime.now().isoformat(),
                "end_date": (datetime.now() + timedelta(days=730)).isoformat(),
                "release_conditions": [
                    "Unanimous consent of all three parties",
                    "Completion of specified project milestones",
                    "Regulatory approval from Bank of Uganda",
                    "Compliance with AML/KYC requirements",
                ],
                "dispute_resolution": {
                    "mechanism": "ARBITRATION",
                    "jurisdiction": "UGANDA",
                    "arbitration_center": "Uganda Arbitration and Mediation Centre",
                    "governing_law": "Laws of Uganda",
                },
            },
            "multi_signature_requirements": {
                "minimum_signatures": 2,
                "required_signatories": [
                    "Real Sunnex Managing Director",
                    "Alpha Refinery CEO",
                    "Stanbic Uganda Managing Director",
                    "General Benjii",
                    "BW Maiden",
                ],
                "signature_threshold": "2_of_5",
            },
            "compliance_requirements": {
                "aml_screening": True,
                "kyc_verification": True,
                "sanctions_check": True,
                "regulatory_reporting": True,
                "audit_trail": True,
                "bank_of_uganda_notification": True,
            },
        }

        escrow_response = session.post(
            f"{KORENET_API_BASE}/admin/escrow/create-joint", json=escrow_payload
        )
        logger.info(f"Joint Escrow Creation Response: {escrow_response.status_code}")

        logger.info("Initializing escrow accounts for all parties...")
        account_init_payload = {
            "escrow_id": "joint-escrow-2b-usd-20250917",
            "account_initialization": [
                {
                    "party": "REAL_SUNNEX_LIMITED",
                    "account_id": "escrow-real-sunnex-001",
                    "initial_deposit": 666666666.67,
                    "account_type": "ESCROW_PARTICIPANT",
                },
                {
                    "party": "ALPHA_REFINERY_LIMITED",
                    "account_id": "escrow-alpha-refinery-001",
                    "initial_deposit": 666666666.67,
                    "account_type": "ESCROW_PARTICIPANT",
                },
                {
                    "party": "STANBIC_BANK_UGANDA",
                    "account_id": "escrow-stanbic-uganda-001",
                    "initial_deposit": 666666666.66,
                    "account_type": "ESCROW_PARTICIPANT",
                },
            ],
        }

        account_response = session.post(
            f"{KORENET_API_BASE}/admin/escrow/initialize-accounts",
            json=account_init_payload,
        )
        logger.info(f"Account Initialization Response: {account_response.status_code}")

        logger.info("Setting up multi-signature wallet for escrow facility...")
        multisig_payload = {
            "escrow_id": "joint-escrow-2b-usd-20250917",
            "wallet_type": "MULTI_SIGNATURE_ESCROW",
            "signature_scheme": "2_of_5",
            "authorized_signers": [
                {
                    "name": "Real Sunnex Managing Director",
                    "role": "PARTY_REPRESENTATIVE",
                    "public_key": "real_sunnex_pubkey_001",
                },
                {
                    "name": "Alpha Refinery CEO",
                    "role": "PARTY_REPRESENTATIVE",
                    "public_key": "alpha_refinery_pubkey_001",
                },
                {
                    "name": "Stanbic Uganda Managing Director",
                    "role": "BANK_REPRESENTATIVE",
                    "public_key": "stanbic_uganda_pubkey_001",
                },
                {
                    "name": "General Benjii",
                    "role": "COMPLIANCE_OFFICER",
                    "public_key": "general_benjii_pubkey_001",
                },
                {
                    "name": "BW Maiden",
                    "role": "ESCROW_ADMINISTRATOR",
                    "public_key": "bw_maiden_pubkey_001",
                },
            ],
        }

        multisig_response = session.post(
            f"{KORENET_API_BASE}/admin/escrow/setup-multisig", json=multisig_payload
        )
        logger.info(f"Multi-Signature Setup Response: {multisig_response.status_code}")

        logger.info("Registering joint escrow facility with Bank of Uganda...")
        registration_payload = {
            "registration_type": "JOINT_ESCROW_FACILITY",
            "escrow_id": "joint-escrow-2b-usd-20250917",
            "total_amount": 2000000000.00,
            "currency": "USD",
            "parties_count": 3,
            "regulatory_compliance": {
                "bank_of_uganda_notification": True,
                "aml_compliance": True,
                "kyc_verification": True,
                "sanctions_screening": True,
                "regulatory_framework": "BANK_OF_UGANDA_ACT_2000",
                "compliance_officer": "General Benjii",
                "registration_date": datetime.now().isoformat(),
            },
        }

        registration_response = session.post(
            f"{KORENET_API_BASE}/admin/regulatory/register-escrow-uganda",
            json=registration_payload,
        )
        logger.info(
            f"Regulatory Registration Response: {registration_response.status_code}"
        )

        logger.info("Enabling production features for joint escrow facility...")
        production_features = {
            "escrow_id": "joint-escrow-2b-usd-20250917",
            "features": [
                "real_time_monitoring",
                "automated_compliance_checks",
                "multi_signature_enforcement",
                "regulatory_reporting",
                "audit_trail",
                "dispute_resolution_integration",
                "automated_release_conditions",
            ],
        }

        features_response = session.post(
            f"{KORENET_API_BASE}/admin/escrow/enable-production",
            json=production_features,
        )
        logger.info(f"Production Features Response: {features_response.status_code}")

        logger.info("2B USD Joint Escrow Facility creation completed successfully!")

        return {
            "escrow_creation": escrow_response.status_code,
            "account_initialization": account_response.status_code,
            "multisig_setup": multisig_response.status_code,
            "regulatory_registration": registration_response.status_code,
            "production_features": features_response.status_code,
        }

    except Exception as e:
        logger.error(f"Error creating joint escrow facility: {str(e)}")
        return {"error": str(e)}


if __name__ == "__main__":
    result = create_2b_usd_joint_escrow_facility()
    print(json.dumps(result, indent=2))
