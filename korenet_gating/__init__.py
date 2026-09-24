"""
KoreNet Gating Module
Provides gate authorization, mode enforcement, and fail-closed security for Genesis orchestration.
"""

from .gate_client import GateClient, GateDecision, GateAck, GateContext
from .mode_enforcer import ModeEnforcer, GenesisMode, KrptMode, LickMode, ExecutionResult
from .intent_hasher import IntentHasher
from .key_vault_provider import KeyVaultLickKeyProvider
from .orchestrator_integration import GatedOrchestrator, GatedOrchestratorConfig, create_gated_orchestrator, is_execution_allowed
from .action_types import ActionType, Tier, Decision, DESTRUCTIVE_ACTIONS, KRPT_FIREABLE_ACTIONS

__all__ = [
    'GateClient',
    'GateDecision', 
    'GateAck',
    'GateContext',
    'ModeEnforcer',
    'GenesisMode',
    'KrptMode',
    'LickMode',
    'ExecutionResult',
    'IntentHasher',
    'KeyVaultLickKeyProvider',
    'GatedOrchestrator',
    'GatedOrchestratorConfig',
    'create_gated_orchestrator',
    'is_execution_allowed',
    'ActionType',
    'Tier',
    'Decision',
    'DESTRUCTIVE_ACTIONS',
    'KRPT_FIREABLE_ACTIONS'
]

__version__ = '1.0.0'
