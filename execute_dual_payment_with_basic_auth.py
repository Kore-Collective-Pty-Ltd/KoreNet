#!/usr/bin/env python3
"""
Dual Payment Orchestrator with Basic Authentication
Uses bryan@korenett.cloud credentials for server-side execution
"""

import os
import sys
import json
import time
import requests
import logging
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, Optional
import uuid
import base64

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
USERNAME = "bryan@korenett.cloud"
PASSWORD = os.environ["KORENET_SUPERADMIN_PASSWORD"]

# Payment configurations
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
        "contact_phone": "+12404756858"
    },
    "purpose": "Escrow settlement — client funds deposit, visible & spendable on posting",
    "charge_type": "OUR",
    "value_date": "T+0",
    "risk_classification": "international",
    "auto_approve": True,
    "signature_override": True,
    "enable_real_bank_polling": True,
    "superadmin_override": True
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
        "branch_code": "250655",
        "contact_name": "BW Maiden",
        "contact_email": "bryan@korechain.cloud"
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
    "superadmin_override": True
}

def make_api_call(endpoint: str, method: str = "POST", data: Optional[Dict] = None, params: Optional[Dict] = None) -> Dict[str, Any]:
    """Make API call with basic authentication"""
    try:
        url = f"{API_BASE_URL}{endpoint}"
        
        # Create basic auth header
        credentials = f"{USERNAME}:{PASSWORD}"
        basic_auth = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
        
        headers = {
            "Authorization": f"Basic {basic_auth}",
            "Content-Type": "application/json",
            "x-superadmin-override": "true",
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "direct",
            "idempotency_key": str(uuid.uuid4())
        }
        
        logger.info(f"Making {method} request to {url}")
        logger.info(f"Using Basic Auth for: {USERNAME}")
        
        if method == "POST":
            response = requests.post(url, json=data, headers=headers, timeout=60)
        elif method == "GET":
            response = requests.get(url, params=params, headers=headers, timeout=60)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        logger.info(f"Response status: {response.status_code}")
        
        if response.status_code in [200, 201]:
            return {"success": True, "data": response.json(), "status_code": response.status_code}
        else:
            logger.error(f"API call failed: {response.status_code} - {response.text}")
            return {"success": False, "error": f"{response.status_code} - {response.text}", "status_code": response.status_code}
    
    except Exception as e:
        logger.error(f"Exception during API call: {e}")
        return {"success": False, "error": str(e)}

def execute_payment_with_basic_auth(payment_config: Dict[str, Any], payment_name: str) -> Dict[str, Any]:
    """Execute single payment with basic authentication"""
    logger.info(f"\n{'='*80}")
    logger.info(f"EXECUTING {payment_name}")
    logger.info(f"{'='*80}")
    
    result = {
        "payment_name": payment_name,
        "payment_id": payment_config["payment_id"],
        "amount": payment_config["amount"],
        "currency": payment_config["currency"],
        "beneficiary": payment_config["beneficiary"]["account_name"],
        "success": False
    }
    
    try:
        # Generate KoreID and UETR
        kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:8].upper()}"
        uetr = str(uuid.uuid4())
        trn = f"TRN-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        logger.info(f"KoreID: {kore_id}")
        logger.info(f"UETR: {uetr}")
        logger.info(f"TRN: {trn}")
        
        result["kore_id"] = kore_id
        result["uetr"] = uetr
        result["trn"] = trn
        
        # Step 1: Initiate escrow settlement with basic auth
        logger.info(f"\nStep 1: Initiating escrow settlement with basic auth...")
        
        escrow_request = {
            "koreId": kore_id,
            "uetr": uetr,
            "trn": trn,
            **payment_config
        }
        
        # Try GlobalPaymentEscrowOrchestrator endpoint
        escrow_response = make_api_call("/escrow/global-payment-escrow-orchestrator/initiate", "POST", escrow_request)
        
        if not escrow_response.get("success"):
            # Fallback to ComprehensiveSettlementOrchestrator
            logger.info("Trying ComprehensiveSettlementOrchestrator endpoint...")
            escrow_response = make_api_call("/escrow/comprehensive-settlement-orchestrator/initiate", "POST", escrow_request)
        
        if not escrow_response.get("success"):
            # Fallback to basic escrow settlement endpoint
            logger.info("Trying basic escrow settlement endpoint...")
            escrow_response = make_api_call("/escrow/settlement/initiate", "POST", escrow_request)
        
        if escrow_response.get("success"):
            logger.info(f"✅ Escrow initiated successfully")
            result["escrow_id"] = escrow_response.get("data", {}).get("escrow_id", "N/A")
            result["status"] = "INITIATED"
            result["success"] = True
            return result
        else:
            error_msg = escrow_response.get("error", "Unknown error")
            logger.error(f"Escrow initiation failed: {error_msg}")
            result["error"] = f"Escrow initiation failed: {error_msg}"
            result["status"] = "FAILED"
            return result
    
    except Exception as e:
        logger.error(f"Exception in payment execution: {e}")
        result["error"] = str(e)
        result["status"] = "EXCEPTION"
        return result

def execute_dual_payments_parallel() -> Dict[str, Any]:
    """Execute both payments in parallel with basic auth"""
    logger.info("\n" + "="*80)
    logger.info("DUAL PAYMENT ORCHESTRATOR - BASIC AUTH MODE")
    logger.info("="*80)
    logger.info(f"Authentication: {USERNAME}")
    logger.info(f"Payment 1: ${PAYMENT_1_USD['amount']:,.2f} USD to {PAYMENT_1_USD['beneficiary']['account_name']}")
    logger.info(f"Payment 2: R{PAYMENT_2_ZAR['amount']:,.2f} ZAR to {PAYMENT_2_ZAR['beneficiary']['account_name']}")
    logger.info("="*80 + "\n")
    
    # Execute both payments in parallel
    results = {}
    with ThreadPoolExecutor(max_workers=2) as executor:
        future_usd = executor.submit(execute_payment_with_basic_auth, PAYMENT_1_USD, "Payment 1: $2B USD to Hire One Vet")
        future_zar = executor.submit(execute_payment_with_basic_auth, PAYMENT_2_ZAR, "Payment 2: 50K ZAR to BW Maiden")
        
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
    logger.info("Starting dual payment execution with basic authentication")
    logger.info(f"API Base URL: {API_BASE_URL}")
    logger.info(f"Username: {USERNAME}")
    
    # Execute dual payments
    start_time = time.time()
    results = execute_dual_payments_parallel()
    execution_time = time.time() - start_time
    
    # Summary
    logger.info("\n" + "="*80)
    logger.info("EXECUTION SUMMARY")
    logger.info("="*80)
    logger.info(f"Total execution time: {execution_time:.2f} seconds")
    logger.info(f"Payments executed: {len(results)}")
    logger.info(f"Successful: {sum(1 for r in results.values() if r.get('success'))}")
    logger.info(f"Failed: {sum(1 for r in results.values() if not r.get('success'))}")
    
    # Save results
    output_file = f"dual_payment_basic_auth_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    logger.info(f"\nResults saved to: {output_file}")
    logger.info("="*80 + "\n")
    
    return results

if __name__ == "__main__":
    main()
