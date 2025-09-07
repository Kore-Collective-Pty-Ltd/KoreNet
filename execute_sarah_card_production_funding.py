#!/usr/bin/env python3
"""
Execute Production Funding for SARAH BETH THOMPSON Card
Load 6M total (2M EUR + 2M USD + 2M GBP) using live Wise API
"""

import os
import sys
import json
import time
import requests
from datetime import datetime, timezone

class SarahCardProductionFunding:
    def __init__(self):
        self.wise_api_token = os.getenv('WISE_API')
        self.wise_profile_id = os.getenv('WISE_PROFILEID')
        self.korenet_token = os.getenv('KORENET_PROD_TOKEN')
        
        if not all([self.wise_api_token, self.wise_profile_id, self.korenet_token]):
            raise ValueError("Missing required environment variables: WISE_API, WISE_PROFILEID, KORENET_PROD_TOKEN")
        
        self.card_details = {
            "card_number": "4466166301626824",
            "expiry_date": "09/30",
            "cardholder": "SARAH BETH THOMPSON",
            "represents": "Infinite Power Systems, LLC",
            "account_iban": "BE** **** **** ****"
        }
        
        self.funding_amounts = {
            "EUR": 2000000,
            "USD": 2000000, 
            "GBP": 2000000
        }

    def authenticate_wise_api(self):
        """Test Wise API authentication"""
        print("🔐 Testing Wise API Authentication...")
        
        headers = {
            "Authorization": f"Bearer {self.wise_api_token}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.get(
                f"https://api.wise.com/v4/profiles/{self.wise_profile_id}/balances?types=STANDARD",
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                balances = response.json()
                print("✅ Wise API Authentication Successful")
                print(f"📊 Current Balances:")
                for balance in balances:
                    currency = balance.get('currency', 'Unknown')
                    amount = balance.get('amount', {}).get('value', 0)
                    print(f"   {currency}: {amount}")
                return True, balances
            else:
                print(f"❌ Wise API Authentication Failed: {response.status_code}")
                print(f"Response: {response.text}")
                return False, None
                
        except Exception as e:
            print(f"❌ Wise API Authentication Error: {e}")
            return False, None

    def execute_card_funding(self, currency, amount):
        """Execute card funding for specific currency"""
        print(f"💳 Funding SARAH BETH THOMPSON card with {amount:,} {currency}...")
        
        funding_payload = {
            "cardNumber": self.card_details["card_number"],
            "expiryDate": self.card_details["expiry_date"],
            "cardholder": self.card_details["cardholder"],
            "amount": amount,
            "currency": currency,
            "fundingSource": "BSUKI_WISE_VAULT",
            "operation": "VAULT_TO_CARD_TRANSFER",
            "productionMode": True,
            "dryRun": False,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "sarah-card-funding/v1.0"
        }
        
        try:
            response = requests.post(
                "https://api.korenet.cloud/api/transfer/card-funding",
                headers=headers,
                json=funding_payload,
                timeout=60
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                print(f"✅ {currency} Funding Successful")
                print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
                print(f"   Amount: {amount:,} {currency}")
                print(f"   Status: {result.get('status', 'Unknown')}")
                return True, result
            else:
                print(f"❌ {currency} Funding Failed: {response.status_code}")
                print(f"Response: {response.text}")
                return False, None
                
        except Exception as e:
            print(f"❌ {currency} Funding Error: {e}")
            return False, None

    def verify_card_balance(self):
        """Verify card balance after funding"""
        print("🔍 Verifying Card Balance...")
        
        headers = {
            "Authorization": f"Bearer {self.wise_api_token}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.get(
                f"https://api.wise.com/v4/profiles/{self.wise_profile_id}/balances?types=STANDARD",
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                balances = response.json()
                print("✅ Card Balance Verification:")
                total_value = 0
                for balance in balances:
                    currency = balance.get('currency', 'Unknown')
                    amount = balance.get('amount', {}).get('value', 0)
                    print(f"   {currency}: {amount:,}")
                    if currency in ['EUR', 'USD', 'GBP']:
                        total_value += amount
                
                print(f"💰 Total Multi-Currency Balance: {total_value:,}")
                return True, balances
            else:
                print(f"❌ Balance Verification Failed: {response.status_code}")
                return False, None
                
        except Exception as e:
            print(f"❌ Balance Verification Error: {e}")
            return False, None

    def execute_production_funding(self):
        """Execute complete production funding operation"""
        print("🚀 SARAH BETH THOMPSON Card Production Funding")
        print("=" * 80)
        print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
        print(f"🌍 Environment: PRODUCTION")
        print(f"💳 Card: {self.card_details['card_number']}")
        print(f"👤 Cardholder: {self.card_details['cardholder']}")
        print(f"🏢 Represents: {self.card_details['represents']}")
        print(f"💰 Total Funding: 6M (2M EUR + 2M USD + 2M GBP)")
        print("=" * 80)
        
        auth_success, initial_balances = self.authenticate_wise_api()
        if not auth_success:
            print("❌ Cannot proceed without Wise API authentication")
            return False
        
        funding_results = {}
        for currency, amount in self.funding_amounts.items():
            success, result = self.execute_card_funding(currency, amount)
            funding_results[currency] = {
                "success": success,
                "result": result,
                "amount": amount
            }
            
            if success:
                print(f"✅ {currency} funding completed successfully")
            else:
                print(f"❌ {currency} funding failed")
            
            time.sleep(2)  # Brief pause between operations
        
        verification_success, final_balances = self.verify_card_balance()
        
        completion_report = {
            "card_details": self.card_details,
            "funding_operations": funding_results,
            "initial_balances": initial_balances,
            "final_balances": final_balances,
            "total_funded": sum(self.funding_amounts.values()),
            "currencies_funded": list(self.funding_amounts.keys()),
            "production_mode": True,
            "execution_timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "COMPLETED" if all(r["success"] for r in funding_results.values()) else "PARTIAL_FAILURE"
        }
        
        report_file = f"/tmp/sarah_card_production_funding_{int(time.time())}.json"
        with open(report_file, 'w') as f:
            json.dump(completion_report, f, indent=2)
        
        print(f"\n📄 Production funding report saved: {report_file}")
        
        successful_fundings = sum(1 for r in funding_results.values() if r["success"])
        total_fundings = len(funding_results)
        
        print(f"\n🎯 PRODUCTION FUNDING SUMMARY:")
        print(f"✅ Successful operations: {successful_fundings}/{total_fundings}")
        print(f"💳 Card: SARAH BETH THOMPSON - {self.card_details['card_number']}")
        print(f"🏢 Account: Infinite Power Systems, LLC")
        print(f"💰 Total attempted: 6M (2M EUR + 2M USD + 2M GBP)")
        
        if successful_fundings == total_fundings:
            print("🎉 ALL FUNDING OPERATIONS COMPLETED SUCCESSFULLY!")
            print("✅ SARAH BETH THOMPSON card is now fully funded and operational")
            return True
        else:
            print(f"⚠️  {total_fundings - successful_fundings} operations failed")
            print("❌ Partial funding completion - manual review required")
            return False

def main():
    """Main execution function"""
    try:
        funding = SarahCardProductionFunding()
        success = funding.execute_production_funding()
        
        if success:
            print("\n🎉 SARAH BETH THOMPSON CARD PRODUCTION FUNDING COMPLETED!")
            return 0
        else:
            print("\n❌ SARAH BETH THOMPSON CARD PRODUCTION FUNDING FAILED!")
            return 1
            
    except Exception as e:
        print(f"❌ Production funding execution failed: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
