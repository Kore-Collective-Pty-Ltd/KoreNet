#!/usr/bin/env python3
"""
Execute 1M GBP payment to Zaheer Sheikh Wise account
"""

import requests
import os
import json
import logging
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def execute_wise_gbp_payment():
    """Execute 1M GBP payment to Zaheer Sheikh Wise account"""
    logger.info("ðŸ’· EXECUTING 1M GBP PAYMENT TO ZAHEER SHEIKH")
    
    kore_id = f"WISE-GBP-ZAHEER-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    
    payment_data = {
        "amount": 1000000,
        "currency": "GBP",
        "beneficiary": "ZAHEER SHEIKH",
        "card_number": "****-****-****-0722",
        "payout_route": "boc->wise-gbp",
        "bridge_source": "vale",
        "kore_id": kore_id,
        "reference": f"WISE-GBP-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{hex(int(datetime.now().timestamp()))[-8:].upper()}",
        "remittance_info": f"GBP Payment to Zaheer Sheikh\nKoreID: {kore_id}\nAUTHORIZATION: LICK-APPROVED"
    }
    
    headers = {
        "Authorization": f"Bearer {os.getenv('KORENET_PROD_TOKEN')}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/transfer/wise-gbp",
            json=payment_data,
            headers=headers,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            verify=False,
            timeout=60
        )
        
        logger.info(f"Wise GBP Payment - Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            logger.info("âœ… 1M GBP payment to Zaheer Sheikh executed successfully")
            
            payment_result = {
                "status": "SUCCESS",
                "kore_id": kore_id,
                "amount": 1000000,
                "currency": "GBP",
                "beneficiary": "ZAHEER SHEIKH",
                "card_number": "****-****-****-0722",
                "payout_route": "boc->wise-gbp",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "reference": payment_data["reference"],
                "transaction_id": result.get("transaction_id"),
                "wise_transfer_id": result.get("wise_transfer_id")
            }
            
            with open("wise_gbp_payment_result.json", "w") as f:
                json.dump(payment_result, f, indent=2)
            
            logger.info(f"ðŸ“„ Payment result saved to: wise_gbp_payment_result.json")
            return payment_result
            
        else:
            logger.error(f"âŒ Wise GBP payment failed: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        logger.error(f"âŒ Error executing Wise GBP payment: {e}")
        return None

def main():
    """Execute Wise GBP payment"""
    result = execute_wise_gbp_payment()
    return result is not None

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
