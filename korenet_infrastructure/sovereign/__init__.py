"""KoreNet Sovereign Module — Production-grade treasury vaults, NCD registry, UETR tracking, ledger sync, broadcast engine, Africa orchestration pipeline, GBCC, Sentinel, Kors, Teams/Graph, PayShap, PASA, Agent Fleet."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

# Lazy (PEP 562) symbol -> submodule map. Importing this package no longer
# eagerly loads the entire sovereign platform; each symbol is resolved on first
# access. This keeps `from korenet_infrastructure.sovereign import X` working
# transparently while allowing lightweight consumers (e.g. a single payroll
# script) to import one submodule without pulling in every orchestrator.
_LAZY_IMPORTS: dict[str, str] = {
    "AccountUnityViewController": "account_unity_view_orchestrator",
    "AccountUnityViewOrchestrator": "account_unity_view_orchestrator",
    "AccountOrchestrator": "africa_orchestrator",
    "AfricaOrchestrationPipeline": "africa_orchestrator",
    "BankRequestSlipGenerator": "africa_orchestrator",
    "CelestialGenesisGlobalRelease": "africa_orchestrator",
    "GenesisPhase": "africa_orchestrator",
    "GlobalMergeSyncOrchestrator": "africa_orchestrator",
    "LocalPostEngine": "africa_orchestrator",
    "OmniVisionGodMode": "africa_orchestrator",
    "PostGenesisPhase": "africa_orchestrator",
    "PreGenesisPhase": "africa_orchestrator",
    "RemediationSweepEngine": "africa_orchestrator",
    "RepairEngine": "africa_orchestrator",
    "AgentFleetManager": "agent_fleet_bots",
    "BenjiiMasterOrchestrator": "benjii_master_orchestrator",
    "BenjiiSovereignReport": "benjii_master_orchestrator",
    "BenjiiTaskResult": "benjii_master_orchestrator",
    "benjii_sovereign_launch": "benjii_master_orchestrator",
    "get_benjii": "benjii_master_orchestrator",
    "SovereignBinderGenerator": "binder_generator",
    "BroadcastEngine": "broadcast_engine",
    "BroadcastMessage": "broadcast_engine",
    "CanadaTopology": "canada_topology",
    "ComprehensiveRealGenesisOrchestrator": "comprehensive_real_genesis_orchestrator",
    "GlobalCorridorMeshEngine": "corridor_mesh_engine",
    "CorridorToggleRailOrchestrator": "corridor_toggle_rail_orchestrator",
    "EcosystemProductionHardening": "ecosystem_production_hardening",
    "EventBusTwoWayIntegrationHub": "eventbus_two_way_integration",
    "FailGateEnforcer": "fail_gate_enforcer",
    "FTPProvisioningEngine": "ftp_provisioning",
    "FTPProvisioningSettings": "ftp_provisioning",
    "GBCCAutonomous": "gbcc_autonomous",
    "GBCCFullyArmedOrchestrator": "gbcc_fully_armed_orchestrator",
    "GlobalBankLedgerIntegration": "global_bank_ledger",
    "GlobalLedgerRepairRemediateOrchestrator": "global_ledger_repair_remediate_orchestrator",
    "GodModeAutonomousOrchestrator": "godmode_autonomous_orchestrator",
    "HydrationOrchestrator": "hydration_orchestrator",
    "InfinityOmegaOrchestrator": "infinity_omega_orchestrator",
    "InvestecNodeVaultSetupOrchestrator": "investec_node_vault_setup_orchestrator",
    "KorsAutonomous": "kors_autonomous",
    "KORSWatchdogSentinel": "kors_watchdog_sentinel",
    "LedgerFinalityOrchestrator": "ledger_finality_orchestrator",
    "GlobalLedgerSync": "ledger_sync",
    "LedgerEntry": "ledger_sync",
    "MasterOrchestratorProduction": "master_orchestrator_production",
    "MeshGlobalMeshOrchestrator": "mesh_global_mesh_orchestrator",
    "NCDInstrument": "ncd_registry",
    "NCDRegistry": "ncd_registry",
    "NostroOrchestrationOrchestrator": "nostro_orchestration_orchestrator",
    "PASARailsCrossing": "pasa_rails_crossing",
    "PayShapEngine": "payshap_endpoints",
    "ProductionActivationLauncher": "production_activation_launcher",
    "QuantumSovereignLauncher": "quantum_sovereign_launcher",
    "QuestActivationReport": "quest_engine",
    "QuestEngine": "quest_engine",
    "QuestPhaseResult": "quest_engine",
    "activate_quest": "quest_engine",
    "get_quest_engine": "quest_engine",
    "SABankTopologyDeployer": "sa_bank_topology",
    "SentinelAutonomous": "sentinel_autonomous",
    "AdmiralTogo": "sovereign_persona_fleet",
    "BryanFury": "sovereign_persona_fleet",
    "CaptainBenton": "sovereign_persona_fleet",
    "Hachiko": "sovereign_persona_fleet",
    "LordVader": "sovereign_persona_fleet",
    "PersonaActionResult": "sovereign_persona_fleet",
    "PersonaFleetStatus": "sovereign_persona_fleet",
    "SovereignPersonaFleet": "sovereign_persona_fleet",
    "get_admiral_togo": "sovereign_persona_fleet",
    "get_bryan_fury": "sovereign_persona_fleet",
    "get_captain_benton": "sovereign_persona_fleet",
    "get_hachiko": "sovereign_persona_fleet",
    "get_lord_vader": "sovereign_persona_fleet",
    "get_persona_fleet": "sovereign_persona_fleet",
    "SyncRailsUETRUVOrchestrator": "sync_rails_uetr_uv_orchestrator",
    "TeamsGraphIntegration": "teams_graph_integration",
    "TopologyValidationOrchestrator": "topology_validation_orchestrator",
    "GLOBAL_VALIDATION_SETTINGS": "topology_verification",
    "TopologyVerificationEngine": "topology_verification",
    "ValidationSettings": "topology_verification",
    "SovereignTreasuryVault": "treasury_vault",
    "TreasuryVaultManager": "treasury_vault",
    "UETRRecord": "uetr_tracker",
    "UETRTracker": "uetr_tracker",
    "ULLOrchestrator": "ull_orchestrator",
}


def __getattr__(name: str):
    submodule = _LAZY_IMPORTS.get(name)
    if submodule is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = importlib.import_module(f"{__name__}.{submodule}")
    value = getattr(module, name)
    globals()[name] = value  # cache for subsequent lookups
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY_IMPORTS))


if TYPE_CHECKING:  # pragma: no cover - import-time aids for type checkers only
    from korenet_infrastructure.sovereign.account_unity_view_orchestrator import (
        AccountUnityViewController,
        AccountUnityViewOrchestrator,
    )
    from korenet_infrastructure.sovereign.binder_generator import SovereignBinderGenerator
    from korenet_infrastructure.sovereign.ncd_registry import NCDInstrument, NCDRegistry
    from korenet_infrastructure.sovereign.treasury_vault import (
        SovereignTreasuryVault,
        TreasuryVaultManager,
    )

__all__ = [
    "SovereignTreasuryVault",
    "TreasuryVaultManager",
    "NCDRegistry",
    "NCDInstrument",
    "UETRTracker",
    "UETRRecord",
    "GlobalLedgerSync",
    "LedgerEntry",
    "BroadcastEngine",
    "BroadcastMessage",
    "SovereignBinderGenerator",
    "AfricaOrchestrationPipeline",
    "PreGenesisPhase",
    "GenesisPhase",
    "GlobalMergeSyncOrchestrator",
    "PostGenesisPhase",
    "OmniVisionGodMode",
    "CelestialGenesisGlobalRelease",
    "RepairEngine",
    "RemediationSweepEngine",
    "LocalPostEngine",
    "BankRequestSlipGenerator",
    "AccountOrchestrator",
    "GBCCAutonomous",
    "SentinelAutonomous",
    "KorsAutonomous",
    "TeamsGraphIntegration",
    "PayShapEngine",
    "PASARailsCrossing",
    "AgentFleetManager",
    "SABankTopologyDeployer",
    "CanadaTopology",
    "GlobalBankLedgerIntegration",
    "TopologyVerificationEngine",
    "ValidationSettings",
    "GLOBAL_VALIDATION_SETTINGS",
    "GlobalCorridorMeshEngine",
    "MasterOrchestratorProduction",
    "FTPProvisioningEngine",
    "FTPProvisioningSettings",
    "ProductionActivationLauncher",
    "QuantumSovereignLauncher",
    "GodModeAutonomousOrchestrator",
    "TopologyValidationOrchestrator",
    "AccountUnityViewOrchestrator",
    "AccountUnityViewController",
    "SyncRailsUETRUVOrchestrator",
    "ULLOrchestrator",
    "CorridorToggleRailOrchestrator",
    "HydrationOrchestrator",
    "ComprehensiveRealGenesisOrchestrator",
    "LedgerFinalityOrchestrator",
    "InvestecNodeVaultSetupOrchestrator",
    "InfinityOmegaOrchestrator",
    "MeshGlobalMeshOrchestrator",
    "KORSWatchdogSentinel",
    "GBCCFullyArmedOrchestrator",
    "NostroOrchestrationOrchestrator",
    "GlobalLedgerRepairRemediateOrchestrator",
    "FailGateEnforcer",
    "EcosystemProductionHardening",
    # EventBus Two-Way Integration Hub
    "EventBusTwoWayIntegrationHub",
    # QUEST Engine
    "QuestEngine",
    "QuestActivationReport",
    "QuestPhaseResult",
    "activate_quest",
    "get_quest_engine",
    # Sovereign Persona Fleet
    "AdmiralTogo",
    "CaptainBenton",
    "LordVader",
    "Hachiko",
    "BryanFury",
    "SovereignPersonaFleet",
    "PersonaFleetStatus",
    "PersonaActionResult",
    "get_persona_fleet",
    "get_admiral_togo",
    "get_captain_benton",
    "get_lord_vader",
    "get_hachiko",
    "get_bryan_fury",
    # Benjii Master Orchestrator
    "BenjiiMasterOrchestrator",
    "BenjiiSovereignReport",
    "BenjiiTaskResult",
    "get_benjii",
    "benjii_sovereign_launch",
]
