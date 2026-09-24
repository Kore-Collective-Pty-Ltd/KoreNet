"""
Mode Enforcer for KoreNet Gating
Enforces GENESIS_MODE, KRPT_MODE, and LICK_MODE across all execution paths.
"""

import logging
import os
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, Optional, TypeVar

from .action_types import (
    DESTRUCTIVE_ACTIONS,
    KRPT_FIREABLE_ACTIONS,
    ActionType,
)
from .gate_client import (
    GateClient,
    GateContext,
    GateDecision,
    GateAck,
    GateAuthorizationError,
    GateWaitingForAck,
)
from .key_vault_provider import KeyVaultLickKeyProvider

logger = logging.getLogger("KoreNet.ModeEnforcer")

T = TypeVar('T')


class GenesisMode(str, Enum):
    """Genesis execution mode"""
    EXECUTE_WITH_HUMAN_GATE = "EXECUTE_WITH_HUMAN_GATE"
    VALIDATE_ONLY = "VALIDATE_ONLY"
    DRY_RUN = "DRY_RUN"


class KrptMode(str, Enum):
    """KRPT operational mode"""
    LISTEN_ONLY = "LISTEN_ONLY"
    ARMED = "ARMED"


class LickMode(str, Enum):
    """LICK operational mode"""
    VALIDATION_ONLY = "VALIDATION_ONLY"
    FULL = "FULL"


@dataclass
class ExecutionResult:
    """Result of gated execution"""
    success: bool
    action_id: Optional[str] = None
    decision: Optional[GateDecision] = None
    ack: Optional[GateAck] = None
    result: Any = None
    error: Optional[str] = None
    suppressed_by_policy: bool = False
    waiting_for_ack: bool = False


