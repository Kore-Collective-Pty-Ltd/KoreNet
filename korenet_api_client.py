#!/usr/bin/env python3
"""
KoreNet Production API Client
Centralized client for all KoreNet API operations with proper authentication
"""

import os
import sys
import json
import time
import hmac
import hashlib
import uuid
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


def redact_sensitive(value: str, show_chars: int = 4) -> str:
    """Redact sensitive information for logging"""
    if not value or len(value) <= show_chars:
        return "****"
    return f"{'*' * (len(value) - show_chars)}{value[-show_chars:]}"


class KoreNetApiClient:
    """Centralized KoreNet API client with authentication and retry logic"""
    
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        self.orchestrator_url = os.getenv("ORCHESTRATOR_URL", "https://command.korenet.cloud/api/v1")
        self.router_url = os.getenv("ROUTER_URL", "https://korerouter.korenet.cloud/api/v1")
        
        self.bearer_token = os.getenv("KORENET_PROD_TOKEN")
        self.lick_secret = os.getenv("KORE_LICK_HMAC_KEY")
        
        if not self.bearer_token:
            logger.error("KORENET_PROD_TOKEN not set - production operations will fail")
            raise ValueError("KORENET_PROD_TOKEN environment variable is required")
        
        if not self.lick_secret:
            logger.warning("KORE_LICK_HMAC_KEY not set - LICK authentication will be unavailable")
        
        self.session = self._create_session()
        
        logger.info(f"KoreNet API Client initialized")
        logger.info(f"  API Base: {self.api_base_url}")
        logger.info(f"  Orchestrator: {self.orchestrator_url}")
        logger.info(f"  Router: {self.router_url}")
        logger.info(f"  Bearer Token: {redact_sensitive(self.bearer_token)}")
    
    def _create_session(self) -> requests.Session:
        """Create requests session with retry logic"""
        session = requests.Session()
        
        retry_strategy = Retry(
            total=5,
            backoff_factor=2,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "PUT", "PATCH", "DELETE"]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    def generate_lick_signature(self, body: str, timestamp: int) -> str:
        """Generate LICK HMAC-SHA256 signature"""
        if not self.lick_secret:
            raise ValueError("LICK secret not available")
        
        try:
            canonical_string = f"{body}{timestamp}"
            signature = hmac.new(
                self.lick_secret.encode("utf-8"),
                canonical_string.encode("utf-8"),
                hashlib.sha256
            ).hexdigest()
            return signature
        except Exception as e:
            logger.error(f"LICK signature generation failed: {e}")
            raise
    
    def _get_headers(self, include_lick: bool = False, body: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """Get request headers with authentication"""
        headers = {
            "Authorization": f"Bearer {self.bearer_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "production-api-client/v1.0"
        }
        
        if include_lick and body:
            timestamp = int(time.time())
            body_str = json.dumps(body, separators=(",", ":"))
            signature = self.generate_lick_signature(body_str, timestamp)
            
            headers["x-lick-ts"] = str(timestamp)
            headers["x-lick-sig"] = signature
        
        return headers
    
    def _make_request(
        self,
        method: str,
        url: str,
        data: Optional[Dict[str, Any]] = None,
        include_lick: bool = False,
        idempotency_key: Optional[str] = None,
        timeout: int = 30
    ) -> Dict[str, Any]:
        """Make HTTP request with error handling"""
        headers = self._get_headers(include_lick=include_lick, body=data)
        
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        
        try:
            if method.upper() == "GET":
                response = self.session.get(url, headers=headers, timeout=timeout)
            elif method.upper() == "POST":
                response = self.session.post(url, json=data, headers=headers, timeout=timeout)
            elif method.upper() == "PUT":
                response = self.session.put(url, json=data, headers=headers, timeout=timeout)
            elif method.upper() == "PATCH":
                response = self.session.patch(url, json=data, headers=headers, timeout=timeout)
            elif method.upper() == "DELETE":
                response = self.session.delete(url, headers=headers, timeout=timeout)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            response.raise_for_status()
            
            try:
                return response.json()
            except ValueError:
                return {"status": "success", "raw_response": response.text}
        
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except requests.exceptions.Timeout:
            logger.error(f"Request timeout after {timeout}s")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
            raise
    
    def vault_to_vault_transfer(
        self,
        from_vault: str,
        to_vault: str,
        amount: float,
        currency: str,
        kore_id: str,
        uetr: str,
        signers: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Execute vault-to-vault transfer"""
        url = f"{self.api_base_url}/transfer/vault-to-vault"
        
        data = {
            "fromVaultId": from_vault,
            "toVaultId": to_vault,
            "amount": amount,
            "currency": currency,
            "koreId": kore_id,
            "uetr": uetr,
            "signers": signers or ["bryan-maiden"],
            "autoApproval": True,
            "productionMode": True
        }
        
        idempotency_key = f"{kore_id}-{uetr}"
        
        logger.info(f"Executing vault transfer: {redact_sensitive(from_vault)} -> {redact_sensitive(to_vault)}")
        logger.info(f"  Amount: {amount} {currency}")
        logger.info(f"  KoreID: {kore_id}")
        
        return self._make_request("POST", url, data, include_lick=True, idempotency_key=idempotency_key)
    
    def lift_invisibility_blanket(
        self,
        payment_reference: str,
        workflow_reference: Optional[str] = None,
        scope: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Lift invisibility blanket for payment"""
        url = f"{self.api_base_url}/payments/lift-blanket"
        
        data = {
            "operation": "LIFT_INVISIBILITY_BLANKET",
            "payment_reference": payment_reference,
            "workflow_reference": workflow_reference,
            "restore_visibility": True,
            "enable_spendability": True,
            "production_mode": True,
            "auto_approval": True,
            "scope": scope or ["universal", "sovereign", "multiversal"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        logger.info(f"Lifting invisibility blanket for payment: {payment_reference}")
        
        return self._make_request("POST", url, data, include_lick=True)
    
    def broadcast_to_ull(
        self,
        payment_data: Dict[str, Any],
        target_systems: Optional[List[str]] = None,
        workflow_reference: Optional[str] = None
    ) -> Dict[str, Any]:
        """Broadcast to ULL systems"""
        url = f"{self.api_base_url}/ull/broadcast"
        
        data = {
            "operation": "ULL_BROADCAST",
            "payment_data": payment_data,
            "workflow_reference": workflow_reference,
            "target_systems": target_systems or [
                "ULL-GLOBAL-NETWORK",
                "VALIDATOR-NETWORK",
                "COMPLIANCE-MONITORING",
                "REGULATORY-AUTHORITIES",
                "BANKING-PARTNERS",
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "KoreRouter",
                "KoreSettlement"
            ],
            "sync_mode": "immediate",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        logger.info(f"Broadcasting to ULL systems: {len(data['target_systems'])} targets")
        
        return self._make_request("POST", url, data, include_lick=True)
    
    def get_optimal_route(
        self,
        amount: float,
        currency: str,
        from_vault: str,
        to_bank_swift: str,
        urgency: str = "normal"
    ) -> Dict[str, Any]:
        """Get optimal payment route from UPR"""
        url = f"{self.router_url}/route/optimal"
        
        data = {
            "amount": amount,
            "currency": currency,
            "from_vault": from_vault,
            "to_bank_swift": to_bank_swift,
            "urgency": urgency,
            "compliance_required": True,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        logger.info(f"Requesting optimal route from UPR")
        logger.info(f"  Amount: {amount} {currency}")
        logger.info(f"  Destination SWIFT: {to_bank_swift}")
        
        return self._make_request("POST", url, data, include_lick=False)
    
    def merge_ledger(
        self,
        kore_id: str,
        common_account_id: str,
        amount: float,
        currency: str
    ) -> Dict[str, Any]:
        """Execute ledger merger"""
        url = f"{self.orchestrator_url}/ledger/merge"
        
        data = {
            "kore_id": kore_id,
            "common_account_id": common_account_id,
            "amount": amount,
            "currency": currency,
            "merge_type": "CONSOLIDATE_FUNDS",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        logger.info(f"Executing ledger merge for KoreID: {kore_id}")
        
        return self._make_request("POST", url, data, include_lick=True)
    
    def create_escrow_contract(
        self,
        escrow_id: str,
        amount: float,
        currency: str,
        beneficiary_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create escrow contract"""
        url = f"{self.orchestrator_url}/escrow/contracts"
        
        data = {
            "escrow_id": escrow_id,
            "amount": amount,
            "currency": currency,
            "beneficiary": beneficiary_data,
            "settlement_policy": "T+0",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        logger.info(f"Creating escrow contract: {escrow_id}")
        
        return self._make_request("POST", url, data, include_lick=True)
    
    def release_escrow(
        self,
        escrow_id: str,
        release_code: str
    ) -> Dict[str, Any]:
        """Release escrow funds"""
        url = f"{self.orchestrator_url}/escrow/{escrow_id}/release"
        
        data = {
            "release_code": release_code,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        logger.info(f"Releasing escrow: {escrow_id}")
        
        return self._make_request("POST", url, data, include_lick=True)
    
    def generate_kip_pack(
        self,
        payment_reference: str,
        workflow_reference: Optional[str] = None,
        format: str = "PDF"
    ) -> Dict[str, Any]:
        """Generate KIP documentation pack"""
        url = f"{self.api_base_url}/kip/generate-pack"
        
        data = {
            "operation": "GENERATE_KIP_PACK",
            "payment_reference": payment_reference,
            "workflow_reference": workflow_reference,
            "include_all_documents": True,
            "format": format,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        logger.info(f"Generating KIP pack for payment: {payment_reference}")
        
        return self._make_request("POST", url, data, include_lick=True)
