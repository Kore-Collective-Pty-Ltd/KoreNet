#!/usr/bin/env python3
"""
Dual Payment Orchestrator using JWT Bearer Authentication
- FNB bank transfer endpoint for 50K ZAR to BW Maiden
- Payments endpoint for $2B USD to Hire One Vet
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

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = "https://api.korenet.cloud/api"
JWT_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluQGtvcmVuZXQuY2xvdWQiLCJlbWFpbCI6InN1cGVyYWRtaW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJTdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLGJsb2NrY2hhaW46cHJvZHVjdGlvbix2YXVsdF9hZG1pbjphY2Nlc3MsdmF1bHQ6Y3JlYXRlLHRyYW5zZmVyOmV4ZWN1dGUiLCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJpYXQiOjE3NjE2NTY4NTAsImV4cCI6MTc5MzE5Mjg1MH0.7R24FZqkNCBhiHbDdPE5LpnES4tKSbQtDTMk7LXWVUQ"

def make_api_call(endpoint: str, method: str = "POST", data: Optional[Dict] = None) -> Dict[str, Any]:
    """Make API call with JWT Bearer authentication"""
    try:
        url = f"{API_BASE_URL}{endpoint}"
        
        headers = {
            "Authorization": f"Bearer {JWT_TOKEN}",
            "Content-Type": "application/json"
        }
        
        logger.info(f"Making {method} request to {url}")
        
        if method == "POST":
            response = requests.post(url, json=data, headers=headers, timeout=120)
        elif method == "GET":
            response = requests.get(url, headers=headers, timeout=120)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        logger.info(f"Response status: {response.status_code}")
        
        if response.status_code in [200, 201]:
            try:
                return {"success": True, "data": response.json(), "status_code": response.status_code}
            except:
                return {"success": True, "data": response.text, "status_code": response.status_code}
        else:
            logger.error(f"API call failed: {response.status_code} - {response.text}")
            return {"success": False, "error": f"{response.status_code} - {response.text}", "status_code": response.status_code}
    
    except Exception as e:
        logger.error(f"Exception during API call: {e}")
        return {"success": False, "error": str(e)}

def execute_fnb_payment() -> Dict[str, Any]:
    """Execute 50K ZAR payment to BW Maiden at FNB"""
    logger.info("\n" + "="*80)
    logger.info("EXECUTING: 50K ZAR to BW Maiden at FNB")
    logger.info("="*80)
    
    result = {
        "payment_name": "50K ZAR to BW Maiden (FNB)",
        "amount": 50000.00,
        "currency": "ZAR",
        "beneficiary": "BW Maiden",
        "account": "63143136273",
        "success": False
    }
    
    try:
        # FNB Bank Transfer Request
        fnb_request = {
            "amount": 50000.00,
            "currency": "ZAR",
            "beneficiaryAccount": "63143136273",
            "beneficiaryName": "BW Maiden",
            "bankName": "First National Bank",
            "branchCode": "250655",
            "swiftCode": "FIRNZAJJ"
        }
        
        logger.info(f"Request: {json.dumps(fnb_request, indent=2)}")
        
        # Call FNB bank transfer endpoint
        response = make_api_call("/InstitutionalVault/fnb/bank-transfer", "POST", fnb_request)
        
        if response.get("success"):
            logger.info("✅ FNB payment executed successfully")
            result["success"] = True
            result["status"] = "EXECUTED"
            result["transaction_id"] = response.get("data", {}).get("transactionId", "N/A")
            result["response"] = response.get("data")
        else:
            logger.error(f"❌ FNB payment failed: {response.get('error')}")
            result["status"] = "FAILED"
            result["error"] = response.get("error")
        
        return result
    
    except Exception as e:
        logger.error(f"Exception in FNB payment: {e}")
        result["error"] = str(e)
        result["status"] = "EXCEPTION"
        return result

def execute_usd_payment() -> Dict[str, Any]:
    """Execute $2B USD payment to Hire One Vet"""
    logger.info("\n" + "="*80)
    logger.info("EXECUTING: $2B USD to Hire One Vet (Chase Bank)")
    logger.info("="*80)
    
    result = {
        "payment_name": "$2B USD to Hire One Vet (Chase)",
        "amount": 2000000000.00,
        "currency": "USD",
        "beneficiary": "Hire One Vet",
        "account": "701988997",
        "success": False
    }
    
    try:
        # Generate UETR and TRN
        uetr = str(uuid.uuid4())
        trn = f"TRN-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        logger.info(f"UETR: {uetr}")
        logger.info(f"TRN: {trn}")
        
        result["uetr"] = uetr
        result["trn"] = trn
        
        # Payment Request
        payment_request = {
            "method": "SWIFT",
            "fromAccount": "INVESTEC-NOSTRO-MARJORIE-20B",
            "toAccount": "701988997",
            "amount": 2000000000.00,
            "currency": "USD",
            "description": "Escrow settlement — client funds deposit, visible & spendable on posting",
            "customerEmail": "bob@hireonevet.com",
            "trn": trn,
            "uetr": uetr
        }
        
        logger.info(f"Request: {json.dumps(payment_request, indent=2)}")
        
        # Call Payments endpoint
        response = make_api_call("/Payments", "POST", payment_request)
        
        if response.get("success"):
            logger.info("✅ USD payment executed successfully")
            result["success"] = True
            result["status"] = "EXECUTED"
            result["response"] = response.get("data")
        else:
            logger.error(f"❌ USD payment failed: {response.get('error')}")
            result["status"] = "FAILED"
            result["error"] = response.get("error")
        
        return result
    
    except Exception as e:
        logger.error(f"Exception in USD payment: {e}")
        result["error"] = str(e)
        result["status"] = "EXCEPTION"
        return result

def main():
    """Main execution function"""
    logger.info("\n" + "="*80)
    logger.info("DUAL PAYMENT ORCHESTRATOR - JWT BEARER AUTHENTICATION")
    logger.info("="*80)
    logger.info(f"API Base URL: {API_BASE_URL}")
    logger.info(f"Authentication: JWT Bearer Token")
    logger.info(f"Payment 1: 50K ZAR to BW Maiden at FNB (Account: 63143136273)")
    logger.info(f"Payment 2: $2B USD to Hire One Vet at Chase Bank (Account: 701988997)")
    logger.info("="*80 + "\n")
    
    # Execute both payments in parallel
    start_time = time.time()
    results = {}
    
    with ThreadPoolExecutor(max_workers=2) as executor:
        future_fnb = executor.submit(execute_fnb_payment)
        future_usd = executor.submit(execute_usd_payment)
        
        for future in as_completed([future_fnb, future_usd]):
            result = future.result()
            payment_name = result.get("payment_name", "Unknown")
            results[payment_name] = result
            
            if result.get("success"):
                logger.info(f"\n✅ {payment_name} COMPLETED")
            else:
                logger.error(f"\n❌ {payment_name} FAILED")
                logger.error(f"   Error: {result.get('error')}")
    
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
    output_file = f"dual_payment_jwt_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    logger.info(f"\nResults saved to: {output_file}")
    logger.info("="*80 + "\n")
    
    return results

if __name__ == "__main__":
    main()
