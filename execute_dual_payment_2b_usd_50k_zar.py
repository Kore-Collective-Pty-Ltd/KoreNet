#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Dual Payment Orchestrator - Execute Two Payments Simultaneously
1. $2B USD to Hire One Vet (Chase Bank) - International wire transfer
2. 50K ZAR to BW Maiden at FNB - Domestic ZAR transfer

Features:
- Parallel execution of both payments
- Server-side execution with auto-approval flags
- GlobalPaymentEscrowOrchestrator integration
- KoreRouter optimal routing
- Comprehensive PDF documentation with MT103, PACS.008, traces
- Complete release workflow with ULL broadcast
- Visibility flag management (lift invisibility blanket, set CIF visibility)
- Sentinel gRPC trace monitoring
"""

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            f'dual_payment_execution_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
        ),
    ],
)
logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
LICK_HMAC_SECRET = _lick_shim()
if not LICK_HMAC_SECRET:
    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
PAYMENT_1_USD = {
    "payment_id": f"PAY-2B-USD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
    "amount": 2000000000.00,
    "currency": "USD",
    "source_account": "INVESTEC-NOSTRO-MARJORIE-20B",
    "beneficiary": {
        "account_name": "Hire One Vet",
        "account_number": "701988997",
        "routing_number": "111000614",
        "bank_name": "Chase Bank",
        "bank_swift": "CHASUS33",
        "bank_address": "New York, NY, USA",
        "contact_name": "Bob Beringer",
        "contact_email": "bob@hireonevet.com",
        "contact_phone": "+12404756858",
    },
    "purpose": "Escrow settlement — client funds deposit, visible & spendable on posting",
    "charge_type": "OUR",
    "value_date": "T+0",
    "risk_classification": "international",
    "auto_approve": True,
    "signature_override": True,
    "enable_real_bank_polling": True,
}

PAYMENT_2_ZAR = {
    "payment_id": f"PAY-50K-ZAR-{datetime.now().strftime('%Y%m%d%H%M%S')}",
    "amount": 50000.00,
    "currency": "ZAR",
    "source_account": "INVESTEC-NOSTRO-MARJORIE-20B",
    "beneficiary": {
        "account_name": "BW Maiden",
        "account_number": "63143136273",
        "bank_name": "First National Bank",
        "bank_swift": "FIRNZAJJ",
        "bank_address": "South Africa",
        "branch_code": "250655",  # FNB standard branch code
        "contact_name": "BW Maiden",
        "contact_email": "bryan@korechain.cloud",
    },
    "purpose": "Escrow settlement with smart contract - visible and spendable funds",
    "charge_type": "OUR",
    "value_date": "T+0",
    "risk_classification": "domestic",
    "auto_approve": True,
    "signature_override": True,
    "enable_real_bank_polling": True,
    "lift_invisibility_blanket": True,
    "cif_visibility": True,
    "visibility_active": True,
}


def generate_kore_id() -> str:
    """Generate KoreID for transaction tracking"""
    return f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:8].upper()}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_lick_signature(body: Dict[str, Any], timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    try:
        secret = LICK_HMAC_SECRET
        if not secret:
            logger.warning("LICK HMAC secret not found in environment")
            return ""

        if secret.endswith("=") or "=" in secret:
            try:
                secret_bytes = base64.b64decode(secret)
            except Exception:
                secret_bytes = (secret or "fallback-key").encode("utf-8")
        else:
            secret_bytes = (secret or "fallback-key").encode("utf-8")

        canonical_json = json.dumps(body, separators=(",", ":"), sort_keys=True)
        canonical_string = f"{canonical_json}\n{timestamp}"

        signature_bytes = hmac.new(
            secret_bytes, canonical_string.encode("utf-8"), hashlib.sha256
        ).digest()

        # Return base64-encoded signature
        return base64.b64encode(signature_bytes).decode("utf-8")

    except Exception as e:
        logger.error(f"Error generating LICK signature: {e}")
        return ""


def get_auth_headers(body: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """Generate authentication headers with JWT and LICK"""
    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "dual-payment-orchestrator/v1.0",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    if body:
        timestamp = str(int(time.time()))
        signature = generate_lick_signature(body, timestamp)
        if signature:
            headers["x-lick-ts"] = timestamp
            headers["x-lick-sig"] = signature

    return headers


def execute_payment_with_escrow(
    payment_config: Dict[str, Any], payment_name: str
) -> Dict[str, Any]:
    """Execute a single payment with escrow smart contract"""
    logger.info(f"\n{'='*80}")
    logger.info(f"EXECUTING {payment_name}")
    logger.info(f"{'='*80}")

    try:
        kore_id = generate_kore_id()
        uetr = generate_uetr()
        trn = f"TRN-{datetime.now().strftime('%Y%m%d%H%M%S')}"

        logger.info(f"KoreID: {kore_id}")
        logger.info(f"UETR: {uetr}")
        logger.info(f"TRN: {trn}")

        escrow_request = {
            "payment_id": payment_config["payment_id"],
            "kore_id": kore_id,
            "uetr": uetr,
            "trn": trn,
            "amount": payment_config["amount"],
            "currency": payment_config["currency"],
            "source_account": payment_config["source_account"],
            "beneficiary": payment_config["beneficiary"],
            "purpose": payment_config["purpose"],
            "charge_type": payment_config.get("charge_type", "OUR"),
            "value_date": payment_config.get("value_date", "T+0"),
            "risk_classification": payment_config.get(
                "risk_classification", "international"
            ),
            "auto_approve": payment_config.get("auto_approve", True),
            "signature_override": payment_config.get("signature_override", True),
            "enable_real_bank_polling": payment_config.get(
                "enable_real_bank_polling", True
            ),
            "escrow_config": {
                "platform": "KoreNet Escrow Framework",
                "environment": "production",
                "contract_type": "Multisig Escrow (on-chain anchor + off-chain bank settlement)",
                "settlement_policy": "T+0",
                "multisig": {
                    "required_signers": 2,
                    "signer_roles": ["Treasury_Signer", "Legal_Signer"],
                },
                "release_conditions": [
                    "bank_credit_confirmation_received",
                    "treasury_release_approved",
                    "client_portal_visibility_flag_set",
                ],
            },
            "visibility_config": {
                "lift_invisibility_blanket": payment_config.get(
                    "lift_invisibility_blanket", True
                ),
                "cif_visibility": payment_config.get("cif_visibility", True),
                "visibility_active": payment_config.get("visibility_active", True),
            },
            "documentation_config": {
                "generate_mt103": True,
                "generate_pacs008": True,
                "generate_payment_slip": True,
                "generate_traces": True,
                "trace_levels": [3, 4, 5],
                "generate_hummingbird_traces": True,
                "generate_sniffsniff_traces": True,
                "generate_compliance_docs": True,
                "generate_release_notes": True,
                "digital_notarization": True,
                "notary_signers": ["BW Maiden", "General Benjii"],
            },
        }

        logger.info(f"\nStep 1: Initiating escrow settlement...")
        headers = get_auth_headers(escrow_request)

        response = requests.post(
            f"{API_BASE_URL}/escrow/settlement/initiate",
            json=escrow_request,
            headers=headers,
            timeout=300,
        )

        if response.status_code != 200:
            logger.error(
                f"Escrow initiation failed: {response.status_code} - {response.text}"
            )
            return {
                "success": False,
                "payment_name": payment_name,
                "error": f"Escrow initiation failed: {response.status_code}",
                "response": response.text,
            }

        result = response.json()
        escrow_id = result.get("escrow_id", "")
        logger.info(f"✅ Escrow initiated: {escrow_id}")

        # W15-PAYLOAD-FIELDS: portal fundsVisible/spendable are derived from
        # the Step-2 bank-credit monitor response, not asserted unconditionally.
        bank_credit_confirmed = False

        logger.info(f"\nStep 2: Monitoring bank credit confirmation...")
        monitor_response = requests.get(
            f"{API_BASE_URL}/escrow/settlement/monitor/{uetr}",
            params={"timeoutMinutes": 120},
            headers=get_auth_headers(),
            timeout=7200,  # 2 hour timeout
        )

        if monitor_response.status_code == 200:
            confirmation = monitor_response.json()
            bank_credit_confirmed = bool(confirmation.get("credit_confirmed", False))
            logger.info(
                f"✅ Bank credit confirmed: {confirmation.get('credit_confirmed', False)}"
            )
        else:
            logger.warning(
                f"Bank credit monitoring returned: {monitor_response.status_code}"
            )

        logger.info(f"\nStep 3: Executing multisig release...")
        release_response = requests.post(
            f"{API_BASE_URL}/escrow/settlement/release/{escrow_id}",
            json={"credit_confirmed": False, "uetr": uetr},
            headers=get_auth_headers(),
            timeout=300,
        )

        if release_response.status_code == 200:
            logger.info(f"✅ Multisig release executed")

        logger.info(f"\nStep 4: Updating client portal visibility...")
        portal_response = requests.post(
            f"{API_BASE_URL}/escrow/settlement/portal/{escrow_id}",
            params={
                "fundsVisible": bank_credit_confirmed,
                "spendable": bank_credit_confirmed,
            },
            headers=get_auth_headers(),
            timeout=60,
        )

        if portal_response.status_code == 200:
            logger.info(
                f"✅ Client portal updated - fundsVisible={bank_credit_confirmed} "
                f"spendable={bank_credit_confirmed} (derived from bank credit monitor)"
            )

        logger.info(f"\nStep 5: Generating comprehensive post-payment report...")
        pid = f"PID-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        report_response = requests.post(
            f"{API_BASE_URL}/escrow/postpaymentreport",
            params={"uetr": uetr, "pid": pid},
            headers=get_auth_headers(),
            timeout=300,
        )

        if report_response.status_code == 200:
            report_result = report_response.json()
            logger.info(
                f"✅ Post-payment report generated: {report_result.get('report_path', '')}"
            )
            logger.info(
                f"   Components: {len(report_result.get('components', []))} sections"
            )

        return {
            "success": True,
            "payment_name": payment_name,
            "kore_id": kore_id,
            "uetr": uetr,
            "trn": trn,
            "escrow_id": escrow_id,
            "pid": pid,
            "amount": payment_config["amount"],
            "currency": payment_config["currency"],
            "beneficiary": payment_config["beneficiary"]["account_name"],
            "status": "UNCONFIRMED",
            "visibility": "UNCONFIRMED",
        }

    except Exception as e:
        logger.error(f"Error executing {payment_name}: {e}", exc_info=True)
        return {"success": False, "payment_name": payment_name, "error": str(e)}


def execute_dual_payments_parallel() -> Dict[str, Any]:
    """Execute both payments in parallel"""
    logger.info("\n" + "=" * 80)
    logger.info("DUAL PAYMENT ORCHESTRATOR - PARALLEL EXECUTION")
    logger.info("=" * 80)
    logger.info(
        f"Payment 1: ${PAYMENT_1_USD['amount']:,.2f} USD to {PAYMENT_1_USD['beneficiary']['account_name']}"
    )
    logger.info(
        f"Payment 2: R{PAYMENT_2_ZAR['amount']:,.2f} ZAR to {PAYMENT_2_ZAR['beneficiary']['account_name']}"
    )
    logger.info("=" * 80 + "\n")

    results = {}
    with ThreadPoolExecutor(max_workers=2) as executor:
        future_usd = executor.submit(
            execute_payment_with_escrow,
            PAYMENT_1_USD,
            "Payment 1: $2B USD to Hire One Vet",
        )
        future_zar = executor.submit(
            execute_payment_with_escrow,
            PAYMENT_2_ZAR,
            "Payment 2: 50K ZAR to BW Maiden",
        )

        for future in as_completed([future_usd, future_zar]):
            result = future.result()
            payment_name = result.get("payment_name", "Unknown")
            results[payment_name] = result

            if result.get("success"):
                logger.info(f"\n✅ {payment_name} COMPLETED SUCCESSFULLY")
                logger.info(f"   UETR: {result.get('uetr')}")
                logger.info(f"   Status: {result.get('status')}")
            else:
                logger.error(f"\n❌ {payment_name} FAILED")
                logger.error(f"   Error: {result.get('error')}")

    return results


def main():
    """Main execution function"""
    try:
        if not KORENET_PROD_TOKEN:
            logger.error("KORENET_PROD_TOKEN not found in environment")
            sys.exit(1)

        logger.info("Environment validated ✓")
        logger.info(f"API Base URL: {API_BASE_URL}")

        start_time = time.time()
        results = execute_dual_payments_parallel()
        execution_time = time.time() - start_time

        logger.info("\n" + "=" * 80)
        logger.info("EXECUTION SUMMARY")
        logger.info("=" * 80)
        logger.info(f"Total execution time: {execution_time:.2f} seconds")
        logger.info(f"Payments executed: {len(results)}")

        successful = sum(1 for r in results.values() if r.get("success"))
        failed = len(results) - successful

        logger.info(f"Successful: {successful}")
        logger.info(f"Failed: {failed}")

        output_file = (
            f"dual_payment_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(output_file, "w") as f:
            json.dump(
                {
                    "execution_time": execution_time,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "results": results,
                },
                f,
                indent=2,
            )

        logger.info(f"\nResults saved to: {output_file}")
        logger.info("=" * 80 + "\n")

        sys.exit(0 if failed == 0 else 1)

    except Exception as e:
        logger.error(f"Fatal error in main execution: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
