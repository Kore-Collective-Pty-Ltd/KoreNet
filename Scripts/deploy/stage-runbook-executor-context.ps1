# Stage a minimal ACR build context for mcp/runbook-executor (avoids 5GB+ monorepo upload).
# Each invocation stages into a UNIQUE directory so concurrent/overlapping deploys cannot
# truncate each other's context (the prior shared dir was wiped+recopied under in-flight builds,
# producing intermittent "COPY failed: ... file does not exist" errors).
param(
    [string]$StageRoot = (Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) (".acr/runbook-executor-context-" + [guid]::NewGuid().ToString('N').Substring(0,8)))
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path

if (Test-Path -LiteralPath $StageRoot) {
    throw "Build context already exists; choose a new StageRoot: $StageRoot"
}

function Copy-RepoPath {
    param(
        [string]$RelativePath,
        [switch]$Recurse
    )
    $source = Join-Path $RepoRoot $RelativePath
    if (-not (Test-Path $source)) {
        throw "Missing required path for runbook-executor context: $RelativePath"
    }
    $dest = Join-Path $StageRoot $RelativePath
    $destParent = Split-Path $dest -Parent
    if (-not (Test-Path $destParent)) {
        New-Item -ItemType Directory -Path $destParent -Force | Out-Null
    }
    if ($Recurse) {
        # Copy CONTENTS into $dest so a pre-existing destination does not get a
        # nested copy of the source dir (Copy-Item <dir> -Recurse nests when the
        # destination directory already exists, e.g. config/vaults/vaults/).
        New-Item -ItemType Directory -Path $dest -Force | Out-Null
        Copy-Item -Path (Join-Path $source '*') -Destination $dest -Recurse -Force
    } else {
        Copy-Item -Path $source -Destination $dest -Force
    }
}

New-Item -ItemType Directory -Path $StageRoot | Out-Null

Copy-RepoPath "Tools/runbook-executor/package.json"
Copy-RepoPath "Tools/runbook-executor/package-lock.json"
Copy-RepoPath "Tools/runbook-executor/tsconfig.json"
Copy-RepoPath "Tools/runbook-executor/Dockerfile"
Copy-RepoPath "Tools/runbook-executor/src" -Recurse
Copy-RepoPath "Scripts" -Recurse
Copy-RepoPath "runbooks" -Recurse
Copy-RepoPath "config/runbooks" -Recurse
Copy-RepoPath "config/blockchain/csrb-allocation-register.v1.27-amendments.json"
Copy-RepoPath "config/blockchain/csrb-allocation-register.v1.28-amendments.json"
Copy-RepoPath "config/usettl/pairing-manifests/smbc.json"
Copy-RepoPath "config/usettl/pairing-manifests/sbs-eswatini.json"
Copy-RepoPath "config/usettl/pairing-manifests/cbe-eswatini.json"
Copy-RepoPath "config/usettl/pairing-manifests/sdsbszmb-swazi-bank.json"
Copy-RepoPath "config/usettl/pairing-manifests/standard-bank-eswatini.json"
Copy-RepoPath "config/vaults/smbc-koichi-joint-escrow-vault-pairing.yaml"
Copy-RepoPath "config/accounts/beneficiaries/smbc-2265267429-koichi-tsuda.yaml"
Copy-RepoPath "config/beneficiaries/koichi-tsuda-smbc.yaml"
Copy-RepoPath "Infrastructure/helm/korenet-umbrella" -Recurse
Copy-RepoPath "config/blockchain/genesis-monetary-layers.v1.json"
Copy-RepoPath "korenet_infrastructure/persistence/sql_database.py"
Copy-RepoPath "Scripts/rb_inspectorgadget_rollout_001.py"
Copy-RepoPath "config/runbooks/RB-INSPECTORGADGET-ROLLOUT-001.yaml"
Copy-RepoPath "Scripts/rb_mcp_redis_rollout_001.py"
Copy-RepoPath "config/runbooks/RB-MCP-REDIS-ROLLOUT-001.yaml"
Copy-RepoPath "Scripts/rb_ingress_nginx_atomic_rollout_001.py"
Copy-RepoPath "config/runbooks/RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml"
Copy-RepoPath "Scripts/rb_bob_executor_keyvault_mount_001.py"
Copy-RepoPath "config/runbooks/RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001.yaml"
Copy-RepoPath "config/runbooks/RB-BRYAN-APPROVAL-TABLE-READER-001.yaml"
Copy-RepoPath "deploy/k8s/mcp-bob/executor-keyvault.proposal.yaml"
Copy-RepoPath "deploy/k8s/mcp-bob/executor-keyvault.deployment.proposal.yaml"
Copy-RepoPath "Scripts/rb_korekyc_entra_registration_001.py"
Copy-RepoPath "config/runbooks/RB-KOREKYC-ENTRA-REGISTRATION-001.yaml"
Copy-RepoPath "Scripts/rb_sa_nostro_id_rename_001.py"
Copy-RepoPath "config/runbooks/RB-SA-NOSTRO-ID-RENAME-001.yaml"
Copy-RepoPath "config/runbooks/RB-FNB-THORIUM-ACTIVATION-001.yaml"
Copy-RepoPath "Tools/runbook-executor/ledger-freeze.sql"
Copy-RepoPath "config/runbooks/RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001.yaml"
Copy-RepoPath "config/runbooks/RB-FABRICDB-ORCHESTRATION-001.yaml"
Copy-RepoPath "config/runbooks/RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001.yaml"
Copy-RepoPath "config/runbooks/RB-FNB-SYNC-PREREQUISITES-001.yaml"
Copy-RepoPath "config/runbooks/RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-TEAMS-R1-REVIEW-RELEASE-001.yaml"
Copy-RepoPath "Fabric.Data/Migrations/20260914_TeamsApprovalDurability.sql"
Copy-RepoPath "Fabric.Data/Migrations/20260914_TeamsApprovalDurability.mssql.sql"
Copy-RepoPath "Fabric.Data/Migrations/20260115_AddTeamsIntegrationSchema.mssql.sql"
# 20260918000002_ShadowLedgerAmountNumeric.sql retired to retired/pg-fabric-migrations
# (PG dialect); the T-SQL variant ships via runtime-payload-manifest.txt as
# fabric-amount-migration.sql.
Copy-RepoPath "config/runbooks/RB-FABRICDB-AMOUNT-MIGRATE-001.yaml"
Copy-RepoPath "Tools/runbook-executor/runtime" -Recurse
Copy-RepoPath "Tools/runbook-executor/deployments" -Recurse
Copy-RepoPath "deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json"
Copy-RepoPath "deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json"
Copy-RepoPath "deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json"
Copy-RepoPath "deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json"
Copy-RepoPath "deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar7777777/runbook_plan.json"
Copy-RepoPath "deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar7777777/runbook_registration_request.json"
Copy-RepoPath "deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar9500000/runbook_plan.json"
Copy-RepoPath "deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar9500000/runbook_registration_request.json"
Copy-RepoPath "deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_plan.json"
Copy-RepoPath "deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_registration_request.json"
Copy-RepoPath "deployments/sovereign_evidence/onboarding_backfill_purge_20260713/runbook_plan.json"
Copy-RepoPath "deployments/sovereign_evidence/onboarding_backfill_purge_20260713/runbook_registration_request.json"
Copy-RepoPath "deployments/sovereign_evidence/stage-d-demote-evidence-pack-20260929.json"
Copy-RepoPath "deployments/sovereign_evidence/stage-d-demote-evidence-pack-20260930.json"

