"""
Gate Client for KoreNet Gating
Provides client for Sentinel Gate API authorization and acknowledgment.
"""

import logging
import os
import requests
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional

from .intent_hasher import IntentHasher
from .action_types import (
    HEADER_DECISION_TOKEN,
    HEADER_ACK_TOKEN,
    HEADER_INTENT_HASH,
    HEADER_CALLER_SERVICE,
)

logger = logging.getLogger("KoreNet.GateClient")


@dataclass
class GateContext:
    """Context for gate authorization request"""
    run_id: Optional[str] = None
    kore_id: Optional[str] = None
    uetr: Optional[str] = None
    amount: Optional[float] = None
    currency: Optional[str] = None
    service: str = "python-orchestrator"


@dataclass
class GateDecision:
    """Response from gate authorization"""
    decision: str  # ALLOW, DENY, REQUIRE_ACK
    tier: str  # A, B, C, D
    decision_token: str
    expires_at: datetime
    reason: str
    action_id: str
    
    @property
    def is_allowed(self) -> bool:
        return self.decision == "ALLOW"
    
    @property
    def requires_ack(self) -> bool:
        return self.decision == "REQUIRE_ACK"
    
    @property
    def is_denied(self) -> bool:
        return self.decision == "DENY"


@dataclass
class GateAck:
    """Response from gate acknowledgment"""
    decision: str  # ALLOW, DENY
    ack_token: str
    expires_at: datetime
    audit_ref: str
    
    @property
    def is_allowed(self) -> bool:
        return self.decision == "ALLOW"


