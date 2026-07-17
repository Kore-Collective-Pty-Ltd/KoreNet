"""
Orchestrator Integration for KoreNet Gating
Provides integration layer for Python orchestrators to use gating enforcement.
"""

import logging
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, TypeVar

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from .mode_enforcer import ModeEnforcer, GenesisMode, KrptMode, LickMode, ExecutionResult
from .gate_client import GateClient, GateContext
from .key_vault_provider import KeyVaultLickKeyProvider
from .action_types import ActionType, DESTRUCTIVE_ACTIONS, KRPT_FIREABLE_ACTIONS

logger = logging.getLogger("KoreNet.OrchestratorIntegration")

T = TypeVar('T')


@dataclass
class GatedOrchestratorConfig:
    """Configuration for gated orchestrator"""
    genesis_mode: GenesisMode = GenesisMode.VALIDATE_ONLY
    krpt_mode: KrptMode = KrptMode.LISTEN_ONLY
    lick_mode: LickMode = LickMode.VALIDATION_ONLY
    gate_required: bool = True
    human_ack_required: bool = True
    required_approver: str = "Bryan Maiden"
    ack_channel: str = "MANUAL_UI"
    sentinel_gate_url: str = "https://sentinel.korenet.cloud"
    sentinel_gate_timeout: int = 10
    keyvault_required: bool = True
    dev_allow_local_keys: bool = False
    fail_closed: bool = True
    audit_level: str = "INFO"
    audit_path: str = "/audit/genesis/"
    proof_pack_path: str = "/audit/proofpacks/"

    @classmethod
    def from_environment(cls) -> 'GatedOrchestratorConfig':
        """Create config from environment variables"""
        return cls(
            genesis_mode=GenesisMode(os.getenv("GENESIS_MODE", "VALIDATE_ONLY")),
            krpt_mode=KrptMode(os.getenv("KRPT_MODE", "LISTEN_ONLY")),
            lick_mode=LickMode(os.getenv("LICK_MODE", "VALIDATION_ONLY")),
            gate_required=os.getenv("SENTINEL_GATE_REQUIRED", "true").lower() == "true",
            human_ack_required=os.getenv("HUMAN_ACK_REQUIRED", "true").lower() == "true",
            required_approver=os.getenv("REQUIRED_HUMAN_APPROVER", "Bryan Maiden"),
            ack_channel=os.getenv("HUMAN_ACK_CHANNEL", "MANUAL_UI"),
            sentinel_gate_url=os.getenv("SENTINEL_GATE_URL", "https://sentinel.korenet.cloud"),
            sentinel_gate_timeout=int(os.getenv("SENTINEL_GATE_TIMEOUT", "10")),
            keyvault_required=os.getenv("KEYVAULT_REQUIRED_FOR_EXEC", "true").lower() == "true",
            dev_allow_local_keys=os.getenv("DEV_ALLOW_LOCAL_KEYS", "false").lower() == "true",
            fail_closed=os.getenv("FAIL_CLOSED_ON_KEYVAULT_ERROR", "true").lower() == "true",
            audit_level=os.getenv("AUDIT_LEVEL", "INFO"),
            audit_path=os.getenv("AUDIT_PATH", "/audit/genesis/"),
            proof_pack_path=os.getenv("PROOF_PACK_PATH", "/audit/proofpacks/"),
        )