Copy-RepoPath "Scripts/rb_pipeline_treasury_init_001.py"
Copy-RepoPath "Scripts/operations/export_executor_evidence.py"
Copy-RepoPath "Scripts/rb_matilda_onboarding_001.py"
Copy-RepoPath "config/runbooks/RB-MATILDA-TENANT-PROVISION-001.yaml"
Copy-RepoPath "config/runbooks/RB-MATILDA-WELCOME-PUBLISH-001.yaml"
Copy-RepoPath "config/runbooks/RB-MCP-BOB-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-EXECUTOR-PNR-DNS-REPAIR-001.yaml"
Copy-RepoPath "Scripts/rb_crypto_browser_rollout_001.py"
Copy-RepoPath "config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml"
Copy-RepoPath "deliverables/matilda/KoreNation_Matilda_Melanie_Welcome_Pack_20260910T011955Z.zip"
Copy-RepoPath "Scripts/rb_vault_attribute_confirmed_credit_001.py"
Copy-RepoPath "config/blockchain/genesis-monetary-layers.v2.json"
Copy-RepoPath "config/runbooks/rb-globalpi-jpm-bbva-mx-swift-usd688000-001.yaml"
Copy-RepoPath "config/runbooks/rb-globalpi-jpm-bcey-swift-usd477777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-globalpi-jpm-bofa-fedwire-usd7777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-globalpi-jpm-bozeman-book-usd7777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-globalpi-jpm-cfsb-fedwire-usd7777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-globalpi-jpm-eib-swift-usd477777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-globalpi-jpm-rbc-swift-usd7777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-globalpi-jpm-wf-fedwire-usd7777777-001.yaml"
Copy-RepoPath "config/treasury/globalpi-ledger-sync-instructions.yaml"
Copy-RepoPath "config/treasury/treasury-accounts-global.yaml"
Copy-RepoPath "config/treasury/pipeline-project-treasury.proposal.yaml"

Copy-RepoPath "Scripts/master_vault_hydrate_topology.py"
Copy-RepoPath "Scripts/korenet_lick_client.py"
Copy-RepoPath "Scripts/execute_sovereign_liquidity_production_deploy_v1.py"
Copy-RepoPath "docs/treasury/sovereign-liquidity/scripts" -Recurse
Copy-RepoPath "KoreNet.Blockchain/deployments/korechain-production-20260611.json"
Copy-RepoPath "KoreNet.Blockchain/deployments/lockmint-bridge-korechain.json"
Copy-RepoPath "KoreNet.Blockchain/deployments/korebtc-bridge-korechain.json"

Copy-RepoPath "MSTeamsNotification.Module/Runbooks/rb_infrastructure_events_teams_dispatcher_rollout_001.py"
Copy-RepoPath "RTGSConnector.Module/k8s.yaml"
Copy-RepoPath "Scripts/rb_all_account_unification_orchestrator_001.py"
Copy-RepoPath "Scripts/rb_bank_pairing_nostro_classify_001.py"
Copy-RepoPath "Scripts/rb_bank_vault_create_001.py"
Copy-RepoPath "Scripts/rb_fnb_account_onboard_001.py"
Copy-RepoPath "Scripts/rb_fnb_bw_maiden_cheque_pair_sync_001.py"
Copy-RepoPath "Scripts/rb_fnb_duplicate_pairing_retire_001.py"
Copy-RepoPath "Scripts/rb_fnb_kore_collective_account_pair_sync_001.py"
Copy-RepoPath "Scripts/rb_health_restart_001.py"
Copy-RepoPath "Scripts/rb_korepulse_rbac_apply_001.py"
Copy-RepoPath "Scripts/rb_rtgs_private_egress_001.py"
Copy-RepoPath "Scripts/rb_teams_bot_callback_ingress_repair_001.py"
Copy-RepoPath "Scripts/rb_vault_canonical_import_001.py"
Copy-RepoPath "Scripts/rb_verify_ingress_duplicate_cleanup_001.py"
Copy-RepoPath "config/pipeline-project-one-install.json"
Copy-RepoPath "config/pipeline-project-operational-evidence.json"
Copy-RepoPath "config/pipeline-project-registration-receipt.json"
Copy-RepoPath "config/pipeline-project-runtime-evidence.json"
Copy-RepoPath "config/runbooks/RB-BANK-VAULT-CREATE-001.yaml"
Copy-RepoPath "config/runbooks/RB-HEALTH-RESTART-001.yaml"
Copy-RepoPath "config/runbooks/RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001.yaml"
Copy-RepoPath "config/runbooks/RB-CARD-MANAGER-GRAPH-REPAIR-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREOPS-READONLY-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREOPS-CREDENTIAL-PROVISION-001.yaml"
Copy-RepoPath "config/runbooks/RB-SENTINEL-RECOVERY-001.yaml"
Copy-RepoPath "config/runbooks/RB-ARGO-RECONCILIATION-CONTROL-001.yaml"
Copy-RepoPath "config/runbooks/rb-ncd-sidecar-port-repair-001.yaml"
Copy-RepoPath "config/runbooks/rb-ncd-portal-statefulset-rollout-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREPULSE-RBAC-APPLY-001.yaml"
Copy-RepoPath "config/runbooks/RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001.yaml"
Copy-RepoPath "config/runbooks/RB-QUEST-KOREBRIDGE-REPIN-001.yaml"
Copy-RepoPath "config/runbooks/RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001.yaml"
Copy-RepoPath "config/runbooks/RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001.yaml"
Copy-RepoPath "config/runbooks/RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001.yaml"
Copy-RepoPath "config/runbooks/RB-RTGS-PRIVATE-EGRESS-001.yaml"
Copy-RepoPath "config/runbooks/RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml"
Copy-RepoPath "config/runbooks/RB-VAULT-CANONICAL-IMPORT-001.yaml"
Copy-RepoPath "config/runbooks/RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001.yaml"
Copy-RepoPath "config/runbooks/RB-PREGENESIS-READINESS-ROLLOUT-001.yaml"
Copy-RepoPath "infra/generated/rtgs-private-egress.json"
Copy-RepoPath "infra/generated/rtgs-private-egress.prod.parameters.json"

