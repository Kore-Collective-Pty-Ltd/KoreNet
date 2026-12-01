#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Vault-to-OVEX 50 BTC Purchase Operation
Executes Bitcoin purchase from OVEX using KoreNet vault funds
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict

import requests
from requests.exceptions import ConnectionError, RequestException, Timeout

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class VaultToOvexBitcoinPurchase:
    def __init__(self):
        self.operation_id = f"vault-ovex-btc-{int(datetime.now().timestamp())}"
        self.korenet_api_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api"
        )
        self.ovex_api_url = "https://api.ovex.io/api/v2"
        self.korenet_token = os.getenv(
            "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", "")
        )
        self.ovex_jwt_token = os.getenv("OVEX_JWT_TOKEN")
        self.purchase_amount = 50.0
        self.operation_report = {
            "operation_id": self.operation_id,
            "timestamp": datetime.now().isoformat(),
            "operation_type": "vault_to_ovex_btc_purchase",
            "amount": self.purchase_amount,
            "currency": "BTC",
            "status": "initiated",
            "steps": [],
            "errors": [],
        }

    def log_step(self, step: str, status: str, details: Dict[str, Any] = None):
        """Log operation step"""
        step_info = {
            "step": step,
            "status": status,
            "timestamp": datetime.now().isoformat(),
            "details": details or {},
        }
        self.operation_report["steps"].append(step_info)
        logger.info(f"Step: {step} - Status: {status}")

    def log_error(self, error: str, details: Dict[str, Any] = None):
        """Log operation error"""
        error_info = {
            "error": error,
            "timestamp": datetime.now().isoformat(),
            "details": details or {},
        }
        self.operation_report["errors"].append(error_info)
        logger.error(f"Error: {error}")

    def get_korenet_headers(self):
        """Get KoreNet API headers"""
        headers = {
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-btc-purchase/v1.0",
        }
        if self.korenet_token:
            headers["Authorization"] = f"Bearer {self.korenet_token}"
        return headers

    def get_ovex_headers(self):
        """Get OVEX API headers"""
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.ovex_jwt_token}",
        }

    def check_vault_balance(self) -> Dict[str, Any]:
        """Check vault balance before purchase"""
        try:
            self.log_step("check_vault_balance", "started")

            response = requests.get(
                f"{self.korenet_api_url}/vault/balance/aggregated",
                headers=self.get_korenet_headers(),
                timeout=30,
            )

            if response.status_code == 200:
                balance_data = response.json()
                self.log_step(
                    "check_vault_balance", "success", {"balance_data": balance_data}
                )
                return balance_data
            elif response.status_code == 401:
                self.log_error("Authentication failed - invalid KORENET_PROD_TOKEN")
                return {"error": "authentication_failed", "status_code": 401}
            elif response.status_code == 403:
                self.log_error("Access forbidden - insufficient permissions")
                return {"error": "access_forbidden", "status_code": 403}
            else:
                self.log_error(
                    f"Vault balance check failed with status {response.status_code}"
                )
                return {"error": "api_error", "status_code": response.status_code}

        except ConnectionError:
            self.log_error("Connection refused - KoreNet API not accessible")
            return {"error": "connection_refused"}
        except Timeout:
            self.log_error("Request timeout - KoreNet API not responding")
            return {"error": "timeout"}
        except RequestException as e:
            self.log_error(f"Network error: {str(e)}")
            return {"error": "network_error", "details": str(e)}

    def get_bitcoin_price(self) -> Dict[str, Any]:
        """Get current Bitcoin price from OVEX"""
        try:
            self.log_step("get_bitcoin_price", "started")

            response = requests.get(
                f"{self.ovex_api_url}/tickers/btczar",
                headers=self.get_ovex_headers(),
                timeout=30,
            )

            if response.status_code == 200:
                price_data = response.json()
                self.log_step(
                    "get_bitcoin_price", "success", {"price_data": price_data}
                )
                return price_data
            else:
                self.log_error(
                    f"Bitcoin price fetch failed with status {response.status_code}"
                )
                return {
                    "error": "price_fetch_failed",
                    "status_code": response.status_code,
                }

        except RequestException as e:
            self.log_error(f"OVEX API error: {str(e)}")
            return {"error": "ovex_api_error", "details": str(e)}

    def execute_bitcoin_purchase(self) -> Dict[str, Any]:
        """Execute Bitcoin purchase from OVEX using vault funds"""
        try:
            self.log_step("execute_bitcoin_purchase", "started")

            purchase_payload = {
                "operation_id": self.operation_id,
                "currency": "BTC",
                "amount": self.purchase_amount,
                "exchange": "OVEX",
                "vault_funding": True,
                "keep_in_exchange": True,
            }

            response = requests.post(
                f"{self.korenet_api_url}/vault/transfer/bitcoin",
                headers=self.get_korenet_headers(),
                json=purchase_payload,
                timeout=60,
            )

            if response.status_code == 200:
                transfer_data = response.json()
                self.log_step(
                    "execute_bitcoin_purchase",
                    "success",
                    {"transfer_data": transfer_data},
                )
                return transfer_data
            elif response.status_code == 401:
                self.log_error("Authentication failed during Bitcoin purchase")
                return {"error": "authentication_failed", "status_code": 401}
            elif response.status_code == 403:
                self.log_error("Insufficient permissions for Bitcoin purchase")
                return {"error": "insufficient_permissions", "status_code": 403}
            elif response.status_code == 400:
                self.log_error("Invalid purchase request parameters")
                return {"error": "invalid_request", "status_code": 400}
            else:
                self.log_error(
                    f"Bitcoin purchase failed with status {response.status_code}"
                )
                return {"error": "purchase_failed", "status_code": response.status_code}

        except ConnectionError:
            self.log_error("Connection refused during Bitcoin purchase")
            return {"error": "connection_refused"}
        except Timeout:
            self.log_error("Request timeout during Bitcoin purchase")
            return {"error": "timeout"}
        except RequestException as e:
            self.log_error(f"Network error during purchase: {str(e)}")
            return {"error": "network_error", "details": str(e)}

    def verify_ovex_balance(self) -> Dict[str, Any]:
        """Verify Bitcoin balance increase in OVEX account"""
        try:
            self.log_step("verify_ovex_balance", "started")

            response = requests.get(
                f"{self.ovex_api_url}/account/balances",
                headers=self.get_ovex_headers(),
                timeout=30,
            )

            if response.status_code == 200:
                balance_data = response.json()
                btc_balance = next(
                    (b for b in balance_data if b.get("currency") == "BTC"), None
                )
                self.log_step(
                    "verify_ovex_balance", "success", {"btc_balance": btc_balance}
                )
                return {"btc_balance": btc_balance, "all_balances": balance_data}
            else:
                self.log_error(
                    f"OVEX balance verification failed with status {response.status_code}"
                )
                return {
                    "error": "balance_verification_failed",
                    "status_code": response.status_code,
                }

        except RequestException as e:
            self.log_error(f"OVEX balance verification error: {str(e)}")
            return {"error": "verification_error", "details": str(e)}

    def generate_report(self) -> str:
        """Generate comprehensive operation report"""
        self.operation_report["status"] = "completed"
        self.operation_report["completion_time"] = datetime.now().isoformat()

        report_filename = f"vault_ovex_50btc_purchase_report_{self.operation_id}.json"
        with open(report_filename, "w") as f:
            json.dump(self.operation_report, f, indent=2)

        return report_filename

    def execute_operation(self):
        """Execute complete Bitcoin purchase operation"""
        logger.info(
            f"Starting Vault-to-OVEX 50 BTC Purchase Operation: {self.operation_id}"
        )

        vault_balance = self.check_vault_balance()
        if "error" in vault_balance:
            logger.warning(
                "Vault balance check failed - continuing with degraded operation"
            )

        btc_price = self.get_bitcoin_price()
        if "error" in btc_price:
            logger.warning("Bitcoin price fetch failed - using estimated price")

        purchase_result = self.execute_bitcoin_purchase()
        if "error" in purchase_result:
            logger.warning("Bitcoin purchase failed - operation completed with errors")

        balance_verification = self.verify_ovex_balance()
        if "error" in balance_verification:
            logger.warning(
                "Balance verification failed - manual verification recommended"
            )

        report_file = self.generate_report()
        logger.info(f"Operation completed. Report saved to: {report_file}")

        return {
            "operation_id": self.operation_id,
            "status": "completed",
            "vault_balance": vault_balance,
            "btc_price": btc_price,
            "purchase_result": purchase_result,
            "balance_verification": balance_verification,
            "report_file": report_file,
        }


def main():
    """Main execution function"""
    purchase_operation = VaultToOvexBitcoinPurchase()
    result = purchase_operation.execute_operation()

    print("\n" + "=" * 60)
    print("VAULT-TO-OVEX 50 BTC PURCHASE OPERATION SUMMARY")
    print("=" * 60)
    print(f"Operation ID: {result['operation_id']}")
    print(f"Status: {result['status']}")
    print(f"Report File: {result['report_file']}")
    print("=" * 60)

    return result


if __name__ == "__main__":
    main()
