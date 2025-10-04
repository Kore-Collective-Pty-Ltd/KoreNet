#!/usr/bin/env python3
"""
External Integration Chaincode for KoreNet Fabric Network
Manages all external provider integrations, transactions, and webhook events
"""

import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List
from hfc.fabric_ca import CaClient
from hfc.fabric_network import Network
from hfc.fabric_network.contract import Contract

class ExternalIntegrationChaincode:
    """
    Chaincode for managing external integrations through Hyperledger Fabric
    Provides immutable audit trails for all external provider communications
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # State keys
        self.PROVIDER_PREFIX = "PROVIDER"
        self.TRANSACTION_PREFIX = "TRANSACTION"
        self.WEBHOOK_PREFIX = "WEBHOOK"
        self.VALE_PREFIX = "VALE"
        self.CRYPTO_PREFIX = "CRYPTO"
        self.PAYMENT_PREFIX = "PAYMENT"
        self.CARD_PREFIX = "CARD"
        self.FINANCIAL_PREFIX = "FINANCIAL"
    
    async def RegisterProvider(self, ctx, args: str) -> str:
        """Register external provider"""
        
        try:
            registration_data = json.loads(args)
            
            provider_id = registration_data["provider_id"]
            key = f"{self.PROVIDER_PREFIX}:{provider_id}"
            
            # Check if provider already exists
            existing_data = await ctx.stub.get_state(key)
            if existing_data:
                # Update existing provider
                existing_provider = json.loads(existing_data.decode())
                existing_provider.update(registration_data)
                registration_data = existing_provider
            
            registration_data["registered_at"] = datetime.now(timezone.utc).isoformat()
            registration_data["last_updated"] = datetime.now(timezone.utc).isoformat()
            
            # Store provider data
            await ctx.stub.put_state(key, json.dumps(registration_data))
            
            # Emit event
            await ctx.stub.set_event("ProviderRegistered", json.dumps({
                "provider_id": provider_id,
                "provider_name": registration_data.get("provider_name"),
                "provider_type": registration_data.get("provider_type"),
                "timestamp": registration_data["registered_at"]
            }))
            
            return json.dumps({
                "success": True,
                "provider_id": provider_id,
                "status": "registered"
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def UpdateProviderStatus(self, ctx, args: str) -> str:
        """Update provider status"""
        
        try:
            status_data = json.loads(args)
            
            provider_id = status_data["provider_id"]
            key = f"{self.PROVIDER_PREFIX}:{provider_id}"
            
            # Get existing provider data
            existing_data = await ctx.stub.get_state(key)
            if not existing_data:
                return json.dumps({
                    "success": False,
                    "error": f"Provider {provider_id} not found"
                })
            
            provider_data = json.loads(existing_data.decode())
            provider_data["status"] = status_data["status"]
            provider_data["last_heartbeat"] = status_data.get("last_heartbeat")
            provider_data["last_updated"] = status_data["timestamp"]
            
            # Store updated data
            await ctx.stub.put_state(key, json.dumps(provider_data))
            
            # Emit event
            await ctx.stub.set_event("ProviderStatusUpdated", json.dumps({
                "provider_id": provider_id,
                "status": status_data["status"],
                "timestamp": status_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "provider_id": provider_id,
                "status": status_data["status"]
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogTransaction(self, ctx, args: str) -> str:
        """Log external transaction"""
        
        try:
            log_data = json.loads(args)
            
            provider_id = log_data["provider_id"]
            transaction_id = f"{provider_id}-{datetime.now().timestamp()}"
            key = f"{self.TRANSACTION_PREFIX}:{transaction_id}"
            
            log_data["transaction_id"] = transaction_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store transaction log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("TransactionLogged", json.dumps({
                "transaction_id": transaction_id,
                "provider_id": provider_id,
                "status": log_data["status"],
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "transaction_id": transaction_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogWebhook(self, ctx, args: str) -> str:
        """Log webhook receipt"""
        
        try:
            log_data = json.loads(args)
            
            provider_id = log_data["provider_id"]
            webhook_id = f"{provider_id}-webhook-{datetime.now().timestamp()}"
            key = f"{self.WEBHOOK_PREFIX}:{webhook_id}"
            
            log_data["webhook_id"] = webhook_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store webhook log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("WebhookLogged", json.dumps({
                "webhook_id": webhook_id,
                "provider_id": provider_id,
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "webhook_id": webhook_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def RegisterValeBridge(self, ctx, args: str) -> str:
        """Register Vale Generic Bridge"""
        
        try:
            registration_data = json.loads(args)
            
            key = f"{self.VALE_PREFIX}:bridge"
            registration_data["registered_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store Vale bridge data
            await ctx.stub.put_state(key, json.dumps(registration_data))
            
            # Emit event
            await ctx.stub.set_event("ValeBridgeRegistered", json.dumps({
                "bridge_type": registration_data["bridge_type"],
                "status": registration_data["status"],
                "timestamp": registration_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "vale_bridge": "registered"
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogValeTransaction(self, ctx, args: str) -> str:
        """Log Vale transaction"""
        
        try:
            log_data = json.loads(args)
            
            transaction_id = log_data["transaction_id"]
            key = f"{self.VALE_PREFIX}:transaction:{transaction_id}"
            
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store Vale transaction log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("ValeTransactionLogged", json.dumps({
                "transaction_id": transaction_id,
                "event": log_data["event"],
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "transaction_id": transaction_id,
                "event": log_data["event"]
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogValeWebhook(self, ctx, args: str) -> str:
        """Log Vale webhook"""
        
        try:
            log_data = json.loads(args)
            
            transaction_id = log_data.get("transaction_id", "unknown")
            webhook_id = f"vale-webhook-{datetime.now().timestamp()}"
            key = f"{self.VALE_PREFIX}:webhook:{webhook_id}"
            
            log_data["webhook_id"] = webhook_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store Vale webhook log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("ValeWebhookLogged", json.dumps({
                "webhook_id": webhook_id,
                "transaction_id": transaction_id,
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "webhook_id": webhook_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogCryptoTransaction(self, ctx, args: str) -> str:
        """Log cryptocurrency transaction"""
        
        try:
            log_data = json.loads(args)
            
            exchange_id = log_data["exchange_id"]
            crypto_tx_id = f"{exchange_id}-crypto-{datetime.now().timestamp()}"
            key = f"{self.CRYPTO_PREFIX}:{crypto_tx_id}"
            
            log_data["crypto_transaction_id"] = crypto_tx_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store crypto transaction log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("CryptoTransactionLogged", json.dumps({
                "crypto_transaction_id": crypto_tx_id,
                "exchange_id": exchange_id,
                "status": log_data["status"],
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "crypto_transaction_id": crypto_tx_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogPaymentTransaction(self, ctx, args: str) -> str:
        """Log payment processor transaction"""
        
        try:
            log_data = json.loads(args)
            
            processor_id = log_data["processor_id"]
            payment_tx_id = f"{processor_id}-payment-{datetime.now().timestamp()}"
            key = f"{self.PAYMENT_PREFIX}:{payment_tx_id}"
            
            log_data["payment_transaction_id"] = payment_tx_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store payment transaction log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("PaymentTransactionLogged", json.dumps({
                "payment_transaction_id": payment_tx_id,
                "processor_id": processor_id,
                "status": log_data["status"],
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "payment_transaction_id": payment_tx_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogCardTransaction(self, ctx, args: str) -> str:
        """Log card network transaction"""
        
        try:
            log_data = json.loads(args)
            
            network_id = log_data["network_id"]
            card_tx_id = f"{network_id}-card-{datetime.now().timestamp()}"
            key = f"{self.CARD_PREFIX}:{card_tx_id}"
            
            log_data["card_transaction_id"] = card_tx_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store card transaction log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("CardTransactionLogged", json.dumps({
                "card_transaction_id": card_tx_id,
                "network_id": network_id,
                "status": log_data["status"],
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "card_transaction_id": card_tx_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogFinancialTransaction(self, ctx, args: str) -> str:
        """Log financial services transaction"""
        
        try:
            log_data = json.loads(args)
            
            service_id = log_data["service_id"]
            financial_tx_id = f"{service_id}-financial-{datetime.now().timestamp()}"
            key = f"{self.FINANCIAL_PREFIX}:{financial_tx_id}"
            
            log_data["financial_transaction_id"] = financial_tx_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store financial transaction log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("FinancialTransactionLogged", json.dumps({
                "financial_transaction_id": financial_tx_id,
                "service_id": service_id,
                "status": log_data["status"],
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "financial_transaction_id": financial_tx_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogWebhookEvent(self, ctx, args: str) -> str:
        """Log webhook event"""
        
        try:
            log_data = json.loads(args)
            
            provider_id = log_data["provider_id"]
            webhook_event_id = f"{provider_id}-webhook-event-{datetime.now().timestamp()}"
            key = f"{self.WEBHOOK_PREFIX}:event:{webhook_event_id}"
            
            log_data["webhook_event_id"] = webhook_event_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store webhook event log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("WebhookEventLogged", json.dumps({
                "webhook_event_id": webhook_event_id,
                "provider_id": provider_id,
                "event_type": log_data["event_type"],
                "timestamp": log_data["timestamp"]
            }))
            
            return json.dumps({
                "success": True,
                "webhook_event_id": webhook_event_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def LogWebhookProcessing(self, ctx, args: str) -> str:
        """Log webhook processing completion"""
        
        try:
            log_data = json.loads(args)
            
            provider_id = log_data["provider_id"]
            processing_id = f"{provider_id}-webhook-processing-{datetime.now().timestamp()}"
            key = f"{self.WEBHOOK_PREFIX}:processing:{processing_id}"
            
            log_data["processing_id"] = processing_id
            log_data["logged_at"] = datetime.now(timezone.utc).isoformat()
            
            # Store webhook processing log
            await ctx.stub.put_state(key, json.dumps(log_data))
            
            # Emit event
            await ctx.stub.set_event("WebhookProcessingLogged", json.dumps({
                "processing_id": processing_id,
                "provider_id": provider_id,
                "event_type": log_data["event_type"],
                "processed": log_data["processed"],
                "processed_at": log_data["processed_at"]
            }))
            
            return json.dumps({
                "success": True,
                "processing_id": processing_id
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def GetProvider(self, ctx, provider_id: str) -> str:
        """Get provider information"""
        
        try:
            key = f"{self.PROVIDER_PREFIX}:{provider_id}"
            provider_data = await ctx.stub.get_state(key)
            
            if not provider_data:
                return json.dumps({
                    "success": False,
                    "error": f"Provider {provider_id} not found"
                })
            
            return provider_data.decode()
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def GetTransactionHistory(self, ctx, provider_id: str) -> str:
        """Get transaction history for provider"""
        
        try:
            # Query transactions by provider
            query = {
                "selector": {
                    "provider_id": provider_id
                }
            }
            
            results = []
            iterator = await ctx.stub.get_query_result(json.dumps(query))
            
            async for result in iterator:
                results.append(json.loads(result.value.decode()))
            
            return json.dumps({
                "success": True,
                "provider_id": provider_id,
                "transactions": results
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })
    
    async def GetServiceStatus(self, ctx) -> str:
        """Get external integration service status"""
        
        try:
            return json.dumps({
                "service": "External Integration Chaincode",
                "status": "healthy",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "version": "1.0.0"
            })
            
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": str(e)
            })

# Chaincode entry point
def main():
    """Main chaincode entry point"""
    chaincode = ExternalIntegrationChaincode()
    # Register chaincode functions
    # This would be done through the Fabric SDK in a real implementation
    
if __name__ == "__main__":
    main()