$scriptFiles = @(
    "Scripts/sovereign_cutover_v1_runbook.py",
    "Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py",
    "Scripts/execute_fnb_4one7movement_local_book_transfer_5100.py",
    "Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py",
    "Scripts/execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py",
    "Scripts/execute_emergency_payroll_dispatch.py",
    "Scripts/execute_payroll_statutory_remittance_sars_labour_v1.py",
    "Scripts/execute_payroll_quorum_live_disbursement_v1.py",
    "Scripts/load_pnr_env_from_koreconfigsa.py",
    "Scripts/pnr_preflight_check.py",
    "Scripts/execute_korenet_go_live_prod_001.py",
    "Scripts/execute_customer_visible_full_stack_go_live_v1.py",
    "Scripts/execute_godmode_autonomous_orchestrator.py",
    "Scripts/execute_pnr_golive_arm_20260612.py",
    "Scripts/force_lift_liquidity_blanket_quantum_sovereign.py",
    "Scripts/verify_emp001_january_payroll_runbook.py",
    "runbooks/RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py",
    "runbooks/RB-STRIPE-CARD-ISSUING-001.py",
    "Scripts/probe_life_ladder_phase0.py",
    "Scripts/execute_ingress_wave_runbook.py",
    "Scripts/rb_corridor_rescore_001.py",
    "Scripts/rb_golive_remediation_validate_001.py",
    "Scripts/rb_koreid_registry_migrate_001.py",
    "Scripts/rb_koreid_workforce_issue_001.py",
    "Scripts/rb_force_settlement_m365_deploy_001.py",
    "Scripts/rb_onboarding_backfill_purge_001.py",
    "Scripts/rb_mcp_fleet_digest_rollout_001.py",
    "Scripts/governed_workflow_dispatch.py",
    "Scripts/rb_mcp_bob_first_deploy_001.py",
    "Scripts/rb_unified_memory_brain_convergence_001.py",
    "Scripts/rb_mcp_golive_preflight_config_repair_001.py",
    "Scripts/rb_sa_bank_edge_images_build_001.py",
    "Scripts/rb_sa_bank_edge_observers_rollout_001.py",
    "Scripts/rb_sa_bank_edge_mssql_bootstrap_001.py",
    "Scripts/rb_cbe_eswatini_edge_mssql_bootstrap_001.py",
    "Scripts/rb_sbs_eswatini_edge_mssql_bootstrap_001.py",
    "Scripts/rb_sa_bank_edge_mssql_infra_001.py",
    "Scripts/rb_globalpipelines_image_build_001.py",
    "Scripts/rb_koreoracle_image_build_001.py",
    "Scripts/rb_korevaults_image_build_001.py",
    "Scripts/rb_korevaults_rollout_001.py",
    "Scripts/rb_payment_reconciliation_image_build_001.py",
    "Scripts/rb_teams_approvals_messaging_repair_001.py",
    "Scripts/rb_benjii_sentinel_events_sender_001.py",
    "Scripts/rb_audit_topic_capacity_repair_001.py",
    "Scripts/rb_infrastructure_events_capacity_repair_001.py",
    "Scripts/rb_globalpipelines_rollout_001.py",
    "Scripts/rb_fleet_life_wave2_rollout_001.py",
    "Scripts/rb_tier_one_trading_image_build_001.py",
    "Scripts/rb_korepulse_image_build_001.py",
    "Scripts/rb_korepulse_rollout_001.py",
    "Scripts/rb_pregenesis_readiness_rollout_001.py",
    "Scripts/rb_omega_control_plane_image_build_001.py",
    "Scripts/rb_treasury_mirror_image_build_001.py",
    "Scripts/rb_treasury_mirror_rollout_001.py",
    "Scripts/rb_benjii_dashboard_rollout_001.py",
    "Scripts/rb_ado_mcp_fleet_pipeline_setup_001.py",
    "Scripts/rb_platform_rollout_001.py",
    "Scripts/rb_one_kore_blueprint_validate_001.py",
    "Scripts/rb_copilot_prime_catalog_deploy_001.py",
    "Scripts/rb_vz_mtls_cert_reissue_001.py",
    "Scripts/rb_swift_confirmation_escalation_tx_001.py",
    "Scripts/rb_inotrah_trusted_beneficiary_onboard_001.py",
    "Scripts/rb_portal_aad_callbacks_001.py",
    "Scripts/rb_standardbank_credential_identity_provision_001.py",
    "Scripts/rb_kcm_host_swap_001.py",
    "Scripts/rb_admin_controlcentre_deploy_001.py",
    "Scripts/rb_vault_ownership_backfill_001.py",
    "Scripts/rb_bofa_prologis_edge_converge_001.py",
    "Scripts/rb_standardbank_edge_letsencrypt_001.py",
    "Scripts/rb_admin_ingress_duplicate_cleanup_001.py",
    "Scripts/rb_koreoracle_repair_001.py",
    "Scripts/rb_cronjob_suspend_ungated_writer_001.py",
    "Scripts/rb_ledgergraph_mssql_001.py",
    "Scripts/rb_crm_sql_schema_align_001.py",
    "Scripts/rb_pcf_state_schema_prepare_001.py",
    "config/runbooks/RB-PCF-STATE-SCHEMA-PREPARE-001.yaml",
    "services/payment-confirmation-fabric/pcf/migrations/20261012_operational_state_v1.sql",
    "Scripts/rb_microsoft_fabric_e2e_001.py",
    "Scripts/execute_pnr_golive_route_repair_20260612.py",
    "Scripts/rb_prologis_tenant_provision_001.py",
    "Scripts/rb_tygenpay_tenant_onboard_001.py",
    "Scripts/rb_deploy_001.py",
    "Scripts/rb_bob_m365_hub_plugin_publish_001.py",
    "Scripts/rb_bob_teams_twoway_repair_001.py",
    "Scripts/issue_fleet_koreids.py",
    "Scripts/rb_abnamro_account_information_rollout_001.py",
    "Scripts/rb_abnamro_route_repair_001.py",
    "Scripts/rb_emirates_tenant_ingress_rollout_001.py",
    "Scripts/rb_fnb_edge_deploy_001.py",
    "Scripts/rb_approvals_portal_auth_repair_001.py",
    "Scripts/rb_argo_appset_multicluster_release_001.py",
    "Scripts/rb_control_planes_rollout_001.py",
    "Scripts/rb_crm_benjii_search_rollout_001.py",
    "Scripts/rb_investec_pb_secret_provision_001.py",
    "Scripts/rb_korebank_site_rollout_001.py",
    "Scripts/rb_paylockx_site_deploy_001.py",
    "Scripts/rb_korenet_cloud_m365_signin_001.py",
    "Scripts/rb_koretradex_operational_rollout_001.py",
    "Scripts/rb_mtls_trust_bundle_rotate_001.py",
    "Scripts/rb_omegafinal_portal_search_bulk_rollout_001.py",
    "Scripts/rb_portal_pack_auth_rollout_001.py",
    "Scripts/rb_emirates_tenant_portal_rollout_001.py",
    "Scripts/rb_search_discovery_catalog_infra_001.py",
    "Scripts/rb_search_discovery_catalog_image_build_001.py",
    "Scripts/rb_search_discovery_catalog_rollout_001.py",
    "Scripts/rb_tier_one_trading_rollout_001.py",
    "Scripts/rb_api_redis_read_rbac_apply_001.py",
    "Scripts/rb_gadget_audit_read_prerequisites_001.py",
    "Scripts/rb_gadget_audit_backends_repair_001.py",
    "Scripts/rb_prime_sql_diagnostics_001.py",
    "Scripts/rb_gadget_portal_rollout_001.py",
    "Scripts/generate_approval_envelope.py",
    "Scripts/rb_bob_mcp_agent_catalog_deploy_001.py",
    "Scripts/rb_fnb_r1_binding_rbac_apply_001.py",
    "Scripts/rb_pipeline_rollout_001.py"
)
foreach ($rel in $scriptFiles) {
    Copy-RepoPath $rel
}

