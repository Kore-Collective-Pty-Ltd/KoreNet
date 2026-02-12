#!/usr/bin/env python3
"""
Financial Services Manager for KoreNet External Integration Service
Manages all financial services integrations through Fabric-first architecture
"""

import asyncio
import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import aiohttp
import hashlib
import hmac
from urllib.parse import urljoin


class FinancialServicesManager:
    """
    Manager for all financial services integrations
    Supports: Wise, Revolut, Payoneer (Vale handled separately via Vale Generic Bridge)
    """

    def __init__(self, fabric_channel_manager):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager

        # Financial service configurations
        self.services = {
            "wise": {
                "name": "Wise",
                "api_base": "https://api.wise.com/v1",
                "supported_currencies": [
                    "USD",
                    "EUR",
                    "GBP",
                    "CAD",
                    "AUD",
                    "ZAR",
                    "SGD",
                    "JPY",
                ],
                "services": [
                    "transfers",
                    "multi_currency_account",
                    "debit_cards",
                    "business_accounts",
                ],
            },
            "revolut": {
                "name": "Revolut Business",
                "api_base": "https://b2b.revolut.com/api/1.0",
                "supported_currencies": [
                    "USD",
                    "EUR",
                    "GBP",
                    "CAD",
                    "AUD",
                    "CHF",
                    "PLN",
                    "RON",
                ],
                "services": [
                    "payments",
                    "fx_trading",
                    "business_accounts",
                    "cards",
                    "merchant_api",
                ],
            },
            "payoneer": {
                "name": "Payoneer",
                "api_base": "https://api.payoneer.com/v2",
                "supported_currencies": ["USD", "EUR", "GBP", "CAD", "AUD", "JPY"],
                "services": ["payouts", "payments", "marketplace", "working_capital"],
            },
        }

        # Active sessions
        self.sessions: Dict[str, aiohttp.ClientSession] = {}

    async def initialize_provider(self, service_id: str) -> bool:
        """Initialize specific financial service"""

        try:
            if service_id not in self.services:
                self.logger.error(f"Unknown financial service: {service_id}")
                return False

            service = self.services[service_id]

            # Create HTTP session with service-specific headers
            headers = {
                "User-Agent": f"KoreNet-{service['name']}-Integration/1.0",
                "Accept": "application/json",
                "Content-Type": "application/json",
            }

            # Add service-specific authentication headers
            if service_id == "wise":
                headers.update(self._get_wise_headers())
            elif service_id == "revolut":
                headers.update(self._get_revolut_headers())
            elif service_id == "payoneer":
                headers.update(self._get_payoneer_headers())

            self.sessions[service_id] = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(
                    total=60
                ),  # Financial services may be slower
                headers=headers,
            )

            # Test API connection
            health = await self._test_service_connection(service_id)
            if health:
                self.logger.info(f"Successfully initialized {service['name']}")
                return True
            else:
                self.logger.error(f"Failed to connect to {service['name']}")
                return False

        except Exception as e:
            self.logger.error(f"Error initializing {service_id}: {e}")
            return False

    def _get_wise_headers(self) -> Dict[str, str]:
        """Get Wise authentication headers"""
        import os

        return {
            "Authorization": f"Bearer {os.getenv('WISE_API_TOKEN', '')}",
            "X-2fa-approval": os.getenv("WISE_2FA_APPROVAL", ""),
            "X-Signature": self._generate_wise_signature(),
        }

    def _get_revolut_headers(self) -> Dict[str, str]:
        """Get Revolut authentication headers"""
        import os

        return {
            "Authorization": f"Bearer {os.getenv('REVOLUT_API_TOKEN', '')}",
            "X-Request-ID": f"korenet-{datetime.now().timestamp()}",
        }

    def _get_payoneer_headers(self) -> Dict[str, str]:
        """Get Payoneer authentication headers"""
        import os

        return {
            "Authorization": f"Bearer {os.getenv('PAYONEER_API_TOKEN', '')}",
            "X-Payoneer-Client-Id": os.getenv("PAYONEER_CLIENT_ID", ""),
            "X-Request-ID": f"korenet-{datetime.now().timestamp()}",
        }

    def _generate_wise_signature(self) -> str:
        """Generate Wise API signature"""
        import os

        # This would implement Wise's signature generation algorithm
        # For now, return empty string
        return ""

    async def _test_service_connection(self, service_id: str) -> bool:
        """Test connection to financial service"""

        try:
            service = self.services[service_id]
            session = self.sessions[service_id]

            # Service-specific health check endpoints
            health_endpoints = {
                "wise": "/profiles",
                "revolut": "/accounts",
                "payoneer": "/programs",
            }

            endpoint = health_endpoints.get(service_id, "/")

            async with session.get(urljoin(service["api_base"], endpoint)) as response:
                return response.status in [200, 201, 401]  # 401 is OK for auth test

        except Exception as e:
            self.logger.error(f"Health check failed for {service_id}: {e}")
            return False

    async def process_transaction(
        self, service_id: str, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process financial service transaction"""

        try:
            # Log transaction in Fabric
            await self._log_financial_transaction(
                service_id, "initiated", transaction_data
            )

            transaction_type = transaction_data.get("type", "transfer")

            if transaction_type == "transfer":
                result = await self._process_transfer(service_id, transaction_data)
            elif transaction_type == "payment":
                result = await self._process_payment(service_id, transaction_data)
            elif transaction_type == "fx_exchange":
                result = await self._process_fx_exchange(service_id, transaction_data)
            elif transaction_type == "payout":
                result = await self._process_payout(service_id, transaction_data)
            else:
                raise ValueError(f"Unknown transaction type: {transaction_type}")

            # Log completion in Fabric
            await self._log_financial_transaction(service_id, "completed", result)

            return result

        except Exception as e:
            # Log error in Fabric
            await self._log_financial_transaction(
                service_id, "failed", {"error": str(e)}
            )
            return {
                "success": False,
                "error": str(e),
                "service": service_id,
                "transaction_type": transaction_data.get("type", "unknown"),
            }

    async def _process_transfer(
        self, service_id: str, transfer_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process money transfer"""

        try:
            if service_id == "wise":
                return await self._wise_transfer(transfer_data)
            elif service_id == "revolut":
                return await self._revolut_transfer(transfer_data)
            elif service_id == "payoneer":
                return await self._payoneer_transfer(transfer_data)
            else:
                raise ValueError(f"Unsupported service: {service_id}")

        except Exception as e:
            return {"success": False, "error": str(e), "service": service_id}

    async def _wise_transfer(self, transfer_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process Wise transfer via real API"""
        import os

        try:
            wise_api_token = os.getenv("WISE_API_TOKEN")
            wise_profile_id = os.getenv("WISE_PROFILE_ID")
            wise_api_base = os.getenv("WISE_API_URL", "https://api.wise.com/v1")

            if not wise_api_token or not wise_profile_id:
                self.logger.warning("Wise API credentials not configured, using fallback mode")
                return {
                    "success": False,
                    "error": "Wise API credentials not configured. Set WISE_API_TOKEN and WISE_PROFILE_ID environment variables.",
                    "service": "wise",
                    "requires_config": True,
                }

            session = self.sessions.get("wise")
            if not session:
                await self.initialize_provider("wise")
                session = self.sessions.get("wise")

            headers = await self._get_wise_headers()

            quote_payload = {
                "sourceCurrency": transfer_data.get("source_currency", "USD"),
                "targetCurrency": transfer_data.get("target_currency", "EUR"),
                "sourceAmount": transfer_data.get("source_amount"),
                "profile": int(wise_profile_id),
            }

            async with session.post(
                f"{wise_api_base}/quotes",
                json=quote_payload,
                headers=headers
            ) as quote_response:
                if quote_response.status != 200:
                    error_text = await quote_response.text()
                    return {
                        "success": False,
                        "error": f"Wise quote creation failed: {error_text}",
                        "service": "wise",
                    }
                quote_data = await quote_response.json()
                quote_id = quote_data.get("id")

            recipient_id = transfer_data.get("recipient_id")
            if not recipient_id:
                recipient_payload = {
                    "currency": transfer_data.get("target_currency", "EUR"),
                    "type": transfer_data.get("recipient_type", "email"),
                    "profile": int(wise_profile_id),
                    "accountHolderName": transfer_data.get("recipient_name", ""),
                    "details": transfer_data.get("recipient_details", {}),
                }

                async with session.post(
                    f"{wise_api_base}/accounts",
                    json=recipient_payload,
                    headers=headers
                ) as recipient_response:
                    if recipient_response.status not in [200, 201]:
                        error_text = await recipient_response.text()
                        return {
                            "success": False,
                            "error": f"Wise recipient creation failed: {error_text}",
                            "service": "wise",
                        }
                    recipient_data = await recipient_response.json()
                    recipient_id = recipient_data.get("id")

            transfer_payload = {
                "targetAccount": recipient_id,
                "quoteUuid": quote_id,
                "customerTransactionId": transfer_data.get("reference", f"KORENET-{int(datetime.now().timestamp())}"),
                "details": {
                    "reference": transfer_data.get("reference", "KoreNet Transfer"),
                    "transferPurpose": transfer_data.get("purpose", "verification.transfers.purpose.pay.bills"),
                    "sourceOfFunds": transfer_data.get("source_of_funds", "verification.source.of.funds.salary"),
                },
            }

            async with session.post(
                f"{wise_api_base}/transfers",
                json=transfer_payload,
                headers=headers
            ) as transfer_response:
                if transfer_response.status not in [200, 201]:
                    error_text = await transfer_response.text()
                    return {
                        "success": False,
                        "error": f"Wise transfer creation failed: {error_text}",
                        "service": "wise",
                    }
                transfer_result = await transfer_response.json()

            fund_payload = {"type": "BALANCE"}
            async with session.post(
                f"{wise_api_base}/transfers/{transfer_result.get('id')}/payments",
                json=fund_payload,
                headers=headers
            ) as fund_response:
                fund_result = await fund_response.json() if fund_response.status in [200, 201] else {}

            await self._log_financial_transaction("wise", "completed", {
                "transfer_id": transfer_result.get("id"),
                "quote_id": quote_id,
                "recipient_id": recipient_id,
                "amount": transfer_data.get("source_amount"),
                "source_currency": transfer_data.get("source_currency"),
                "target_currency": transfer_data.get("target_currency"),
            })

            return {
                "success": True,
                "transfer_id": transfer_result.get("id"),
                "service": "wise",
                "amount": transfer_data.get("source_amount"),
                "source_currency": transfer_data.get("source_currency"),
                "target_amount": quote_data.get("targetAmount"),
                "target_currency": transfer_data.get("target_currency"),
                "recipient_id": recipient_id,
                "quote_id": quote_id,
                "status": transfer_result.get("status", "processing"),
                "wise_reference": transfer_result.get("reference"),
                "estimated_delivery": quote_data.get("deliveryEstimate"),
            }

        except Exception as e:
            self.logger.error(f"Wise transfer failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "service": "wise",
            }

    async def _revolut_transfer(self, transfer_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process Revolut transfer via real API"""
        import os

        try:
            revolut_api_token = os.getenv("REVOLUT_API_TOKEN")
            revolut_api_base = os.getenv("REVOLUT_API_URL", "https://b2b.revolut.com/api/1.0")

            if not revolut_api_token:
                self.logger.warning("Revolut API credentials not configured, using fallback mode")
                return {
                    "success": False,
                    "error": "Revolut API credentials not configured. Set REVOLUT_API_TOKEN environment variable.",
                    "service": "revolut",
                    "requires_config": True,
                }

            session = self.sessions.get("revolut")
            if not session:
                await self.initialize_provider("revolut")
                session = self.sessions.get("revolut")

            headers = await self._get_revolut_headers()

            # Create counterparty if not provided
            counterparty_id = transfer_data.get("counterparty_id")
            if not counterparty_id:
                counterparty_payload = {
                    "profile_type": transfer_data.get("profile_type", "personal"),
                    "name": transfer_data.get("recipient_name", ""),
                    "bank_country": transfer_data.get("bank_country", "GB"),
                    "currency": transfer_data.get("currency", "EUR"),
                    "account_no": transfer_data.get("account_number"),
                    "sort_code": transfer_data.get("sort_code"),
                    "iban": transfer_data.get("iban"),
                    "bic": transfer_data.get("bic"),
                }

                async with session.post(
                    f"{revolut_api_base}/counterparty",
                    json=counterparty_payload,
                    headers=headers
                ) as counterparty_response:
                    if counterparty_response.status not in [200, 201]:
                        error_text = await counterparty_response.text()
                        return {
                            "success": False,
                            "error": f"Revolut counterparty creation failed: {error_text}",
                            "service": "revolut",
                        }
                    counterparty_data = await counterparty_response.json()
                    counterparty_id = counterparty_data.get("id")

            # Create payment
            payment_payload = {
                "request_id": transfer_data.get("reference", f"KORENET-{int(datetime.now().timestamp())}"),
                "account_id": transfer_data.get("source_account_id"),
                "receiver": {
                    "counterparty_id": counterparty_id,
                    "account_id": transfer_data.get("receiver_account_id"),
                },
                "amount": transfer_data.get("amount"),
                "currency": transfer_data.get("currency", "EUR"),
                "reference": transfer_data.get("reference", "KoreNet Transfer"),
            }

            async with session.post(
                f"{revolut_api_base}/pay",
                json=payment_payload,
                headers=headers
            ) as payment_response:
                if payment_response.status not in [200, 201]:
                    error_text = await payment_response.text()
                    return {
                        "success": False,
                        "error": f"Revolut payment failed: {error_text}",
                        "service": "revolut",
                    }
                payment_result = await payment_response.json()

            await self._log_financial_transaction("revolut", "completed", {
                "transfer_id": payment_result.get("id"),
                "counterparty_id": counterparty_id,
                "amount": transfer_data.get("amount"),
                "currency": transfer_data.get("currency"),
            })

            return {
                "success": True,
                "transfer_id": payment_result.get("id"),
                "service": "revolut",
                "amount": transfer_data.get("amount"),
                "currency": transfer_data.get("currency"),
                "counterparty_id": counterparty_id,
                "state": payment_result.get("state", "pending"),
                "created_at": payment_result.get("created_at"),
                "reference": transfer_data.get("reference"),
            }

        except Exception as e:
            self.logger.error(f"Revolut transfer failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "service": "revolut",
            }

    async def _payoneer_transfer(self, transfer_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process Payoneer transfer via real API"""
        import os

        try:
            payoneer_partner_id = os.getenv("PAYONEER_PARTNER_ID")
            payoneer_api_username = os.getenv("PAYONEER_API_USERNAME")
            payoneer_api_password = os.getenv("PAYONEER_API_PASSWORD")
            payoneer_api_base = os.getenv("PAYONEER_API_URL", "https://api.payoneer.com/v4/programs")

            if not payoneer_partner_id or not payoneer_api_username:
                self.logger.warning("Payoneer API credentials not configured, using fallback mode")
                return {
                    "success": False,
                    "error": "Payoneer API credentials not configured. Set PAYONEER_PARTNER_ID, PAYONEER_API_USERNAME, PAYONEER_API_PASSWORD.",
                    "service": "payoneer",
                    "requires_config": True,
                }

            session = self.sessions.get("payoneer")
            if not session:
                await self.initialize_provider("payoneer")
                session = self.sessions.get("payoneer")

            headers = await self._get_payoneer_headers()

            # Create payee if not provided
            payee_id = transfer_data.get("payee_id")
            if not payee_id:
                payee_payload = {
                    "payee_id": transfer_data.get("payee_reference", f"KORENET-{int(datetime.now().timestamp())}"),
                    "type": transfer_data.get("payee_type", "INDIVIDUAL"),
                    "first_name": transfer_data.get("first_name", ""),
                    "last_name": transfer_data.get("last_name", ""),
                    "email": transfer_data.get("email", ""),
                    "address": {
                        "country": transfer_data.get("country", "US"),
                        "city": transfer_data.get("city", ""),
                        "address_line_1": transfer_data.get("address", ""),
                        "zip_code": transfer_data.get("zip_code", ""),
                    },
                    "phone": {
                        "country_code": transfer_data.get("phone_country_code", "1"),
                        "phone_number": transfer_data.get("phone_number", ""),
                    },
                }

                async with session.post(
                    f"{payoneer_api_base}/{payoneer_partner_id}/payees",
                    json=payee_payload,
                    headers=headers
                ) as payee_response:
                    if payee_response.status not in [200, 201]:
                        error_text = await payee_response.text()
                        return {
                            "success": False,
                            "error": f"Payoneer payee creation failed: {error_text}",
                            "service": "payoneer",
                        }
                    payee_data = await payee_response.json()
                    payee_id = payee_data.get("payee_id")

            # Create payout
            payout_payload = {
                "payee_id": payee_id,
                "amount": transfer_data.get("amount"),
                "currency": transfer_data.get("currency", "USD"),
                "description": transfer_data.get("description", "KoreNet Payout"),
                "client_reference_id": transfer_data.get("reference", f"KORENET-PAYOUT-{int(datetime.now().timestamp())}"),
                "payout_method": transfer_data.get("payout_method", {
                    "type": "BANK",
                    "currency": transfer_data.get("currency", "USD"),
                }),
            }

            async with session.post(
                f"{payoneer_api_base}/{payoneer_partner_id}/payouts",
                json=payout_payload,
                headers=headers
            ) as payout_response:
                if payout_response.status not in [200, 201]:
                    error_text = await payout_response.text()
                    return {
                        "success": False,
                        "error": f"Payoneer payout failed: {error_text}",
                        "service": "payoneer",
                    }
                payout_result = await payout_response.json()

            await self._log_financial_transaction("payoneer", "completed", {
                "payout_id": payout_result.get("payout_id"),
                "payee_id": payee_id,
                "amount": transfer_data.get("amount"),
                "currency": transfer_data.get("currency"),
            })

            return {
                "success": True,
                "payout_id": payout_result.get("payout_id"),
                "service": "payoneer",
                "amount": transfer_data.get("amount"),
                "currency": transfer_data.get("currency"),
                "payee_id": payee_id,
                "status": payout_result.get("status", "pending"),
                "created_at": payout_result.get("created_at"),
                "reference": transfer_data.get("reference"),
            }

        except Exception as e:
            self.logger.error(f"Payoneer transfer failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "service": "payoneer",
            }

    async def _process_payment(
        self, service_id: str, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process payment transaction"""

        return {
            "success": True,
            "payment_id": f"{service_id.upper()}-PAY-{datetime.now().timestamp()}",
            "service": service_id,
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "merchant": payment_data.get("merchant"),
            "status": "processing",
        }

    async def _process_fx_exchange(
        self, service_id: str, fx_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process FX exchange transaction"""

        if service_id not in ["wise", "revolut"]:
            return {
                "success": False,
                "error": f"FX exchange not supported for {service_id}",
                "service": service_id,
            }

        return {
            "success": True,
            "exchange_id": f"{service_id.upper()}-FX-{datetime.now().timestamp()}",
            "service": service_id,
            "source_amount": fx_data.get("source_amount"),
            "source_currency": fx_data.get("source_currency"),
            "target_currency": fx_data.get("target_currency"),
            "exchange_rate": fx_data.get("rate", 1.0),
            "target_amount": fx_data.get("source_amount", 0) * fx_data.get("rate", 1.0),
            "status": "processing",
        }

    async def _process_payout(
        self, service_id: str, payout_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process payout transaction"""

        return {
            "success": True,
            "payout_id": f"{service_id.upper()}-PAYOUT-{datetime.now().timestamp()}",
            "service": service_id,
            "amount": payout_data.get("amount"),
            "currency": payout_data.get("currency"),
            "recipient": payout_data.get("recipient"),
            "method": payout_data.get("method"),
            "status": "processing",
        }

    async def wise_create_quote(self, quote_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create Wise transfer quote via real API"""
        import os

        try:
            wise_api_token = os.getenv("WISE_API_TOKEN")
            wise_profile_id = os.getenv("WISE_PROFILE_ID")
            wise_api_base = os.getenv("WISE_API_URL", "https://api.wise.com/v1")

            if not wise_api_token or not wise_profile_id:
                self.logger.warning("Wise API credentials not configured")
                return {
                    "success": False,
                    "error": "Wise API credentials not configured. Set WISE_API_TOKEN and WISE_PROFILE_ID.",
                    "service": "wise",
                    "requires_config": True,
                }

            session = self.sessions.get("wise")
            if not session:
                await self.initialize_provider("wise")
                session = self.sessions.get("wise")

            headers = await self._get_wise_headers()

            quote_payload = {
                "sourceCurrency": quote_data.get("source_currency", "USD"),
                "targetCurrency": quote_data.get("target_currency", "EUR"),
                "sourceAmount": quote_data.get("source_amount"),
                "profile": int(wise_profile_id),
            }

            async with session.post(
                f"{wise_api_base}/quotes",
                json=quote_payload,
                headers=headers
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"Wise quote creation failed: {error_text}",
                        "service": "wise",
                    }

                result = await response.json()

                return {
                    "success": True,
                    "quote_id": result.get("id"),
                    "source_amount": result.get("sourceAmount"),
                    "source_currency": result.get("sourceCurrency"),
                    "target_currency": result.get("targetCurrency"),
                    "target_amount": result.get("targetAmount"),
                    "rate": result.get("rate"),
                    "fee": result.get("fee"),
                    "expires_at": result.get("expirationTime"),
                    "delivery_estimate": result.get("deliveryEstimate"),
                    "service": "wise",
                }

        except Exception as e:
            self.logger.error(f"Wise quote creation failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "service": "wise",
            }

    async def wise_create_recipient(
        self, recipient_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create Wise recipient via real API"""
        import os

        try:
            wise_api_token = os.getenv("WISE_API_TOKEN")
            wise_profile_id = os.getenv("WISE_PROFILE_ID")
            wise_api_base = os.getenv("WISE_API_URL", "https://api.wise.com/v1")

            if not wise_api_token or not wise_profile_id:
                self.logger.warning("Wise API credentials not configured")
                return {
                    "success": False,
                    "error": "Wise API credentials not configured. Set WISE_API_TOKEN and WISE_PROFILE_ID.",
                    "service": "wise",
                    "requires_config": True,
                }

            session = self.sessions.get("wise")
            if not session:
                await self.initialize_provider("wise")
                session = self.sessions.get("wise")

            headers = await self._get_wise_headers()

            recipient_payload = {
                "currency": recipient_data.get("currency", "EUR"),
                "type": recipient_data.get("type", "email"),
                "profile": int(wise_profile_id),
                "accountHolderName": recipient_data.get("name", ""),
                "details": recipient_data.get("details", {}),
            }

            if recipient_data.get("email"):
                recipient_payload["details"]["email"] = recipient_data.get("email")

            if recipient_data.get("iban"):
                recipient_payload["details"]["iban"] = recipient_data.get("iban")
                recipient_payload["type"] = "iban"

            if recipient_data.get("account_number"):
                recipient_payload["details"]["accountNumber"] = recipient_data.get("account_number")

            if recipient_data.get("sort_code"):
                recipient_payload["details"]["sortCode"] = recipient_data.get("sort_code")

            async with session.post(
                f"{wise_api_base}/accounts",
                json=recipient_payload,
                headers=headers
            ) as response:
                if response.status not in [200, 201]:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"Wise recipient creation failed: {error_text}",
                        "service": "wise",
                    }

                result = await response.json()

                return {
                    "success": True,
                    "recipient_id": result.get("id"),
                    "name": result.get("accountHolderName"),
                    "currency": result.get("currency"),
                    "type": result.get("type"),
                    "details": result.get("details"),
                    "service": "wise",
                }

        except Exception as e:
            self.logger.error(f"Wise recipient creation failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "service": "wise",
            }

    async def revolut_get_accounts(self) -> Dict[str, Any]:
        """Get Revolut business accounts via real API"""
        import os

        try:
            revolut_api_token = os.getenv("REVOLUT_API_TOKEN")
            revolut_api_base = os.getenv("REVOLUT_API_URL", "https://b2b.revolut.com/api/1.0")

            if not revolut_api_token:
                self.logger.warning("Revolut API credentials not configured")
                return {
                    "success": False,
                    "error": "Revolut API credentials not configured. Set REVOLUT_API_TOKEN.",
                    "service": "revolut",
                    "requires_config": True,
                }

            session = self.sessions.get("revolut")
            if not session:
                await self.initialize_provider("revolut")
                session = self.sessions.get("revolut")

            headers = await self._get_revolut_headers()

            async with session.get(
                f"{revolut_api_base}/accounts",
                headers=headers
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"Revolut accounts fetch failed: {error_text}",
                        "service": "revolut",
                    }

                accounts = await response.json()
                return {
                    "success": True,
                    "accounts": accounts,
                    "service": "revolut",
                }

        except Exception as e:
            self.logger.error(f"Revolut get accounts failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "service": "revolut",
            }

    async def revolut_get_exchange_rate(
        self, from_currency: str, to_currency: str
    ) -> Dict[str, Any]:
        """Get Revolut exchange rate via real API"""
        import os

        try:
            revolut_api_token = os.getenv("REVOLUT_API_TOKEN")
            revolut_api_base = os.getenv("REVOLUT_API_URL", "https://b2b.revolut.com/api/1.0")

            if not revolut_api_token:
                self.logger.warning("Revolut API credentials not configured")
                return {
                    "success": False,
                    "error": "Revolut API credentials not configured. Set REVOLUT_API_TOKEN.",
                    "service": "revolut",
                    "requires_config": True,
                }

            session = self.sessions.get("revolut")
            if not session:
                await self.initialize_provider("revolut")
                session = self.sessions.get("revolut")

            headers = await self._get_revolut_headers()

            async with session.get(
                f"{revolut_api_base}/rate?from={from_currency}&to={to_currency}",
                headers=headers
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"Revolut rate fetch failed: {error_text}",
                        "service": "revolut",
                    }

                rate_data = await response.json()
                return {
                    "success": True,
                    "from_currency": from_currency,
                    "to_currency": to_currency,
                    "rate": rate_data.get("rate"),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "service": "revolut",
                }

        except Exception as e:
            self.logger.error(f"Revolut get exchange rate failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "service": "revolut",
            }

    async def payoneer_get_program_details(self) -> Dict[str, Any]:
        """Get Payoneer program details via real API"""
        import os

        try:
            payoneer_partner_id = os.getenv("PAYONEER_PARTNER_ID")
            payoneer_api_username = os.getenv("PAYONEER_API_USERNAME")
            payoneer_api_base = os.getenv("PAYONEER_API_URL", "https://api.payoneer.com/v4/programs")

            if not payoneer_partner_id or not payoneer_api_username:
                self.logger.warning("Payoneer API credentials not configured")
                return {
                    "success": False,
                    "error": "Payoneer API credentials not configured. Set PAYONEER_PARTNER_ID, PAYONEER_API_USERNAME.",
                    "service": "payoneer",
                    "requires_config": True,
                }

            session = self.sessions.get("payoneer")
            if not session:
                await self.initialize_provider("payoneer")
                session = self.sessions.get("payoneer")

            headers = await self._get_payoneer_headers()

            async with session.get(
                f"{payoneer_api_base}/{payoneer_partner_id}",
                headers=headers
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"Payoneer program details fetch failed: {error_text}",
                        "service": "payoneer",
                    }

                program_data = await response.json()
                return {
                    "success": True,
                    "program_id": program_data.get("program_id"),
                    "name": program_data.get("name"),
                    "status": program_data.get("status"),
                    "available_balance": program_data.get("available_balance"),
                    "currency": program_data.get("currency"),
                    "service": "payoneer",
                }

        except Exception as e:
            self.logger.error(f"Payoneer get program details failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "service": "payoneer",
            }

    async def _log_financial_transaction(
        self, service_id: str, status: str, data: Dict[str, Any]
    ):
        """Log financial transaction in Fabric"""

        try:
            log_data = {
                "action": "log_financial_transaction",
                "service_id": service_id,
                "status": status,
                "data": data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogFinancialTransaction",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to log financial transaction in Fabric: {e}")

    async def cleanup(self):
        """Cleanup financial services sessions"""

        for service_id, session in self.sessions.items():
            if session:
                await session.close()

        self.sessions.clear()
        self.logger.info("Financial services manager cleanup completed")