class ModeEnforcer:
    """
    Enforces execution modes and gate authorization for all actions.
    
    This is the central dispatcher that ALL execution actions must pass through.
    It enforces:
    - GENESIS_MODE: Controls whether actions execute or only validate
    - KRPT_MODE: Controls whether KRPT can fire autonomously
    - LICK_MODE: Controls whether destructive actions are allowed
    - Gate authorization: All actions must be authorized by Sentinel
    - Fail-closed: If Key Vault is unavailable, execution is blocked
    """

    def __init__(
        self,
        gate_client: Optional[GateClient] = None,
        key_provider: Optional[KeyVaultLickKeyProvider] = None
    ):
        """
        Initialize Mode Enforcer.
        
        Args:
            gate_client: Gate client for Sentinel authorization
            key_provider: Key Vault provider for LICK keys
        """
        # Read modes from environment
        self.genesis_mode = GenesisMode(
            os.getenv("GENESIS_MODE", "VALIDATE_ONLY")
        )
        self.krpt_mode = KrptMode(
            os.getenv("KRPT_MODE", "LISTEN_ONLY")
        )
        self.lick_mode = LickMode(
            os.getenv("LICK_MODE", "VALIDATION_ONLY")
        )
        
        # Gate configuration
        self.gate_required = os.getenv("SENTINEL_GATE_REQUIRED", "true").lower() == "true"
        self.human_ack_required = os.getenv("HUMAN_ACK_REQUIRED", "true").lower() == "true"
        self.required_approver = os.getenv("REQUIRED_HUMAN_APPROVER", "Bryan Maiden")
        self.ack_channel = os.getenv("HUMAN_ACK_CHANNEL", "MANUAL_UI")
        
        # Initialize clients
        self.gate_client = gate_client or GateClient()
        self.key_provider = key_provider or KeyVaultLickKeyProvider()
        
        # Execution state
        self._execution_disabled = False
        self._pending_acks: Dict[str, GateDecision] = {}
        
        # Check Key Vault availability and set execution state
        self._check_key_vault_availability()
        
        logger.info(
            f"ModeEnforcer initialized: "
            f"GENESIS_MODE={self.genesis_mode.value}, "
            f"KRPT_MODE={self.krpt_mode.value}, "
            f"LICK_MODE={self.lick_mode.value}, "
            f"GATE_REQUIRED={self.gate_required}, "
            f"EXECUTION_DISABLED={self._execution_disabled}"
        )

    def _check_key_vault_availability(self):
        """Check Key Vault availability and set execution state"""
        if self.genesis_mode == GenesisMode.EXECUTE_WITH_HUMAN_GATE:
            if not self.key_provider.execution_enabled:
                logger.critical(
                    "EXECUTION DISABLED: Key Vault LICK key retrieval failed. "
                    "All execution actions will be blocked."
                )
                self._execution_disabled = True

    @property
    def execution_enabled(self) -> bool:
        """Check if execution is enabled"""
        return not self._execution_disabled

    def execute_action(
        self,
        action_type: str,
        payload: Dict[str, Any],
        action_fn: Callable[[], T],
        context: Optional[GateContext] = None,
        tier_hint: Optional[str] = None
    ) -> ExecutionResult:
        """
        Execute an action with full gate authorization and mode enforcement.
        
        This is the ONLY way to execute state-changing actions.
        All execution paths MUST go through this method.
        
        Args:
            action_type: Type of action (from ActionType enum)
            payload: Action payload for intent hashing
            action_fn: Function to execute if authorized
            context: Optional context for tier determination
            tier_hint: Optional tier hint
            
        Returns:
            ExecutionResult with outcome
        """
        logger.info(f"execute_action called for {action_type}")
        
        # Check if execution is disabled (Key Vault failure)
        if self._execution_disabled:
            logger.error(f"Execution blocked for {action_type}: EXECUTION_DISABLED")
            return ExecutionResult(
                success=False,
                error="Execution disabled due to Key Vault failure (fail-closed)"
            )
        
        # Check GENESIS_MODE
        if self.genesis_mode == GenesisMode.DRY_RUN:
            logger.info(f"DRY_RUN mode: {action_type} would execute but is skipped")
            return ExecutionResult(
                success=True,
                suppressed_by_policy=True,
                error="Action skipped (DRY_RUN mode)"
            )
        
        if self.genesis_mode == GenesisMode.VALIDATE_ONLY:
            logger.info(f"VALIDATE_ONLY mode: {action_type} validated but not executed")
            return ExecutionResult(
                success=True,
                suppressed_by_policy=True,
                error="Action validated only (VALIDATE_ONLY mode)"
            )
        
        # Check KRPT_MODE for KRPT-fireable actions
        if action_type in KRPT_FIREABLE_ACTIONS:
            if self.krpt_mode == KrptMode.LISTEN_ONLY:
                logger.info(f"KRPT LISTEN_ONLY: {action_type} suppressed")
                return ExecutionResult(
                    success=True,
                    suppressed_by_policy=True,
                    error="KRPT action suppressed (LISTEN_ONLY mode)"
                )
        
        # Check LICK_MODE for destructive actions
        if action_type in DESTRUCTIVE_ACTIONS:
            if self.lick_mode == LickMode.VALIDATION_ONLY:
                logger.error(f"LICK VALIDATION_ONLY: {action_type} blocked (destructive)")
                return ExecutionResult(
                    success=False,
                    error=f"Destructive action {action_type} blocked (LICK_MODE=VALIDATION_ONLY)"
                )
            
            # For FULL mode, verify Key Vault key is available
            key_result = self.key_provider.get_lick_key(for_execution=True)
            if not key_result.success:
                logger.error(f"LICK key unavailable for destructive action {action_type}")
                return ExecutionResult(
                    success=False,
                    error=f"LICK key unavailable for destructive action: {key_result.error}"
                )
        
        # Request gate authorization
        if self.gate_required:
            try:
                decision = self.gate_client.authorize(
                    action_type=action_type,
                    payload=payload,
                    context=context,
                    tier_hint=tier_hint
                )
            except GateAuthorizationError as e:
                logger.error(f"Gate authorization failed for {action_type}: {e}")
                return ExecutionResult(
                    success=False,
                    error=f"Gate authorization failed: {e}"
                )
            
            # Handle decision
            if decision.is_denied:
                logger.warning(f"Gate DENIED for {action_type}: {decision.reason}")
                return ExecutionResult(
                    success=False,
                    action_id=decision.action_id,
                    decision=decision,
                    error=f"Gate denied: {decision.reason}"
                )
            
            if decision.requires_ack:
                logger.info(
                    f"Gate REQUIRE_ACK for {action_type} (Tier {decision.tier}). "
                    f"ActionId: {decision.action_id}"
                )
                self._pending_acks[decision.action_id] = decision
                
                # Check if we should wait for ACK or return immediately
                if self.human_ack_required:
                    return ExecutionResult(
                        success=False,
                        action_id=decision.action_id,
                        decision=decision,
                        waiting_for_ack=True,
                        error=f"Tier {decision.tier} action requires human ACK"
                    )
            
            # Decision is ALLOW - proceed with execution
            logger.info(f"Gate ALLOW for {action_type}: executing")
        else:
            decision = None
        
        # Execute the action
        try:
            result = action_fn()
            logger.info(f"Action {action_type} executed successfully")
            return ExecutionResult(
                success=True,
                action_id=decision.action_id if decision else None,
                decision=decision,
                result=result
            )
        except Exception as e:
            logger.error(f"Action {action_type} execution failed: {e}")
            return ExecutionResult(
                success=False,
                action_id=decision.action_id if decision else None,
                decision=decision,
                error=str(e)
            )

    def acknowledge_action(
        self,
        action_id: str,
        approver: Optional[str] = None,
        ack_method: Optional[str] = None,
        signature: Optional[str] = None
    ) -> ExecutionResult:
        """
        Acknowledge a pending Tier A action.
        
        Args:
            action_id: Action ID to acknowledge
            approver: Human approver name (default from env)
            ack_method: ACK method (default from env)
            signature: Optional LICK signature
            
        Returns:
            ExecutionResult with ACK outcome
        """
        if action_id not in self._pending_acks:
            return ExecutionResult(
                success=False,
                error=f"No pending ACK for action {action_id}"
            )
        
        decision = self._pending_acks[action_id]
        
        try:
            ack = self.gate_client.acknowledge(
                action_id=action_id,
                decision_token=decision.decision_token,
                human_approver=approver or self.required_approver,
                ack_method=ack_method or self.ack_channel,
                ack_signature=signature
            )
            
            if ack.is_allowed:
                del self._pending_acks[action_id]
                return ExecutionResult(
                    success=True,
                    action_id=action_id,
                    decision=decision,
                    ack=ack
                )
            else:
                return ExecutionResult(
                    success=False,
                    action_id=action_id,
                    decision=decision,
                    error="ACK denied"
                )
                
        except Exception as e:
            logger.error(f"ACK failed for {action_id}: {e}")
            return ExecutionResult(
                success=False,
                action_id=action_id,
                decision=decision,
                error=str(e)
            )

    def get_pending_acks(self) -> Dict[str, GateDecision]:
        """Get all pending ACKs"""
        return self._pending_acks.copy()

    def emit_krpt_event(
        self,
        event_type: str,
        payload: Dict[str, Any]
    ) -> bool:
        """
        Emit a KRPT event (always allowed in LISTEN_ONLY mode).
        
        Args:
            event_type: Type of KRPT event
            payload: Event payload
            
        Returns:
            True if event was emitted
        """
        # KRPT events can always be emitted (logging/observability)
        # Only KRPT_FIRE actions are blocked in LISTEN_ONLY mode
        logger.info(f"KRPT event emitted: {event_type}")
        return True

    def get_gate_headers(
        self,
        action_id: str,
        payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, str]:
        """
        Get HTTP headers for downstream requests with gate tokens.
        
        Args:
            action_id: Action ID to get headers for
            payload: Optional payload for intent hash
            
        Returns:
            Dictionary of headers
        """
        if action_id not in self._pending_acks:
            return {}
        
        decision = self._pending_acks[action_id]
        return self.gate_client.get_gate_headers(decision, payload=payload)