Copy-RepoPath "Infrastructure/edge-nodes/helm/korenet-edge" -Recurse
Copy-RepoPath "Infrastructure/edge-nodes/terraform-mssql" -Recurse
Copy-RepoPath "Infrastructure/edge-nodes/gateway" -Recurse
Copy-RepoPath "Infrastructure/edge-nodes/configs" -Recurse
Copy-RepoPath "EdgeNode.Service" -Recurse
Copy-RepoPath "EdgeNode.Service/appsettings.json"
Copy-RepoPath "EdgeNode.Service/Configuration" -Recurse
Copy-RepoPath "EdgeNode.Service/Controllers" -Recurse
Copy-RepoPath "EdgeNode.Service/Dockerfile"
Copy-RepoPath "EdgeNode.Service/EdgeNode.Service.csproj"
Copy-RepoPath "EdgeNode.Service/Models" -Recurse
Copy-RepoPath "EdgeNode.Service/packages.lock.json"
Copy-RepoPath "EdgeNode.Service/Program.cs"
Copy-RepoPath "EdgeNode.Service/Services" -Recurse
Copy-RepoPath "Tools/mcp-bank-server/Dockerfile"
Copy-RepoPath "Tools/mcp-bank-server/package.json"
Copy-RepoPath "Tools/mcp-bank-server/package-lock.json"
Copy-RepoPath "Tools/mcp-bank-server/tsconfig.json"
Copy-RepoPath "Tools/mcp-bank-server/src" -Recurse
Copy-RepoPath "Tools/mcp-bank-server" -Recurse
$bankConfigFiles = @(
    "absa.yaml",
    "standard_bank.yaml",
    "fnb.yaml",
    "capitec.yaml",
    "investec.yaml",
    "nedbank.yaml",
    "bidvest.yaml"
)
foreach ($configFile in $bankConfigFiles) {
    Copy-RepoPath "Infrastructure/edge-nodes/configs/$configFile"
}

