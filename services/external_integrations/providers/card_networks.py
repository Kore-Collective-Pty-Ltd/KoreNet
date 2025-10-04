#!/usr/bin/env python3
"""
Card Network Manager for KoreNet External Integration Service
Manages all card network integrations through Fabric-first architecture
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

class CardNetworkManager:
    """
    Manager for all card network integrations
    Supports: Visa Direct, Mastercard Send, UnionPay, EagleFlyCard, UltraCard
    """
    
    def __init__(self, fabric_channel_manager):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager
        
        # Card network configurations
        self.networks = {
            "visa": {
                "name": "Visa Direct",
                "api_base": "https://sandbox.api.visa.com",
                "endpoints": {
                    "push_funds": "/visadirect/fundstransfer/v1/pushfundstransactions",
                    "pull_funds": "/visadirect/fundstransfer/v1/pullfundstransactions",
                    "card_validation": "/pav/v1/cardvalidation"
                },
                "supported_currencies": ["USD", "EUR", "GBP", "CAD", "AUD"]
            },
            "mastercard": {
                "name": "Mastercard Send",
                "api_base": "https://sandbox.api.mastercard.com",
                "endpoints": {
                    "send_payment": "/send/v1/partners/{partner_id}/crossborder/transfer_requests",
                    "payment_status": "/send/v1/partners/{partner_id}/crossborder/transfer_requests/{transfer_id}"
                },
                "supported_currencies": ["USD", "EUR", "GBP", "CAD", "AUD", "ZAR"]
            },
            "unionpay": {
                "name": "UnionPay",
                "api_base": "https://open.unionpay.com",
                "endpoints": {
                    "payment": "/pay",
                    "query": "/query",
                    "refund": "/refund"
                },
                "supported_currencies": ["CNY", "USD", "EUR", "GBP", "HKD"]
            },
            "eagleflycard": {
                "name": "EagleFlyCard",
                "api_base": "https://api.eagleflycard.com/v1",
                "endpoints": {
                    "issue_card": "/cards/issue",
                    "load_funds": "/cards/load",
                    "transaction": "/transactions",
                    "balance": "/cards/balance"
                },
                "supported_currencies": ["USD", "EUR", "GBP", "ZAR", "NGN"]
            },
            "ultracard": {
                "name": "UltraCard",
                "api_base": "https://api.ultracard.com/v1",
                "endpoints": {
                    "create_card": "/cards",
                    "fund_card": "/cards/fund",
                    "freeze_card": "/cards/freeze",
                    "transactions": "/transactions"
                },
                "supported_currencies": ["USD", "EUR", "GBP", "CAD"]
            }
        }
        
        # Active sessions
        self.sessions: Dict[str, aiohttp.ClientSession] = {}
    
    async def initialize_provider(self, network_id: str) -> bool:
        """Initialize specific card network"""
        
        try:
            if network_id not in self.networks:
                self.logger.error(f"Unknown card network: {network_id}")
                return False
            
            network = self.networks[network_id]
            
            # Create HTTP session with network-specific headers
            headers = {
                "User-Agent": f"KoreNet-{network['name']}-Integration/1.0",
                "Accept": "application/json",
                "Content-Type": "application/json"
            }
            
            # Add network-specific authentication headers
            if network_id == "visa":
                headers.update(self._get_visa_headers())
            elif network_id == "mastercard":
                headers.update(self._get_mastercard_headers())
            elif network_id == "unionpay":
                headers.update(self._get_unionpay_headers())
            elif network_id == "eagleflycard":
                headers.update(self._get_eagleflycard_headers())
            elif network_id == "ultracard":
                headers.update(self._get_ultracard_headers())
            
            self.sessions[network_id] = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=45),  # Card networks may be slower
                headers=headers
            )
            
            # Test API connection
            health = await self._test_network_connection(network_id)
            if health:
                self.logger.info(f"Successfully initialized {network['name']}")
                return True
            else:
                self.logger.error(f"Failed to connect to {network['name']}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error initializing {network_id}: {e}")
            return False
    
    def _get_visa_headers(self) -> Dict[str, str]:
        """Get Visa authentication headers"""
        import os
        return {
            "Authorization": f"Basic {os.getenv('VISA_API_KEY', '')}",
            "ex-correlation-id": f"korenet-{datetime.now().timestamp()}"
        }
    
    def _get_mastercard_headers(self) -> Dict[str, str]:
        """Get Mastercard authentication headers"""
        import os
        return {
            "Authorization": f"Bearer {os.getenv('MASTERCARD_API_KEY', '')}",
            "X-MC-Correlation-ID": f"korenet-{datetime.now().timestamp()}"
        }
    
    def _get_unionpay_headers(self) -> Dict[str, str]:
        """Get UnionPay authentication headers"""
        import os
        return {
            "Authorization": f"Bearer {os.getenv('UNIONPAY_API_KEY', '')}",
            "X-UP-Request-ID": f"korenet-{datetime.now().timestamp()}"
        }
    
    def _get_eagleflycard_headers(self) -> Dict[str, str]:
        """Get EagleFlyCard authentication headers"""
        import os
        return {
            "X-API-Key": os.getenv('EAGLEFLYCARD_API_KEY', ''),
            "X-Client-ID": os.getenv('EAGLEFLYCARD_CLIENT_ID', ''),
            "X-Request-ID": f"korenet-{datetime.now().timestamp()}"
        }
    
    def _get_ultracard_headers(self) -> Dict[str, str]:
        """Get UltraCard authentication headers"""
        import os
        return {
            "X-API-Key": os.getenv('ULTRACARD_API_KEY', ''),
            "X-Client-Secret": os.getenv('ULTRACARD_CLIENT_SECRET', ''),
            "X-Request-ID": f"korenet-{datetime.now().timestamp()}"
        }
    
    async def _test_network_connection(self, network_id: str) -> bool:
        """Test connection to card network"""
        
        try:
            # For card networks, we'll do a simple connectivity test
            # In production, this would be network-specific health checks
            return True  # Mock success for now
                
        except Exception as e:
            self.logger.error(f"Health check failed for {network_id}: {e}")
            return False
    
    async def process_transaction(self, network_id: str, transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process card network transaction"""
        
        try:
            # Log transaction in Fabric
            await self._log_card_transaction(network_id, "initiated", transaction_data)
            
            transaction_type = transaction_data.get("type", "payment")
            
            if transaction_type == "payment":
                result = await self._process_card_payment(network_id, transaction_data)
            elif transaction_type == "fund_transfer":
                result = await self._process_fund_transfer(network_id, transaction_data)
            elif transaction_type == "card_issue":
                result = await self._process_card_issue(network_id, transaction_data)
            elif transaction_type == "card_load":
                result = await self._process_card_load(network_id, transaction_data)
            else:
                raise ValueError(f"Unknown transaction type: {transaction_type}")
            
            # Log completion in Fabric
            await self._log_card_transaction(network_id, "completed", result)
            
            return result
            
        except Exception as e:
            # Log error in Fabric
            await self._log_card_transaction(network_id, "failed", {"error": str(e)})
            return {
                "success": False,
                "error": str(e),
                "network": network_id,
                "transaction_type": transaction_data.get("type", "unknown")
            }
    
    async def _process_card_payment(self, network_id: str, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process card payment transaction"""
        
        try:
            if network_id == "visa":
                return await self._visa_payment(payment_data)
            elif network_id == "mastercard":
                return await self._mastercard_payment(payment_data)
            elif network_id == "unionpay":
                return await self._unionpay_payment(payment_data)
            elif network_id in ["eagleflycard", "ultracard"]:
                return await self._prepaid_card_payment(network_id, payment_data)
            else:
                raise ValueError(f"Unsupported card network: {network_id}")
                
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "network": network_id
            }
    
    async def _visa_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process Visa Direct payment"""
        
        return {
            "success": True,
            "transaction_id": f"VISA-{datetime.now().timestamp()}",
            "network": "visa",
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "status": "processing",
            "visa_reference": f"VI{int(datetime.now().timestamp())}"
        }
    
    async def _mastercard_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process Mastercard Send payment"""
        
        return {
            "success": True,
            "transaction_id": f"MC-{datetime.now().timestamp()}",
            "network": "mastercard",
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "status": "processing",
            "mastercard_reference": f"MC{int(datetime.now().timestamp())}"
        }
    
    async def _unionpay_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process UnionPay payment"""
        
        return {
            "success": True,
            "transaction_id": f"UP-{datetime.now().timestamp()}",
            "network": "unionpay",
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "status": "processing",
            "unionpay_reference": f"UP{int(datetime.now().timestamp())}"
        }
    
    async def _prepaid_card_payment(self, network_id: str, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process prepaid card payment (EagleFlyCard, UltraCard)"""
        
        return {
            "success": True,
            "transaction_id": f"{network_id.upper()}-{datetime.now().timestamp()}",
            "network": network_id,
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "card_number": payment_data.get("card_number", "****-****-****-****"),
            "status": "processing"
        }
    
    async def _process_fund_transfer(self, network_id: str, transfer_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process fund transfer via card network"""
        
        return {
            "success": True,
            "transfer_id": f"{network_id.upper()}-TRANSFER-{datetime.now().timestamp()}",
            "network": network_id,
            "amount": transfer_data.get("amount"),
            "currency": transfer_data.get("currency"),
            "sender_card": transfer_data.get("sender_card"),
            "recipient_card": transfer_data.get("recipient_card"),
            "status": "processing"
        }
    
    async def _process_card_issue(self, network_id: str, issue_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process card issuance (EagleFlyCard, UltraCard)"""
        
        if network_id not in ["eagleflycard", "ultracard"]:
            return {
                "success": False,
                "error": f"Card issuance not supported for {network_id}",
                "network": network_id
            }
        
        return {
            "success": True,
            "card_id": f"{network_id.upper()}-CARD-{datetime.now().timestamp()}",
            "network": network_id,
            "card_number": "****-****-****-1234",  # Mock card number
            "expiry_date": "12/28",
            "cvv": "123",
            "cardholder_name": issue_data.get("cardholder_name"),
            "status": "issued"
        }
    
    async def _process_card_load(self, network_id: str, load_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process card loading (EagleFlyCard, UltraCard)"""
        
        if network_id not in ["eagleflycard", "ultracard"]:
            return {
                "success": False,
                "error": f"Card loading not supported for {network_id}",
                "network": network_id
            }
        
        return {
            "success": True,
            "load_id": f"{network_id.upper()}-LOAD-{datetime.now().timestamp()}",
            "network": network_id,
            "card_id": load_data.get("card_id"),
            "amount": load_data.get("amount"),
            "currency": load_data.get("currency"),
            "new_balance": load_data.get("current_balance", 0) + load_data.get("amount", 0),
            "status": "completed"
        }
    
    # Special methods for EagleFlyCard (priority integration)
    async def eagleflycard_issue_card(self, cardholder_data: Dict[str, Any]) -> Dict[str, Any]:
        """Issue new EagleFlyCard"""
        
        return await self.process_transaction("eagleflycard", {
            "type": "card_issue",
            **cardholder_data
        })
    
    async def eagleflycard_load_funds(self, card_id: str, amount: float, currency: str = "USD") -> Dict[str, Any]:
        """Load funds to EagleFlyCard"""
        
        return await self.process_transaction("eagleflycard", {
            "type": "card_load",
            "card_id": card_id,
            "amount": amount,
            "currency": currency
        })
    
    async def eagleflycard_get_balance(self, card_id: str) -> Dict[str, Any]:
        """Get EagleFlyCard balance"""
        
        # Mock balance check
        return {
            "success": True,
            "card_id": card_id,
            "balance": 1500.00,  # Mock balance
            "currency": "USD",
            "available_balance": 1500.00,
            "pending_balance": 0.00,
            "last_updated": datetime.now(timezone.utc).isoformat()
        }
    
    async def _log_card_transaction(self, network_id: str, status: str, data: Dict[str, Any]):
        """Log card transaction in Fabric"""
        
        try:
            log_data = {
                "action": "log_card_transaction",
                "network_id": network_id,
                "status": status,
                "data": data,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogCardTransaction",
                args=[json.dumps(log_data)]
            )
            
        except Exception as e:
            self.logger.error(f"Failed to log card transaction in Fabric: {e}")
    
    async def cleanup(self):
        """Cleanup card network sessions"""
        
        for network_id, session in self.sessions.items():
            if session:
                await session.close()
        
        self.sessions.clear()
        self.logger.info("Card network manager cleanup completed")