class GatedOrchestrator:
    """
    Wrapper for orchestrators that enforces gating on all execution actions.
    
    Usage:
        gated = GatedOrchestrator()
        
        # Execute a gated action
        result = gated.execute(
            action_type="POST_LEDGER",
            payload={"amount": 1000, "currency": "USD"},
            action_fn=lambda: do_post_ledger()
        )
        
        if result.waiting_for_ack:
            # Handle human ACK requirement
            print(f"Waiting for ACK: {result.action_id}")
    """

    def __init__(self, config: Optional[GatedOrchestratorConfig] = None):
        """
        Initialize gated orchestrator.
        
        Args:
            config: Optional configuration (default from environment)
        """
        self.config = config or GatedOrchestratorConfig.from_environment()
        
        # Set environment variables for child components
        os.environ["GENESIS_MODE"] = self.config.genesis_mode.value
        os.environ["KRPT_MODE"] = self.config.krpt_mode.value
        os.environ["LICK_MODE"] = self.config.lick_mode.value
        os.environ["SENTINEL_GATE_REQUIRED"] = str(self.config.gate_required).lower()
        os.environ["HUMAN_ACK_REQUIRED"] = str(self.config.human_ack_required).lower()
        os.environ["REQUIRED_HUMAN_APPROVER"] = self.config.required_approver
        os.environ["HUMAN_ACK_CHANNEL"] = self.config.ack_channel
        os.environ["SENTINEL_GATE_URL"] = self.config.sentinel_gate_url
        os.environ["SENTINEL_GATE_TIMEOUT"] = str(self.config.sentinel_gate_timeout)
        os.environ["KEYVAULT_REQUIRED_FOR_EXEC"] = str(self.config.keyvault_required).lower()
        os.environ["DEV_ALLOW_LOCAL_KEYS"] = str(self.config.dev_allow_local_keys).lower()
        os.environ["FAIL_CLOSED_ON_KEYVAULT_ERROR"] = str(self.config.fail_closed).lower()
        
        # Initialize components
        self.gate_client = GateClient(
            gate_url=self.config.sentinel_gate_url,
            timeout=self.config.sentinel_gate_timeout
        )
        self.key_provider = KeyVaultLickKeyProvider()
        self.mode_enforcer = ModeEnforcer(
            gate_client=self.gate_client,
            key_provider=self.key_provider
        )
        
        # Audit trail
        self._audit_log: List[Dict[str, Any]] = []
        
        logger.info(
            f"GatedOrchestrator initialized: "
            f"GENESIS_MODE={self.config.genesis_mode.value}, "
            f"KRPT_MODE={self.config.krpt_mode.value}, "
            f"LICK_MODE={self.config.lick_mode.value}"
        )

    @property
    def execution_enabled(self) -> bool:
        """Check if execution is enabled"""
        return self.mode_enforcer.execution_enabled

    def execute(
        self,
        action_type: str,
        payload: Dict[str, Any],
        action_fn: Callable[[], T],
        run_id: Optional[str] = None,
        kore_id: Optional[str] = None,
        uetr: Optional[str] = None,
        amount: Optional[float] = None,
        currency: Optional[str] = None,
        tier_hint: Optional[str] = None
    ) -> ExecutionResult:
        """
        Execute a gated action.
        
        This is the ONLY way to execute state-changing actions in a gated orchestrator.
        
        Args:
            action_type: Type of action (from ActionType enum)
            payload: Action payload for intent hashing
            action_fn: Function to execute if authorized
            run_id: Optional run ID for context
            kore_id: Optional KoreID for context
            uetr: Optional UETR for context
            amount: Optional amount for tier determination
            currency: Optional currency for tier determination
            tier_hint: Optional tier hint
            
        Returns:
            ExecutionResult with outcome
        """
        context = GateContext(
            run_id=run_id,
            kore_id=kore_id,
            uetr=uetr,
            amount=amount,
            currency=currency,
            service="python-orchestrator"
        )
        
        result = self.mode_enforcer.execute_action(
            action_type=action_type,
            payload=payload,
            action_fn=action_fn,
            context=context,
            tier_hint=tier_hint
        )
        
        # Log to audit trail
        self._log_audit(action_type, payload, result)
        
        return result

    def acknowledge(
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
            approver: Human approver name
            ack_method: ACK method
            signature: Optional LICK signature
            
        Returns:
            ExecutionResult with ACK outcome
        """
        result = self.mode_enforcer.acknowledge_action(
            action_id=action_id,
            approver=approver or self.config.required_approver,
            ack_method=ack_method or self.config.ack_channel,
            signature=signature
        )
        
        # Log to audit trail
        self._log_audit("ACK", {"action_id": action_id, "approver": approver}, result)
        
        return result

    def get_pending_acks(self) -> Dict[str, Any]:
        """Get all pending ACKs"""
        return self.mode_enforcer.get_pending_acks()

    def emit_krpt_event(self, event_type: str, payload: Dict[str, Any]) -> bool:
        """Emit a KRPT event (always allowed)"""
        return self.mode_enforcer.emit_krpt_event(event_type, payload)

    def get_gate_headers(self, action_id: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        """Get HTTP headers for downstream requests"""
        return self.mode_enforcer.get_gate_headers(action_id, payload)

    def _log_audit(self, action_type: str, payload: Dict[str, Any], result: ExecutionResult):
        """Log action to audit trail"""
        audit_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action_type": action_type,
            "action_id": result.action_id,
            "success": result.success,
            "suppressed_by_policy": result.suppressed_by_policy,
            "waiting_for_ack": result.waiting_for_ack,
            "error": result.error,
            "genesis_mode": self.config.genesis_mode.value,
            "krpt_mode": self.config.krpt_mode.value,
            "lick_mode": self.config.lick_mode.value,
        }
        
        if result.decision:
            audit_entry["tier"] = result.decision.tier
            audit_entry["decision"] = result.decision.decision
        
        self._audit_log.append(audit_entry)
        
        if self.config.audit_level == "DEBUG":
            logger.debug(f"Audit: {audit_entry}")

    def get_audit_log(self) -> List[Dict[str, Any]]:
        """Get audit log"""
        return self._audit_log.copy()

    def get_status(self) -> Dict[str, Any]:
        """Get orchestrator status"""
        return {
            "execution_enabled": self.execution_enabled,
            "genesis_mode": self.config.genesis_mode.value,
            "krpt_mode": self.config.krpt_mode.value,
            "lick_mode": self.config.lick_mode.value,
            "gate_required": self.config.gate_required,
            "human_ack_required": self.config.human_ack_required,
            "keyvault_available": self.key_provider.is_key_available,
            "pending_acks": len(self.get_pending_acks()),
            "audit_entries": len(self._audit_log),
        }


def create_gated_orchestrator() -> GatedOrchestrator:
    """
    Factory function to create a gated orchestrator from environment.
    
    Returns:
        Configured GatedOrchestrator instance
    """
    return GatedOrchestrator(GatedOrchestratorConfig.from_environment())


# Convenience function for quick gating check
def is_execution_allowed() -> bool:
    """
    Quick check if execution is allowed based on environment.
    
    Returns:
        True if execution is allowed, False otherwise
    """
    genesis_mode = os.getenv("GENESIS_MODE", "VALIDATE_ONLY")
    
    if genesis_mode in ("DRY_RUN", "VALIDATE_ONLY"):
        return False
    
    # Check Key Vault availability
    fail_closed = os.getenv("FAIL_CLOSED_ON_KEYVAULT_ERROR", "true").lower() == "true"
    if fail_closed:
        provider = KeyVaultLickKeyProvider()
        return provider.execution_enabled
    
    return True