Copy-RepoPath "execute_global_vault_sync_and_pairing_release.py"
Copy-RepoPath "execute_fnb_treasury_observability_onboarding.py"
Copy-RepoPath "execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py"
Copy-RepoPath "kore_lick_key_shim.py"
Copy-RepoPath "generate_superadmin_jwt_token.py"
Copy-RepoPath "korenet_infrastructure/__init__.py"
Copy-RepoPath "korenet_infrastructure/sovereign" -Recurse
Copy-RepoPath "korenet_infrastructure/services/scaffold_persistence.py"
Copy-RepoPath "korenet_infrastructure/services/scaffold_redis_cache.py"
Copy-RepoPath "korenet_infrastructure/services/sovereign_stack_orchestrator.py"
Copy-RepoPath "korenet_infrastructure/persistence/__init__.py"
Copy-RepoPath "korenet_infrastructure/persistence/sync_ledger_schema.py"
Copy-RepoPath "korenet_infrastructure/middleware/event_bus_singleton.py"
Copy-RepoPath "korenet_infrastructure/uetr.py"
Copy-RepoPath "services/crm-portal/payroll_card_vault_policy.py"
Copy-RepoPath "Scripts/dispatch_payroll_via_settlement.py"
Copy-RepoPath "config/runbooks/rb-payroll-settlement-dispatch-001.yaml"
Copy-RepoPath "Scripts/rb_payroll_settlement_rows_rebuild_001.py"
Copy-RepoPath "Scripts/rb_payroll_dual_signoff_batch_001.py"
Copy-RepoPath "config/runbooks/rb-payroll-settlement-rows-rebuild-001.yaml"
Copy-RepoPath "config/runbooks/rb-payroll-dual-signoff-batch-001.yaml"
Copy-RepoPath "korenet_infrastructure/genesis" -Recurse
Copy-RepoPath "Scripts/prepare_koretradex_gitops.py"
Copy-RepoPath "Scripts/rb_block07_canonical_verify_001.py"
Copy-RepoPath "Scripts/rb_block07_sovereign_ceremony_001.py"
Copy-RepoPath "Scripts/rb_citi_bofa_mlg_iolta_001.py"
Copy-RepoPath "Scripts/rb_csrb_disbursement_001.py"
Copy-RepoPath "Scripts/rb_csrb_instruction_posting_001.py"
Copy-RepoPath "Scripts/rb_csrb_paired_wallet_funding_001.py"
Copy-RepoPath "Scripts/post_csrb_disbursement_instructions.py"
Copy-RepoPath "Scripts/korenet_cluster_keys.py"
Copy-RepoPath "config/runbooks/RB-CSRB-INSTRUCTION-POSTING-001.yaml"
Copy-RepoPath "config/runbooks/RB-CSRB-PAIRED-WALLET-FUNDING-001.yaml"
Copy-RepoPath "config/blockchain/csrb-allocation-register.v1.7-amendments.json"
Copy-RepoPath "config/vaults" -Recurse
Copy-RepoPath "Scripts/rb_fleet_image_convergence_777_001.py"
Copy-RepoPath "Scripts/rb_investec_kore_collective_samos_001.py"
Copy-RepoPath "Scripts/rb_stdbank_sbsa_bw_maiden_samos_001.py"
Copy-RepoPath "Scripts/rb_investec_capitec_kore_collective_samos_001.py"
Copy-RepoPath "Scripts/rb_investec_fnb_bw_maiden_samos_001.py"
Copy-RepoPath "Scripts/rb_zar_batch_rail_dispatch_001.py"
Copy-RepoPath "korenet_infrastructure/banking_rails" -Recurse
Copy-RepoPath "deployments/sovereign_evidence/signoffs/ZAR-7777777-77-BATCH-20261007" -Recurse
Copy-RepoPath "config/runbooks/rb-zar-batch-rail-dispatch-001.yaml"
Copy-RepoPath "Scripts/rb_kcsa_usdt_erc20_withdraw_001.py"
Copy-RepoPath "Scripts/rb_korechain_contract_registry_001.py"
Copy-RepoPath "Scripts/rb_korechain_evidence_archive_001.py"
Copy-RepoPath "Scripts/rb_korenet_data_preserve_001.py"
Copy-RepoPath "Scripts/rb_korenet_omegafinal_migration_001.py"
Copy-RepoPath "Scripts/rb_koretradex_gitops_prepare_001.py"
Copy-RepoPath "Scripts/verify_genesis_block07.py"
Copy-RepoPath "config/blockchain/csrb-allocation-register.v1.json"
Copy-RepoPath "config/blockchain/omegafinal-ledger-target.v1.json"
Copy-RepoPath "config/blockchain/genesis-monetary-layers.v1.json"
Copy-RepoPath "config/blockchain/reserve-attestations.v1.json"
Copy-RepoPath "config/blockchain/reserve-attestation-job-manifest.json"
Copy-RepoPath "config/blockchain/reserve-attestation-evidence" -Recurse
Copy-RepoPath "config/fleet/image-digests-77.7.7.json"
Copy-RepoPath "config/runbooks/RB-CSRB-DISBURSEMENT-001.yaml"
Copy-RepoPath "config/runbooks/RB-FLEET-IMAGE-CONVERGENCE-777-001.yaml"
Copy-RepoPath "config/runbooks/RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001.yaml"
Copy-RepoPath "config/runbooks/RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001.yaml"
Copy-RepoPath "config/runbooks/RB-KORETRADEX-GITOPS-PREPARE-001.yaml"
Copy-RepoPath "config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-MCP-VERIFICATION-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/rb-citi-bofa-mlg-iolta-fedwire-usd7777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-investec-kore-collective-zar7777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-investec-sbsa-bw-maiden-zar7777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-investec-capitec-kore-collective-zar7777777-001.yaml"
Copy-RepoPath "config/runbooks/rb-investec-fnb-bw-maiden-zar7777777-001.yaml"
Copy-RepoPath "symbolic/core/koreid_display_service.py"
Copy-RepoPath "_all_employees_extracted.json"
# 20260723021000_AddKoreIdForcedSettlementAttempts.sql retired to
# retired/pg-fabric-migrations (PG dialect, no T-SQL variant yet);
# RB-FORCE-SETTLEMENT-M365-DEPLOY-001 needs a SqlServer migration path first.
Copy-RepoPath "db/migrations/2026_10_08_ledger_graph_materialization_mssql.sql"
Copy-RepoPath "services/crm-portal/migrations/002_crm_prod_alignment.sql"
Copy-RepoPath "services/crm-portal/migrations/004_crm_pnr_go_live_anchor.sql"
Copy-RepoPath "services/crm-portal/migrations/005_crm_oauth_ephemera.sql"
Copy-RepoPath "services/crm-portal/migrations/007_crm_card_no_cvv_full_pan.sql"
Copy-RepoPath "services/crm-portal/migrations/008_crm_payroll_employees_id_default.sql"
Copy-RepoPath "services/crm-portal/tools/crm_parity.py"
Copy-RepoPath "services/crm-portal/main_schema.py"
Copy-RepoPath "services/crm-portal/main_schema_contract.json"
Copy-RepoPath "services/crm-portal/import_preflight.py"
Copy-RepoPath "services/crm-portal/import_source_queries.py"
Copy-RepoPath "services/crm-portal/sqlserver_store.py"
Copy-RepoPath "infra/microsoft-fabric-integration/main.bicep"
Copy-RepoPath "infra/microsoft-fabric-integration/main.bicepparam"
Copy-RepoPath "infra/microsoft-fabric-integration/main.json"
Copy-RepoPath "MicrosoftFabric.Integration.Module/k8s.yaml"
Copy-RepoPath "infra/agent-registry/agents.yaml"
Copy-RepoPath "ops/ingress/crm.korenet.cloud.yaml"
Copy-RepoPath "deploy/k8s/ingress/korenet-kcm1.ingress.json"
Copy-RepoPath "deploy/k8s/globalpipelines/deployment.yaml"
Copy-RepoPath "deploy/k8s/livinci-orchestrator.yaml"
Copy-RepoPath "deploy/k8s/qsm-relay.yaml"
Copy-RepoPath "services/teams-inbound-responder/k8s/deployment.yaml"
Copy-RepoPath "config/runbooks/RB-FLEET-LIFE-WAVE2-ROLLOUT-001.yaml"
Copy-RepoPath "deploy/k8s/mcp-korevaults" -Recurse
Copy-RepoPath "services/koretreasury/k8s.yaml"
Copy-RepoPath "deploy/omega10/treasury-os/k8s.yaml"
Copy-RepoPath "MSTeamsNotification.Module/TeamsAgentManifests/production_zips/bob-the-builder-copilot-manifest-v90014.0.0.zip"
Copy-RepoPath "MSTeamsNotification.Module/TeamsAgentManifests/production_zips/hardkore-team-copilot-manifest-v90014.0.0.zip"
Copy-RepoPath "MSTeamsNotification.Module/TeamsAgentManifests/production_zips/copilot-prime-copilot-manifest-v90014.0.0.zip"
Copy-RepoPath "MSTeamsNotification.Module/TeamsAgentManifests/production_zips/benjii-prime-copilot-manifest-v90014.0.0.zip"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/deployment.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-emirates-tenant-ingress-rollout.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-fnb-edge-deploy.yaml"
Copy-RepoPath "services/fnb-edge/k8s.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-standardbank-edge.yaml"
Copy-RepoPath "deploy/k8s/bofa-prologis-edge.yaml"
Copy-RepoPath "deploy/k8s/standardbank-edge.yaml"
Copy-RepoPath "deploy/k8s/tygenpay-tenant.yaml"
Copy-RepoPath "KoreOracle.Module/k8s.yaml"
Copy-RepoPath "deploy/k8s/mcp-koreoracle/configmap.yaml"
Copy-RepoPath "deploy/k8s/mcp-koreoracle/deployment.yaml"
Copy-RepoPath "deploy/k8s/mcp-koreoracle/service.yaml"
Copy-RepoPath "Scripts/missing_image_remediation_worker.py"
Copy-RepoPath "Scripts/rb_korebank_payroll_images_build_001.py"
Copy-RepoPath "Scripts/rb_korebank_payroll_ingress_consolidate_001.py"
Copy-RepoPath "Scripts/rb_korebank_payroll_release_rollout_001.py"
Copy-RepoPath "KoreNet.API/Fleet/fleet-sovereign-control-planes.json"
Copy-RepoPath "Scripts/omegafinal_stage_a_daily_verdict.py"
Copy-RepoPath "Scripts/rb_journal_repair_master_vault_001.py"
Copy-RepoPath "Scripts/rb_master_sovereign_armable_001.py"
Copy-RepoPath "Scripts/rb_omegafinal_vault_demote_001.py"
Copy-RepoPath "Scripts/rb_vault_seed_journal_backfill_001.py"
Copy-RepoPath "config/blockchain/omegafinal-vault-cutover.v1.yaml"
Copy-RepoPath "config/runbooks/RB-FASTAPI-AUTONOMY-OMEGAFINAL-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-KORENET-OMEGAFINAL-MIGRATION-001.yaml"
Copy-RepoPath "config/runbooks/RB-OMEGA-CONTROL-PLANE-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml"
Copy-RepoPath "docs/runbooks/RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.yaml"
Copy-RepoPath "docs/runbooks/RB-OMEGAFINAL-VAULT-DEMOTE-001.yaml"
Copy-RepoPath "docs/runbooks/RB-UNIFIED-ORCH-LIVE-ENABLE-001.yaml"
Copy-RepoPath "docs/runbooks/RB-SENTINEL-ARM-001.yaml"
Copy-RepoPath "docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-FULL-STACK-V1_20260629T222904Z.json"
Copy-RepoPath "docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-UNIFIED-ORCH-SHADOW-001_20260726T045729Z.json"
Copy-RepoPath "docs/runbooks/registration/QUORUM_REQUEST_RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.json"
Copy-RepoPath "docs/runbooks/registration/WITNESS_DECISION_LOG_RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.json"
Copy-RepoPath "docs/runbooks/tools/golive_readiness_check.py"
Copy-RepoPath "docs/runbooks/tools/verify_quorum.py"
Copy-RepoPath "korenet_infrastructure/orchestration/__init__.py"
Copy-RepoPath "korenet_infrastructure/orchestration/sovereign_stack_unified_orchestrator.py"
Copy-RepoPath "Scripts/rb_split_brain_converge_001.py"
Copy-RepoPath "Scripts/rb_korebridge_image_readiness_001.py"
Copy-RepoPath "config/runbooks/RB-KOREBRIDGE-IMAGE-READINESS-001.yaml"
Copy-RepoPath "config/runbooks/rb-krn-split-brain-converge-001.yaml"
Copy-RepoPath "config/runbooks/RB-UMA-SPLIT-BRAIN-CONVERGE-001.yaml"
Copy-RepoPath "Scripts/rb_missing_image_remediation_001.py"
Copy-RepoPath "Scripts/rb_omegafinal_product_fabric_consumers_rollout_001.py"
Copy-RepoPath "Scripts/rb_omegafinal_product_fabric_deploy_001.py"
Copy-RepoPath "Scripts/rb_teams_approvals_image_build_001.py"
Copy-RepoPath "Scripts/rb_approval_restore_image_build_001.py"
Copy-RepoPath "config/releases/missing-image-remediation.v1.json"
Copy-RepoPath "config/releases/teams-approval-pod-template.v1.json"
Copy-RepoPath "config/releases/treasury-regional-pod-template.v1.json"

