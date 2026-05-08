"""Check all sovereign and service orchestrators for import errors."""
import sys
import os

sys.path.insert(0, r'c:\Code\KoreNet\KoreNet')
os.environ['LICK_HMAC_KEY'] = '6b6f72656e65745f736f7665726569676e5f6c69636b5f6b657932303235'

MODULES = [
    # Sovereign
    'korenet_infrastructure.sovereign.apex_sovereign_orchestrator',
    'korenet_infrastructure.sovereign.master_orchestrator_production',
    'korenet_infrastructure.sovereign.benjii_master_orchestrator',
    'korenet_infrastructure.sovereign.godmode_autonomous_orchestrator',
    'korenet_infrastructure.sovereign.infinity_omega_orchestrator',
    'korenet_infrastructure.sovereign.mesh_global_mesh_orchestrator',
    'korenet_infrastructure.sovereign.africa_orchestrator',
    'korenet_infrastructure.sovereign.gbcc_fully_armed_orchestrator',
    'korenet_infrastructure.sovereign.comprehensive_real_genesis_orchestrator',
    'korenet_infrastructure.sovereign.comprehensive_bridge_vault_orchestrator',
    'korenet_infrastructure.sovereign.vault_orchestrator',
    'korenet_infrastructure.sovereign.treasury_orchestrator',
    'korenet_infrastructure.sovereign.ull_orchestrator',
    'korenet_infrastructure.sovereign.topology_orchestrator',
    'korenet_infrastructure.sovereign.bridge_orchestrator',
    'korenet_infrastructure.sovereign.kore_orchestrator',
    'korenet_infrastructure.sovereign.gba_orchestrator',
    'korenet_infrastructure.sovereign.perpetual_ledger_deployment_orchestrator',
    'korenet_infrastructure.sovereign.sync_rails_uetr_uv_orchestrator',
    'korenet_infrastructure.sovereign.ledger_finality_orchestrator',
    'korenet_infrastructure.sovereign.hydration_orchestrator',
    'korenet_infrastructure.sovereign.licensing_orchestrator',
    'korenet_infrastructure.sovereign.compliance_orchestrator',
    'korenet_infrastructure.sovereign.nostro_orchestration_orchestrator',
    'korenet_infrastructure.sovereign.account_unity_view_orchestrator',
    'korenet_infrastructure.sovereign.corridor_toggle_rail_orchestrator',
    'korenet_infrastructure.sovereign.investec_node_vault_setup_orchestrator',
    'korenet_infrastructure.sovereign.investec_cov_29b_orchestrator',
    'korenet_infrastructure.sovereign.validation_orchestrator',
    'korenet_infrastructure.sovereign.topology_validation_orchestrator',
    'korenet_infrastructure.sovereign.global_ledger_repair_remediate_orchestrator',
    'korenet_infrastructure.sovereign.gba_orchestrator',
    # Services
    'korenet_infrastructure.services.apex_sovereign_orchestrator',
    'korenet_infrastructure.services.autonomous_orchestrator',
    'korenet_infrastructure.services.automated_failover_orchestrator',
    'korenet_infrastructure.services.celestial_orchestrator',
    'korenet_infrastructure.services.celestial_transcendental_orchestrator',
    'korenet_infrastructure.services.cinematic_imax_4k_orchestrator',
    'korenet_infrastructure.services.global_repair_remediate_orchestrator',
    'korenet_infrastructure.services.global_release_resync_orchestrator',
    'korenet_infrastructure.services.global_ledger_merge_sync_orchestrator',
    'korenet_infrastructure.services.mass_orchestrator',
    'korenet_infrastructure.services.lkore_orchestrator',
    'korenet_infrastructure.services.kore_orchestrator',
    'korenet_infrastructure.services.korenation_sovereignty_orchestrator',
    'korenet_infrastructure.services.totality_orchestrator',
    'korenet_infrastructure.services.vault_global_orchestrator',
    'korenet_infrastructure.services.unified_account_global_orchestrator',
    'korenet_infrastructure.services.topology_global_orchestrator',
    'korenet_infrastructure.services.system_omniversal_orchestrator',
    'korenet_infrastructure.services.system_infinite_orchestration_mesh',
    'korenet_infrastructure.services.system_orchestration_hub_r160',
    'korenet_infrastructure.services.system_global_health_orchestrator_r201',
    'korenet_infrastructure.services.system_disaster_recovery_orchestrator_r202',
    'korenet_infrastructure.services.system_container_orchestrator_r121',
    'korenet_infrastructure.services.system_auto_scaling_orchestrator_r209',
    'korenet_infrastructure.services.pipeline_orchestrator',
    'korenet_infrastructure.services.credit_rating_orchestrator',
    # Genesis
    'korenet_infrastructure.genesis.master_genesis_orchestrator',
    'korenet_infrastructure.genesis.accounts_genesis_orchestrator',
    'korenet_infrastructure.genesis.banks_regulators_genesis_orchestrator',
    'korenet_infrastructure.genesis.block07_sovereign_genesis_orchestrator',
    'korenet_infrastructure.genesis.celestial_transcendental_genesis_orchestrator',
    'korenet_infrastructure.genesis.korenation_kors_gbcc_sentinel_genesis_orchestrator',
    'korenet_infrastructure.genesis.genesias07_orchestrator',
    # Arming
    'korenet_infrastructure.arming.full_chain_master_orchestrator',
    'korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator',
    # Bridges
    'korenet_infrastructure.bridges.lockmint_genesis_orchestrator',
    'korenet_infrastructure.bridges.mainnet_deploy_orchestrator',
    # Global sync
    'korenet_infrastructure.global_sync.global_ledger_sync_orchestrator',
    # Vault sync
    'korenet_infrastructure.vault_sync.master_vault_sync_orchestrator',
    # Sovereign deploy
    'korenet_infrastructure.sovereign_deploy.sovereign_cloud_deploy_orchestrator',
    # Modules
    'korenet_infrastructure.modules.ecosystem_genesis',
    'korenet_infrastructure.modules.acb',
    'korenet_infrastructure.modules.afra',
    'korenet_infrastructure.modules.life',
    'korenet_infrastructure.modules.ifich',
    # Engines
    'korenet_infrastructure.engines.sovereign_orchestrator',
    # Reconciliation
    'korenet_infrastructure.reconciliation.broadcast_reconciliation_orchestrator',
]

ok = []
fail = []
for m in MODULES:
    try:
        __import__(m)
        ok.append(m.split('.')[-1])
    except Exception as e:
        fail.append((m.split('.')[-1], type(e).__name__, str(e)[:120]))

print(f"\n=== OK ({len(ok)}) ===")
for x in ok:
    print(f"  OK  {x}")

print(f"\n=== FAIL ({len(fail)}) ===")
for name, etype, emsg in fail:
    print(f"  FAIL  {name}")
    print(f"        {etype}: {emsg}")
