#!/usr/bin/env python3
"""
Check OVEX Balance After Flash Loan Operation
Verifies the current Bitcoin balance in OVEX account after 150 BTC flash loan purchase
"""

import os
import requests
import json
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def check_ovex_balance():
    """Check current OVEX Bitcoin balance"""
    try:
        ovex_api_url = "https://api.ovex.io/api/v2"
        
        jwt_token = os.getenv('OVEX_JWT_TOKEN') or os.getenv('KORENET_PROD_TOKEN')
        
        if not jwt_token:
            jwt_token = "eyJhbGciOiJSUzI1NiJ9.eyJpYXQiOjE3NDkyOTUzMTIsImV4cCI6MTc4MDg1MjI2NCwic3ViIjoic2Vzc2lvbiIsImlzcyI6ImJhcm9uZyIsImF1ZCI6InBlYXRpbyIsImp0aSI6IkM3OUMwMEJDMjg5RDRDOTQxQURDNjU5RSIsInVpZCI6IklERUJGMTk0OTczNiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNvbGxlY3RpdmUuY28uemEiLCJyb2xlIjoibWVtYmVyIiwibGV2ZWwiOjMsInN0YXRlIjoiYWN0aXZlIiwib3RwX2VuYWJsZWQiOnRydWUsImFwaV9raWQiOiIwZmU4MTQ0Yi0zZDZkLTQ1YmQtOGM2Ny1hYzlmOWJmYzQyZWIifQ.TVtfx8vVr9ePXLn6ot9757fd8V1P0Ty0IncdJSF3CW-9Zi4tm3sD52qSchYWd31_aqGG1i-BlwQ7l7xurH6pPIjCyNfDiRIdOnTLHiypnxK0A4R8zpFT74QQ8nrdGYxxcr5AIq_97QcI5OvqYLSWkMfpBbWrJ30OBCWUVX1WGlpz1-ky0aFz-n0BR3_I2RWH-EenLCaamX1sGQkQMtE1oQjQYd9_FKbyNVvNs6JWjaTJTE_KMKlgTnk5iWeo8a7yev231ElEp0dFiwhWBHWR35COqUlEru5_iPi4ojaT1ulaJUIFqUookBlKf9EmGhOvnJa4G_DsgzzzyFFIvMKaUg"
            logger.info("Using hardcoded production OVEX JWT token from KoreNet configuration")
            
        headers = {
            'Authorization': f'Bearer {jwt_token}',
            'Content-Type': 'application/json',
            'User-Agent': 'KoreNet-FlashLoan/1.0'
        }
        
        balance_url = f"{ovex_api_url}/account/balances"
        logger.info(f"Checking OVEX balance at: {balance_url}")
        
        response = requests.get(balance_url, headers=headers, timeout=30)
        
        if response.status_code == 200:
            balances = response.json()
            logger.info("Successfully retrieved OVEX balances")
            
            btc_balance = None
            for balance in balances:
                if balance.get('currency', '').upper() == 'BTC':
                    btc_balance = float(balance.get('balance', 0))
                    locked_balance = float(balance.get('locked', 0))
                    available_balance = btc_balance - locked_balance
                    
                    logger.info(f"BTC Balance Details:")
                    logger.info(f"  Total Balance: {btc_balance:.8f} BTC")
                    logger.info(f"  Locked Balance: {locked_balance:.8f} BTC")
                    logger.info(f"  Available Balance: {available_balance:.8f} BTC")
                    
                    return {
                        'total_btc': btc_balance,
                        'locked_btc': locked_balance,
                        'available_btc': available_balance,
                        'timestamp': datetime.now().isoformat()
                    }
            
            if btc_balance is None:
                logger.warning("No BTC balance found in OVEX account")
                logger.info(f"Available currencies: {[b.get('currency') for b in balances]}")
                
        elif response.status_code == 401:
            logger.error("Authentication failed - Invalid JWT token")
        elif response.status_code == 403:
            logger.error("Access forbidden - Insufficient permissions")
        else:
            logger.error(f"API request failed with status {response.status_code}: {response.text}")
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error checking OVEX balance: {e}")
    except Exception as e:
        logger.error(f"Unexpected error checking OVEX balance: {e}")
        
    return None