# Dockerfile COPY sources that would otherwise fail the ACR build with
# "COPY failed: file does not exist". Kept in step with
# tests/test_stage_runbook_executor_ps1_parity.py.
Copy-RepoPath "Tools/runbook-executor/public/thorium" -Recurse
Copy-RepoPath "config/runbooks/RB-API-REDIS-READ-RBAC-APPLY-001.yaml"
Copy-RepoPath "config/runbooks/RB-GADGET-AUDIT-READ-PREREQUISITES-001.yaml"
Copy-RepoPath "config/runbooks/RB-ZERO-REPLICA-PIN-SCALE-001.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-gadget-audit-read.yaml"
Copy-RepoPath "services/korenet-prime/production-config.proposal.yaml"
Copy-RepoPath "services/korenet-prime/keyvault.proposal.yaml"
Copy-RepoPath "services/omegaprime/eventbus.proposal.yaml"
Copy-RepoPath "config/runbooks/RB-FNB-R1-ACTIVATION-001.yaml"
Copy-RepoPath "config/runbooks/RB-FNB-R1-BINDING-RBAC-APPLY-001.yaml"
Copy-RepoPath "config/runbooks/RB-FNB-THORIUM-EFT-001.yaml"
Copy-RepoPath "config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-PIPELINE-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/rb-fnb-bw-maiden-zar1-eft-trial-001.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-api-redis-verification.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-fnb-r1-binding-read.yaml"
Copy-RepoPath "services/korepipeline/ingress.yaml"
Copy-RepoPath "services/korepipeline/k8s.yaml"
Copy-RepoPath "config/runbooks/rb-bofa-prologis-edge-converge-001.yaml"
Copy-RepoPath "config/runbooks/rb-standardbank-edge-letsencrypt-001.yaml"
Copy-RepoPath "config/runbooks/rb-bofa-prologis-h2h-submit-001.yaml"
Copy-RepoPath "config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-SA-BANK-EDGE-IMAGES-BUILD-001.yaml"
Copy-RepoPath "config/runbooks/RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001.yaml"
Copy-RepoPath "config/runbooks/RB-CBE-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001.yaml"
Copy-RepoPath "config/runbooks/RB-SBS-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001.yaml"
Copy-RepoPath "config/runbooks/RB-SA-BANK-EDGE-MSSQL-INFRA-001.yaml"
Copy-RepoPath "config/runbooks/RB-MICROSOFT-FABRIC-MSSQL-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001.yaml"
Copy-RepoPath "config/runbooks/RB-CRONJOB-SUSPEND-UNGATED-WRITER-001.yaml"
Copy-RepoPath "config/runbooks/RB-CRM-MAIL-SENDER-PROVISION-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-MISSING-IMAGE-REMEDIATION-001.yaml"
Copy-RepoPath "config/runbooks/RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREORACLE-IMAGE-BUILD-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREVAULTS-IMAGE-BUILD-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREVAULTS-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-MTLS-TRUST-BUNDLE-ROTATE-001.yaml"
Copy-RepoPath "config/runbooks/RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml"
Copy-RepoPath "config/runbooks/RB-TEAMS-APPROVALS-IMAGE-BUILD-001.yaml"
Copy-RepoPath "config/runbooks/RB-APPROVAL-RESTORE-IMAGE-BUILD-001.yaml"
Copy-RepoPath "config/runbooks/RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001.yaml"
Copy-RepoPath "config/runbooks/RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001.yaml"
Copy-RepoPath "config/runbooks/RB-BENJII-SENTINEL-EVENTS-SENDER-001.yaml"
Copy-RepoPath "config/runbooks/RB-AUDIT-TOPIC-CAPACITY-REPAIR-001.yaml"
Copy-RepoPath "config/runbooks/RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001.yaml"
Copy-RepoPath "config/runbooks/RB-LEDGERGRAPH-MSSQL-001.yaml"
Copy-RepoPath "config/runbooks/RB-CRM-SQL-SCHEMA-ALIGN-001.yaml"
Copy-RepoPath "config/runbooks/RB-MICROSOFT-FABRIC-E2E-001.yaml"
Copy-RepoPath "config/runbooks/RB-TIER-ONE-TRADING-IMAGE-BUILD-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREPULSE-IMAGE-BUILD-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREPULSE-ROLLOUT-001.yaml"
Copy-RepoPath "Infrastructure/helm/KoreNet-umbrella/charts/korepulse" -Recurse
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-korepulse-rollout.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-mtls-trust-bundle-rotate.yaml"
Copy-RepoPath "config/runbooks/RB-KORENET-MANAGED-DB-SECRET-SYNC-001.yaml"
Copy-RepoPath "config/runbooks/RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001.yaml"
Copy-RepoPath "config/releases/omega-control-plane-production.v1.yaml"
Copy-RepoPath "services/shared/omegafinal_product_fabric.v1.json"
Copy-RepoPath "config/vaults" -Recurse
Copy-RepoPath "config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml"
Copy-RepoPath "config/runbooks/rb-kcm-host-swap-001.yaml"
Copy-RepoPath "config/runbooks/RB-ADMIN-CONTROLCENTRE-DEPLOY-001.yaml"
Copy-RepoPath "config/runbooks/RB-VAULT-OWNERSHIP-BACKFILL-001.yaml"
Copy-RepoPath "Scripts/rb_omegafinal_vault_pair_backfill_001.py"
Copy-RepoPath "docs/runbooks/RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001.yaml"
Copy-RepoPath "korenet_portal/visibility_settlements.json"
Copy-RepoPath "Infrastructure/apim/korenet-api-gateway/generated/main.json"
Copy-RepoPath "Infrastructure/apim/korenet-api-gateway/generated/main.prod.parameters.json"