class GateClient:
    """
    Client for Sentinel Gate API.
    Provides authorization and acknowledgment for gated actions.
    """

    def __init__(
        self,
        gate_url: Optional[str] = None,
        timeout: int = 10,
        caller_service: str = "python-orchestrator"
    ):
        """
        Initialize Gate Client.
        
        Args:
            gate_url: Base URL for Sentinel Gate API (default from env)
            timeout: Request timeout in seconds
            caller_service: Name of calling service for audit
        """
        self.gate_url = gate_url or os.getenv(
            "SENTINEL_GATE_URL",
            "https://sentinel.korenet.cloud"
        )
        self.timeout = int(os.getenv("SENTINEL_GATE_TIMEOUT", str(timeout)))
        self.caller_service = caller_service
        self._session = requests.Session()
        
        logger.info(f"GateClient initialized with URL: {self.gate_url}")

    def authorize(
        self,
        action_type: str,
        payload: Dict[str, Any],
        context: Optional[GateContext] = None,
        tier_hint: Optional[str] = None
    ) -> GateDecision:
        """
        Request authorization for an action from Sentinel Gate.
        
        Args:
            action_type: Type of action (from ActionType enum)
            payload: Action payload to hash for intent verification
            context: Optional context for tier determination
            tier_hint: Optional tier hint (A, B, C, D, AUTO)
            
        Returns:
            GateDecision with authorization result
            
        Raises:
            GateAuthorizationError: If authorization request fails
        """
        # Generate intent hash from payload
        intent_hash = IntentHasher.hash_payload(payload)
        
        # Build request
        request_body = {
            "actionType": action_type,
            "intentHash": intent_hash,
            "tierHint": tier_hint or "AUTO",
            "context": {
                "runId": context.run_id if context else None,
                "koreId": context.kore_id if context else None,
                "uetr": context.uetr if context else None,
                "amount": context.amount if context else None,
                "currency": context.currency if context else None,
                "service": context.service if context else self.caller_service,
            }
        }
        
        try:
            response = self._session.post(
                f"{self.gate_url}/api/gate/authorize",
                json=request_body,
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code != 200:
                logger.error(f"Gate authorization failed: {response.status_code} - {response.text}")
                raise GateAuthorizationError(
                    f"Gate authorization failed with status {response.status_code}: {response.text}"
                )
            
            data = response.json()
            
            decision = GateDecision(
                decision=data["decision"],
                tier=data["tier"],
                decision_token=data["decisionToken"],
                expires_at=datetime.fromisoformat(data["expiresAt"].replace("Z", "+00:00")),
                reason=data["reason"],
                action_id=data["actionId"]
            )
            
            logger.info(
                f"Gate authorization for {action_type}: {decision.decision} "
                f"(Tier {decision.tier}, ActionId: {decision.action_id})"
            )
            
            return decision
            
        except requests.RequestException as e:
            logger.error(f"Gate authorization request failed: {e}")
            raise GateAuthorizationError(f"Gate authorization request failed: {e}")

    def acknowledge(
        self,
        action_id: str,
        decision_token: str,
        human_approver: str,
        ack_method: str = "MANUAL_UI",
        ack_signature: Optional[str] = None
    ) -> GateAck:
        """
        Acknowledge a Tier A action requiring human approval.
        
        Args:
            action_id: Action ID from authorization response
            decision_token: Decision token from authorization response
            human_approver: Name of human approver
            ack_method: Acknowledgment method (MANUAL_UI, CLI, SIGNATURE)
            ack_signature: Optional LICK signature for SIGNATURE method
            
        Returns:
            GateAck with acknowledgment result
            
        Raises:
            GateAckError: If acknowledgment request fails
        """
        request_body = {
            "actionId": action_id,
            "decisionToken": decision_token,
            "humanApprover": human_approver,
            "humanAckMethod": ack_method,
            "humanAckSignature": ack_signature
        }
        
        try:
            response = self._session.post(
                f"{self.gate_url}/api/gate/ack",
                json=request_body,
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code != 200:
                logger.error(f"Gate ACK failed: {response.status_code} - {response.text}")
                raise GateAckError(
                    f"Gate ACK failed with status {response.status_code}: {response.text}"
                )
            
            data = response.json()
            
            ack = GateAck(
                decision=data["decision"],
                ack_token=data["ackToken"],
                expires_at=datetime.fromisoformat(data["expiresAt"].replace("Z", "+00:00")),
                audit_ref=data["auditRef"]
            )
            
            logger.info(
                f"Gate ACK for {action_id}: {ack.decision} "
                f"(AuditRef: {ack.audit_ref})"
            )
            
            return ack
            
        except requests.RequestException as e:
            logger.error(f"Gate ACK request failed: {e}")
            raise GateAckError(f"Gate ACK request failed: {e}")

    def get_status(self, action_id: str) -> Dict[str, Any]:
        """
        Get status of a gate decision.
        
        Args:
            action_id: Action ID to check
            
        Returns:
            Status dictionary with decision and ACK information
        """
        try:
            response = self._session.get(
                f"{self.gate_url}/api/gate/status/{action_id}",
                timeout=self.timeout
            )
            
            if response.status_code == 404:
                return {"error": "Action not found", "actionId": action_id}
            
            if response.status_code != 200:
                logger.error(f"Gate status check failed: {response.status_code}")
                return {"error": f"Status check failed: {response.status_code}"}
            
            return response.json()
            
        except requests.RequestException as e:
            logger.error(f"Gate status request failed: {e}")
            return {"error": str(e)}

    def get_gate_headers(
        self,
        decision: GateDecision,
        ack: Optional[GateAck] = None,
        payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, str]:
        """
        Get HTTP headers for downstream requests with gate tokens.
        
        Args:
            decision: Gate decision with decision token
            ack: Optional gate ACK with ACK token
            payload: Optional payload for intent hash header
            
        Returns:
            Dictionary of headers to include in downstream requests
        """
        headers = {
            HEADER_DECISION_TOKEN: decision.decision_token,
            HEADER_CALLER_SERVICE: self.caller_service,
        }
        
        if ack:
            headers[HEADER_ACK_TOKEN] = ack.ack_token
        
        if payload:
            headers[HEADER_INTENT_HASH] = IntentHasher.hash_payload(payload)
        
        return headers


class GateAuthorizationError(Exception):
    """Raised when gate authorization fails"""
    pass


class GateAckError(Exception):
    """Raised when gate acknowledgment fails"""
    pass


class GateWaitingForAck(Exception):
    """Raised when action requires human ACK and is waiting"""
    def __init__(self, action_id: str, decision: GateDecision):
        self.action_id = action_id
        self.decision = decision
        super().__init__(f"Action {action_id} requires human ACK (Tier {decision.tier})")