def check_recent_transactions():
    """Check recent OVEX transactions to verify flash loan purchase"""
    try:
        ovex_api_url = "https://api.ovex.io/api/v2"
        
        jwt_token = os.getenv('OVEX_JWT_TOKEN') or os.getenv('KORENET_PROD_TOKEN')
        
        if not jwt_token:
            jwt_token = "eyJhbGciOiJSUzI1NiJ9.eyJpYXQiOjE3NDkyOTUzMTIsImV4cCI6MTc4MDg1MjI2NCwic3ViIjoic2Vzc2lvbiIsImlzcyI6ImJhcm9uZyIsImF1ZCI6InBlYXRpbyIsImp0aSI6IkM3OUMwMEJDMjg5RDRDOTQxQURDNjU5RSIsInVpZCI6IklERUJGMTk0OTczNiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNvbGxlY3RpdmUuY28uemEiLCJyb2xlIjoibWVtYmVyIiwibGV2ZWwiOjMsInN0YXRlIjoiYWN0aXZlIiwib3RwX2VuYWJsZWQiOnRydWUsImFwaV9raWQiOiIwZmU4MTQ0Yi0zZDZkLTQ1YmQtOGM2Ny1hYzlmOWJmYzQyZWIifQ.TVtfx8vVr9ePXLn6ot9757fd8V1P0Ty0IncdJSF3CW-9Zi4tm3sD52qSchYWd31_aqGG1i-BlwQ7l7xurH6pPIjCyNfDiRIdOnTLHiypnxK0A4R8zpFT74QQ8nrdGYxxcr5AIq_97QcI5OvqYLSWkMfpBbWrJ30OBCWUVX1WGlpz1-ky0aFz-n0BR3_I2RWH-EenLCaamX1sGQkQMtE1oQjQYd9_FKbyNVvNs6JWjaTJTE_KMKlgTnk5iWeo8a7yev231ElEp0dFiwhWBHWR35COqUlEru5_iPi4ojaT1ulaJUIFqUookBlKf9EmGhOvnJa4G_DsgzzzyFFIvMKaUg"
            logger.info("Using hardcoded production OVEX JWT token for transaction history")
            
        headers = {
            'Authorization': f'Bearer {jwt_token}',
            'Content-Type': 'application/json',
            'User-Agent': 'KoreNet-FlashLoan/1.0'
        }
        
        transactions_url = f"{ovex_api_url}/account/transactions"
        logger.info("Checking recent OVEX transactions...")
        
        response = requests.get(transactions_url, headers=headers, timeout=30)
        
        if response.status_code == 200:
            transactions = response.json()
            logger.info(f"Retrieved {len(transactions)} recent transactions")
            
            recent_btc_purchases = []
            for tx in transactions[:10]:  # Check last 10 transactions
                if (tx.get('currency', '').upper() == 'BTC' and 
                    tx.get('type') == 'buy' and
                    float(tx.get('amount', 0)) >= 140):  # Around 150 BTC range
                    
                    recent_btc_purchases.append({
                        'amount': float(tx.get('amount', 0)),
                        'price': float(tx.get('price', 0)),
                        'timestamp': tx.get('created_at'),
                        'status': tx.get('status')
                    })
            
            if recent_btc_purchases:
                logger.info("Found recent large BTC purchases:")
                for purchase in recent_btc_purchases:
                    logger.info(f"  {purchase['amount']:.8f} BTC at ${purchase['price']:.2f} - {purchase['status']}")
                    
            return recent_btc_purchases
            
        else:
            logger.error(f"Failed to retrieve transactions: {response.status_code}")
            
    except Exception as e:
        logger.error(f"Error checking recent transactions: {e}")
        
    return None

def main():
    """Main function to check OVEX balance and recent transactions"""
    logger.info("=== OVEX Balance Check After Flash Loan Operation ===")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")
    
    balance_info = check_ovex_balance()
    
    if balance_info:
        logger.info("\n=== BALANCE SUMMARY ===")
        logger.info(f"Total BTC Balance: {balance_info['total_btc']:.8f} BTC")
        logger.info(f"Available BTC: {balance_info['available_btc']:.8f} BTC")
        
        if balance_info['total_btc'] >= 150:
            logger.info("✅ Balance indicates successful flash loan BTC purchase")
        else:
            logger.warning("⚠️  Balance lower than expected 150 BTC purchase amount")
    else:
        logger.error("❌ Failed to retrieve OVEX balance")
    
    logger.info("\n=== RECENT TRANSACTION CHECK ===")
    recent_purchases = check_recent_transactions()
    
    if recent_purchases:
        total_recent_btc = sum(p['amount'] for p in recent_purchases)
        logger.info(f"Total recent large BTC purchases: {total_recent_btc:.8f} BTC")
        
        if any(p['amount'] >= 140 for p in recent_purchases):
            logger.info("✅ Found recent large BTC purchase matching flash loan operation")
        else:
            logger.warning("⚠️  No recent purchases matching 150 BTC flash loan found")
    else:
        logger.warning("⚠️  Could not retrieve recent transaction history")
    
    logger.info("\n=== FLASH LOAN VERIFICATION COMPLETE ===")

if __name__ == "__main__":
    main()