Copy-RepoPath "Infrastructure/helm/KoreNet-umbrella/charts/watchdog" -Recurse
Copy-RepoPath "Infrastructure/helm/releases/watchdog.yaml"
Copy-RepoPath "Infrastructure/k8s/abnamro-credentials-page.yaml"
Copy-RepoPath "Infrastructure/k8s/abnamro-ingress.yaml"
Copy-RepoPath "Infrastructure/k8s/korenet-portal/ingress.yaml"
Copy-RepoPath "clients/kcm1-trading/ingress.yaml"
Copy-RepoPath "config/fleet/service-inventory.option3.yaml"
Copy-RepoPath "config/pipeline-project-domain-map.yaml"
Copy-RepoPath "config/runbooks/RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-FNB-EDGE-DEPLOY-001.yaml"
Copy-RepoPath "config/runbooks/RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001.yaml"
Copy-RepoPath "config/runbooks/RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-INVESTEC-PB-SECRET-PROVISION-001.yaml"
Copy-RepoPath "config/runbooks/RB-TYGENPAY-TENANT-ONBOARD-001.yaml"
Copy-RepoPath "config/runbooks/RB-KOREBANK-SITE-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-KORENET-CLOUD-M365-SIGNIN-001.yaml"
Copy-RepoPath "config/runbooks/RB-PORTAL-PACK-AUTH-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001.yaml"
Copy-RepoPath "config/runbooks/RB-EIB-TENANT-DNS-001.yaml"
Copy-RepoPath "config/runbooks/RB-WILDCARD-TLS-REFRESH-001.yaml"
Copy-RepoPath "deploy/k8s/korenet-platform.yaml"
Copy-RepoPath "deploy/k8s/korenet-vip-cloud-ingress.yaml"
Copy-RepoPath "deploy/k8s/tier-one-trading/deployment.yaml"
Copy-RepoPath "docs/runbooks/RB-PLATFORM-ROLLOUT-001.yaml"
Copy-RepoPath "docs/runbooks/registration/QUORUM_REQUEST_RB-INVESTEC-PB-SECRET-PROVISION-001.json"
Copy-RepoPath "services/benjii-prime/ingress.yaml"
Copy-RepoPath "services/search-events/searchevents/pipeline-project-discovery-catalog.json"

# Dockerfile COPY sources added by the estate-deploy wave and fleet k8s wave;
# parity-guarded by tests/test_stage_runbook_executor_ps1_parity.py.
Copy-RepoPath "Scripts/rb_estate_deploy_wave_001.py"
Copy-RepoPath "config/runbooks/RB-ESTATE-DEPLOY-WAVE-001.yaml"
Copy-RepoPath "services/bank-node/k8s.yaml"
Copy-RepoPath "services/fnb-agent-node/k8s.yaml"
Copy-RepoPath "services/fnb-qa-harness/k8s.yaml"
Copy-RepoPath "services/korekyc-register-sync/k8s.yaml"
Copy-RepoPath "services/koreone-chip/schema" -Recurse
Copy-RepoPath "services/payment-confirmation-fabric/k8s.yaml"
Copy-RepoPath "services/swift-gpi-oracle/k8s.yaml"
Copy-RepoPath "CardManagementPortal.Module/k8s.yaml"
Copy-RepoPath "CredentialLifecycle.Host/k8s.yaml"
Copy-RepoPath "FX.Module/k8s.yaml"
Copy-RepoPath "GBCC.PerBankAutomation.Module/k8s.yaml"
Copy-RepoPath "KoreNet.StripeWebhook/k8s.yaml"
Copy-RepoPath "SentinelWebApi/k8s.yaml"
Copy-RepoPath "SentinelWebApp/k8s.yaml"
Copy-RepoPath "Infrastructure/helm/KoreNet-umbrella" -Recurse
# The Dockerfile COPYs the umbrella under the lowercase path
# "Infrastructure/helm/korenet-umbrella" (case-sensitive in the ACR build
# context); the repo directory is "KoreNet-umbrella". Rename the staged
# copy to lowercase — a copy-alias cannot work because Windows path casing
# is case-insensitive, so the tar would still pack the original spelling.
$stagedUmbrella = Join-Path $StageRoot "Infrastructure/helm/KoreNet-umbrella"
if (Test-Path $stagedUmbrella) {
    Get-ChildItem -Path $stagedUmbrella -Recurse -Force |
        ForEach-Object { $_.Attributes = $_.Attributes -band (-bnot [IO.FileAttributes]::ReadOnly) }
    $stagetmp = Join-Path $StageRoot "Infrastructure/helm/korenet-umbrella-stagetmp"
    for ($attempt = 0; $attempt -lt 5; $attempt++) {
        try {
            if (Test-Path $stagedUmbrella) {
                Rename-Item $stagedUmbrella "korenet-umbrella-stagetmp" -ErrorAction Stop
            }
            Rename-Item $stagetmp "korenet-umbrella" -ErrorAction Stop
            break
        } catch {
            if ($attempt -eq 4) { throw }
            Start-Sleep -Milliseconds 750
        }
    }
}

# The five previously known-not-in-image script handlers are staged via
# $scriptFiles above. Universal Node Mesh allocation manifests and
# Bridge/Arena/Ledger-Live deploy artifacts verified in-process by the
# evidence-verifier dispatchers:
Copy-RepoPath "config/fleet/universal-validator-regional-allocation.omegafinal.json"
Copy-RepoPath "config/fleet/universal-core-regional-allocation.omegafinal.json"
Copy-RepoPath "config/runbooks/RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001.yaml"
Copy-RepoPath "db/azure-sql/030_bridge_arena_ledgerlive.sql"
Copy-RepoPath "services/continental-bridge/k8s.yaml"
Copy-RepoPath "services/arena/k8s.yaml"
Copy-RepoPath "manifests/continental-bridge.desired-state.json"
Copy-RepoPath "manifests/arena.desired-state.json"
Copy-RepoPath "manifests/ledger-live-bridge.desired-state.json"

# RB-ETERNAL-SEAL-001 durable seal handler + spec + its MSSQL client helper
# (Dockerfile COPYs landed in 31864aa9ca without stager entries).
Copy-RepoPath "Scripts/rb_eternal_seal_001.py"
Copy-RepoPath "Scripts/korenet_mssql.py"
Copy-RepoPath "config/runbooks/RB-ETERNAL-SEAL-001.yaml"

# RB-ETHEREUM-STACK-VERIFY-001 ethereum stack verification handler + spec
Copy-RepoPath "Scripts/rb_ethereum_stack_verify_001.py"
Copy-RepoPath "config/runbooks/RB-ETHEREUM-STACK-VERIFY-001.yaml"

# RB-TRUELAYER-PAYMENT-INITIATE-001 handler + spec + credential mounts
Copy-RepoPath "Scripts/rb_truelayer_payment_initiate_001.py"
Copy-RepoPath "config/runbooks/rb-truelayer-payment-initiate-001.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/truelayer-payment-initiate-secretproviderclass.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/truelayer-payment-initiate-deployment-patch.yaml"

# RB-ABNAMRO-SWIFT-INITIATE-001 — real handler (pain.001 build + mTLS
# transport; live leg fails closed until the bank-issued cert is provisioned),
# its spec, and the credential mount manifests (patch is applied only once the
# bank-issued PFX exists in the vault).
Copy-RepoPath "Scripts/rb_abnamro_swift_initiate_001.py"
Copy-RepoPath "config/runbooks/rb-abnamro-swift-initiate-001.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/abnamro-swift-initiate-secretproviderclass.yaml"
Copy-RepoPath "deploy/k8s/mcp-runbook-executor/abnamro-swift-initiate-deployment-patch.yaml"

# Tenant-onboard and diagnostic rollout handlers + specs + tenant manifests
Copy-RepoPath "Scripts/rb_tyganpay_tenant_onboard_001.py"
Copy-RepoPath "deploy/k8s/tyganpay-tenant.yaml"
Copy-RepoPath "config/runbooks/RB-TYGANPAY-TENANT-ONBOARD-001.yaml"
Copy-RepoPath "Scripts/rb_ttouch_tenant_onboard_001.py"
Copy-RepoPath "deploy/k8s/ttouch-tenant.yaml"
Copy-RepoPath "config/runbooks/RB-TTOUCH-TENANT-ONBOARD-001.yaml"
Copy-RepoPath "Scripts/rb_chat_gateway_rollout_001.py"
Copy-RepoPath "config/runbooks/RB-CHAT-GATEWAY-ROLLOUT-001.yaml"
Copy-RepoPath "Scripts/rb_gadget_portal_rollout_001.py"
Copy-RepoPath "config/runbooks/RB-GADGET-PORTAL-ROLLOUT-001.yaml"
Copy-RepoPath "Scripts/rb_gadget_audit_backends_repair_001.py"
Copy-RepoPath "config/runbooks/RB-GADGET-AUDIT-BACKENDS-REPAIR-001.yaml"
Copy-RepoPath "config/runbooks/RB-GADGET-AUDIT-READ-PREREQUISITES-001.yaml"
Copy-RepoPath "Scripts/rb_gadget_audit_read_prerequisites_001.py"
Copy-RepoPath "Scripts/rb_investec_pb_diagnostic_rollout_001.py"
Copy-RepoPath "config/runbooks/RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001.yaml"
Copy-RepoPath "config/releases/investec-pb-diagnostic.v1.json"
# The Dockerfile assembles its runtime payload by replaying
# runtime-payload-manifest.txt over a virtual payload-context/ dir (70b99662e1).
# Materialize it from the manifest's src column, mirroring
# Scripts/deploy/stage_runbook_executor_context.py::stage_payload_context.
$PayloadManifest = "Tools/runbook-executor/runtime-payload-manifest.txt"
Copy-RepoPath $PayloadManifest
$PayloadRoot = Join-Path $StageRoot "payload-context"
foreach ($line in Get-Content -LiteralPath (Join-Path $RepoRoot $PayloadManifest) -Encoding utf8) {
    if (-not $line.Trim()) { continue }
    $src = $line.Split('|', 2)[0].Trim()
    if ([System.IO.Path]::IsPathRooted($src) -or ($src -split '[\\/]') -contains '..') {
        throw "Unsafe payload manifest source: $src"
    }
    $source = Join-Path $RepoRoot $src
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "Payload manifest source is not a file: $src"
    }
    $dest = Join-Path $PayloadRoot $src
    $destParent = Split-Path $dest -Parent
    if (-not (Test-Path -LiteralPath $destParent)) {
        New-Item -ItemType Directory -Path $destParent -Force | Out-Null
    }
    Copy-Item -LiteralPath $source -Destination $dest -Force
}

Write-Output $StageRoot
