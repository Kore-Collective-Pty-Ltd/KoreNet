# Stage 1: Build
FROM node:20-alpine AS builder
WORKDIR /app
# Increase Node.js heap for TypeScript compilation with large dep trees
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY Tools/runbook-executor/package*.json ./
RUN npm ci --ignore-scripts
COPY Tools/runbook-executor/tsconfig.json ./
COPY Tools/runbook-executor/src/ ./src/
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS redis-verifier-build
WORKDIR /redis-verifier
COPY Tools/runbook-executor/runtime/RedisVerifier/RedisVerifier.csproj ./
RUN dotnet restore -r linux-x64
COPY Tools/runbook-executor/runtime/RedisVerifier/Program.cs ./
RUN dotnet publish -c Release -r linux-x64 --self-contained true --no-restore -o /redis-publish

# kubelogin ships no release newer than v0.2.19, whose published binary links a Go stdlib
# carrying 9 HIGH findings. Rebuilding the same released commit on a current toolchain
# clears them; the commit pin replaces the published-checksum check the download had.
FROM golang:1.26 AS kubelogin-build
ARG KUBELOGIN_VERSION=v0.2.19
ARG KUBELOGIN_COMMIT=a9b10fbf8422f0c5b687eb58f26d7995f2fe206d
ENV GOFLAGS=-buildvcs=false
RUN git clone --depth 1 --branch "${KUBELOGIN_VERSION}" https://github.com/Azure/kubelogin /src \
  && test "$(git -C /src rev-parse HEAD)" = "${KUBELOGIN_COMMIT}" \
  && cd /src \
  && CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -o /out/kubelogin .

# Assemble late runtime assets across independent low-depth scratch stages
# (each FROM scratch resets the graph-driver layer-depth counter; a single
# stage hit "max depth exceeded" once this crossed ~130 individual COPY
# layers, so new files are added to whichever stage below has headroom).
FROM scratch AS runtime-payload
WORKDIR /payload
COPY Scripts/rb_benjii_sentinel_events_sender_001.py ./Scripts/rb_benjii_sentinel_events_sender_001.py
COPY config/runbooks/RB-BENJII-SENTINEL-EVENTS-SENDER-001.yaml ./config/runbooks/RB-BENJII-SENTINEL-EVENTS-SENDER-001.yaml
COPY Scripts/rb_pipeline_rollout_001.py Scripts/rb_bob_mcp_agent_catalog_deploy_001.py ./Scripts/
COPY config/runbooks/RB-PIPELINE-ROLLOUT-001.yaml ./config/runbooks/RB-PIPELINE-ROLLOUT-001.yaml
COPY config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml ./config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml
COPY services/korepipeline/k8s.yaml services/korepipeline/ingress.yaml ./services/korepipeline/
COPY MSTeamsNotification.Module/TeamsAgentManifests/production_zips/hardkore-team-copilot-manifest-v90014.0.0.zip MSTeamsNotification.Module/TeamsAgentManifests/production_zips/copilot-prime-copilot-manifest-v90014.0.0.zip MSTeamsNotification.Module/TeamsAgentManifests/production_zips/benjii-prime-copilot-manifest-v90014.0.0.zip ./MSTeamsNotification.Module/TeamsAgentManifests/production_zips/
COPY Tools/runbook-executor/runtime/executor-persistence.mssql.sql ./runtime/executor-persistence.mssql.sql
COPY Tools/runbook-executor/ledger-freeze.sql ./ledger-freeze.sql
COPY config/runbooks/RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001.yaml ./config/runbooks/RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001.yaml
COPY config/runbooks/RB-FABRICDB-ORCHESTRATION-001.yaml ./config/runbooks/RB-FABRICDB-ORCHESTRATION-001.yaml
COPY config/runbooks/RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001.yaml ./config/runbooks/RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001.yaml
COPY config/runbooks/RB-FNB-SYNC-PREREQUISITES-001.yaml ./config/runbooks/RB-FNB-SYNC-PREREQUISITES-001.yaml
COPY config/runbooks/RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001.yaml ./config/runbooks/RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001.yaml
COPY config/runbooks/RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001.yaml ./config/runbooks/RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001.yaml
COPY Tools/runbook-executor/public/thorium/ ./public/thorium/
COPY config/runbooks/rb-fnb-bw-maiden-zar1-eft-trial-001.yaml ./config/runbooks/rb-fnb-bw-maiden-zar1-eft-trial-001.yaml
COPY config/runbooks/RB-FNB-THORIUM-EFT-001.yaml ./config/runbooks/RB-FNB-THORIUM-EFT-001.yaml
COPY config/runbooks/RB-FNB-THORIUM-ACTIVATION-001.yaml ./config/runbooks/RB-FNB-THORIUM-ACTIVATION-001.yaml
COPY config/runbooks/RB-FNB-R1-ACTIVATION-001.yaml ./config/runbooks/RB-FNB-R1-ACTIVATION-001.yaml
COPY config/runbooks/RB-TEAMS-R1-REVIEW-RELEASE-001.yaml ./config/runbooks/RB-TEAMS-R1-REVIEW-RELEASE-001.yaml
COPY Fabric.Data/Migrations/20260914_TeamsApprovalDurability.sql ./Fabric.Data/Migrations/20260914_TeamsApprovalDurability.sql
COPY deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml ./deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml
COPY KoreOracle.Module/k8s.yaml ./KoreOracle.Module/k8s.yaml
COPY deploy/k8s/mcp-koreoracle/configmap.yaml ./deploy/k8s/mcp-koreoracle/configmap.yaml
COPY deploy/k8s/mcp-koreoracle/deployment.yaml ./deploy/k8s/mcp-koreoracle/deployment.yaml
COPY deploy/k8s/mcp-koreoracle/service.yaml ./deploy/k8s/mcp-koreoracle/service.yaml
COPY Scripts/rb_tygenpay_tenant_onboard_001.py ./Scripts/rb_tygenpay_tenant_onboard_001.py
COPY Scripts/rb_matilda_onboarding_001.py ./Scripts/rb_matilda_onboarding_001.py
COPY config/runbooks/RB-MATILDA-TENANT-PROVISION-001.yaml config/runbooks/RB-MATILDA-WELCOME-PUBLISH-001.yaml ./config/runbooks/
COPY deliverables/matilda/KoreNation_Matilda_Melanie_Welcome_Pack_20260910T011955Z.zip ./deliverables/matilda/KoreNation_Matilda_Melanie_Welcome_Pack_20260910T011955Z.zip
COPY deploy/k8s/tygenpay-tenant.yaml ./deploy/k8s/tygenpay-tenant.yaml
COPY config/runbooks/RB-TYGENPAY-TENANT-ONBOARD-001.yaml ./config/runbooks/RB-TYGENPAY-TENANT-ONBOARD-001.yaml
COPY Scripts/rb_bank_vault_create_001.py ./Scripts/rb_bank_vault_create_001.py
COPY config/runbooks/RB-BANK-VAULT-CREATE-001.yaml ./config/runbooks/RB-BANK-VAULT-CREATE-001.yaml
COPY config/runbooks/RB-KOREOPS-READONLY-ROLLOUT-001.yaml ./config/runbooks/RB-KOREOPS-READONLY-ROLLOUT-001.yaml
COPY config/runbooks/RB-EXECUTOR-PNR-DNS-REPAIR-001.yaml ./config/runbooks/RB-EXECUTOR-PNR-DNS-REPAIR-001.yaml
COPY config/runbooks/RB-KOREOPS-CREDENTIAL-PROVISION-001.yaml ./config/runbooks/RB-KOREOPS-CREDENTIAL-PROVISION-001.yaml
# Whole directory in one layer: RB-BANK-VAULT-CREATE-001 refuses to create a vault
# that no declaration here names, so the declarations must ship with the executor.
COPY config/vaults/ ./config/vaults/
COPY config/releases/omega-control-plane-production.v1.yaml ./config/releases/omega-control-plane-production.v1.yaml
COPY korenet_infrastructure/__init__.py ./korenet_infrastructure/__init__.py
COPY korenet_infrastructure/sovereign/__init__.py ./korenet_infrastructure/sovereign/__init__.py
COPY korenet_infrastructure/sovereign/standard_bank_h2h_orchestrator.py ./korenet_infrastructure/sovereign/standard_bank_h2h_orchestrator.py
COPY korenet_infrastructure/sovereign/fourone7_standard_bank_h2h_dispatch.py ./korenet_infrastructure/sovereign/fourone7_standard_bank_h2h_dispatch.py
COPY korenet_infrastructure/sovereign/fourone7_live_swift_dispatch.py ./korenet_infrastructure/sovereign/fourone7_live_swift_dispatch.py
COPY korenet_infrastructure/sovereign/_evidence.py ./korenet_infrastructure/sovereign/_evidence.py
COPY korenet_infrastructure/sovereign/koreid_service.py ./korenet_infrastructure/sovereign/koreid_service.py
COPY Tools/runbook-executor/runtime/python-package/services-init.py ./korenet_infrastructure/services/__init__.py
COPY korenet_infrastructure/services/scaffold_persistence.py ./korenet_infrastructure/services/scaffold_persistence.py
COPY korenet_infrastructure/services/scaffold_redis_cache.py ./korenet_infrastructure/services/scaffold_redis_cache.py
COPY korenet_infrastructure/persistence/__init__.py ./korenet_infrastructure/persistence/__init__.py
COPY korenet_infrastructure/persistence/sql_database.py ./korenet_infrastructure/persistence/sql_database.py
COPY korenet_infrastructure/persistence/sync_ledger_schema.py ./korenet_infrastructure/persistence/sync_ledger_schema.py
COPY Tools/runbook-executor/runtime/python-package/middleware-init.py ./korenet_infrastructure/middleware/__init__.py
COPY korenet_infrastructure/middleware/event_bus_singleton.py ./korenet_infrastructure/middleware/event_bus_singleton.py
COPY symbolic/core/koreid_display_service.py ./symbolic/core/koreid_display_service.py
COPY execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py ./execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py
COPY kore_lick_key_shim.py ./kore_lick_key_shim.py
COPY generate_superadmin_jwt_token.py ./generate_superadmin_jwt_token.py
COPY Scripts/rb_control_planes_rollout_001.py ./Scripts/rb_control_planes_rollout_001.py
COPY deploy/k8s/korenet-platform.yaml ./deploy/k8s/korenet-platform.yaml
COPY Infrastructure/helm/releases/watchdog.yaml ./Infrastructure/helm/releases/watchdog.yaml
COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/Chart.yaml ./Infrastructure/helm/korenet-umbrella/charts/watchdog/Chart.yaml
COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/values.yaml ./Infrastructure/helm/korenet-umbrella/charts/watchdog/values.yaml
COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/_helpers.tpl ./Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/_helpers.tpl
COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/deployment.yaml ./Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/deployment.yaml
COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/ingress.yaml ./Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/ingress.yaml
COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/service.yaml ./Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/service.yaml
COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/serviceaccount.yaml ./Infrastructure/helm/korenet-umbrella/charts/watchdog/templates/serviceaccount.yaml
COPY docs/runbooks/RB-PLATFORM-ROLLOUT-001.yaml ./docs/runbooks/RB-PLATFORM-ROLLOUT-001.yaml
COPY Scripts/rb_korebank_site_rollout_001.py ./Scripts/rb_korebank_site_rollout_001.py
COPY Scripts/rb_korekyc_entra_registration_001.py ./Scripts/rb_korekyc_entra_registration_001.py
COPY Scripts/rb_paylockx_site_deploy_001.py ./Scripts/rb_paylockx_site_deploy_001.py
COPY config/runbooks/RB-KOREKYC-ENTRA-REGISTRATION-001.yaml ./config/runbooks/RB-KOREKYC-ENTRA-REGISTRATION-001.yaml
COPY config/runbooks/RB-KOREBANK-SITE-ROLLOUT-001.yaml ./config/runbooks/RB-KOREBANK-SITE-ROLLOUT-001.yaml
COPY config/runbooks/RB-KORENET-MANAGED-DB-SECRET-SYNC-001.yaml ./config/runbooks/RB-KORENET-MANAGED-DB-SECRET-SYNC-001.yaml
COPY config/runbooks/RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001.yaml ./config/runbooks/RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001.yaml
COPY config/runbooks/RB-CARD-MANAGER-GRAPH-REPAIR-001.yaml ./config/runbooks/RB-CARD-MANAGER-GRAPH-REPAIR-001.yaml
COPY config/runbooks/RB-SENTINEL-RECOVERY-001.yaml ./config/runbooks/RB-SENTINEL-RECOVERY-001.yaml
COPY config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml ./config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml
COPY config/runbooks/RB-ARGO-RECONCILIATION-CONTROL-001.yaml ./config/runbooks/RB-ARGO-RECONCILIATION-CONTROL-001.yaml
COPY config/runbooks/RB-CRM-MAIL-SENDER-PROVISION-001.yaml ./config/runbooks/RB-CRM-MAIL-SENDER-PROVISION-001.yaml
COPY config/runbooks/RB-WILDCARD-TLS-REFRESH-001.yaml ./config/runbooks/RB-WILDCARD-TLS-REFRESH-001.yaml
COPY Scripts/rb_portal_pack_auth_rollout_001.py ./Scripts/rb_portal_pack_auth_rollout_001.py
COPY config/runbooks/RB-PORTAL-PACK-AUTH-ROLLOUT-001.yaml ./config/runbooks/RB-PORTAL-PACK-AUTH-ROLLOUT-001.yaml
COPY Scripts/rb_fleet_image_convergence_777_001.py ./Scripts/rb_fleet_image_convergence_777_001.py
COPY config/runbooks/RB-FLEET-IMAGE-CONVERGENCE-777-001.yaml ./config/runbooks/RB-FLEET-IMAGE-CONVERGENCE-777-001.yaml
COPY config/runbooks/RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001.yaml ./config/runbooks/RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001.yaml
COPY config/fleet/image-digests-77.7.7.json ./config/fleet/image-digests-77.7.7.json
COPY Scripts/rb_emirates_tenant_portal_rollout_001.py ./Scripts/rb_emirates_tenant_portal_rollout_001.py
COPY config/runbooks/RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001.yaml ./config/runbooks/RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001.yaml
COPY config/runbooks/RB-EIB-TENANT-DNS-001.yaml ./config/runbooks/RB-EIB-TENANT-DNS-001.yaml
COPY Scripts/rb_argo_appset_multicluster_release_001.py ./Scripts/rb_argo_appset_multicluster_release_001.py

FROM scratch AS runtime-payload-2
WORKDIR /payload
COPY Scripts/rb_inspectorgadget_rollout_001.py ./Scripts/rb_inspectorgadget_rollout_001.py
COPY config/runbooks/RB-INSPECTORGADGET-ROLLOUT-001.yaml ./config/runbooks/RB-INSPECTORGADGET-ROLLOUT-001.yaml
COPY Scripts/rb_mcp_redis_rollout_001.py ./Scripts/rb_mcp_redis_rollout_001.py
COPY config/runbooks/RB-MCP-REDIS-ROLLOUT-001.yaml ./config/runbooks/RB-MCP-REDIS-ROLLOUT-001.yaml
COPY Scripts/rb_ingress_nginx_atomic_rollout_001.py ./Scripts/rb_ingress_nginx_atomic_rollout_001.py
COPY config/runbooks/RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml ./config/runbooks/RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml
COPY Scripts/rb_bob_executor_keyvault_mount_001.py ./Scripts/rb_bob_executor_keyvault_mount_001.py
COPY config/runbooks/RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001.yaml ./config/runbooks/RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001.yaml
COPY config/runbooks/RB-BRYAN-APPROVAL-TABLE-READER-001.yaml ./config/runbooks/RB-BRYAN-APPROVAL-TABLE-READER-001.yaml
COPY deploy/k8s/mcp-bob/executor-keyvault.proposal.yaml ./deploy/k8s/mcp-bob/executor-keyvault.proposal.yaml
COPY deploy/k8s/mcp-bob/executor-keyvault.deployment.proposal.yaml ./deploy/k8s/mcp-bob/executor-keyvault.deployment.proposal.yaml
COPY Scripts/rb_vault_ownership_backfill_001.py Scripts/rb_vault_canonical_import_001.py Scripts/rb_vault_recon_backfill_001.py Scripts/rb_admin_controlcentre_deploy_001.py Scripts/rb_kcm_host_swap_001.py Scripts/rb_crm_benjii_search_rollout_001.py Scripts/rb_korepulse_image_build_001.py Scripts/rb_korepulse_rbac_apply_001.py Scripts/rb_korepulse_rollout_001.py Scripts/rb_pregenesis_readiness_rollout_001.py Scripts/rb_journal_repair_master_vault_001.py Scripts/rb_vault_seed_journal_backfill_001.py ./Scripts/
COPY Scripts/rb_fnb_r1_binding_rbac_apply_001.py ./Scripts/rb_fnb_r1_binding_rbac_apply_001.py
COPY Scripts/pnr_preflight_check.py ./Scripts/pnr_preflight_check.py
COPY config/runbooks/RB-FNB-R1-BINDING-RBAC-APPLY-001.yaml ./config/runbooks/RB-FNB-R1-BINDING-RBAC-APPLY-001.yaml
COPY deploy/k8s/mcp-runbook-executor/rbac-fnb-r1-binding-read.yaml ./deploy/k8s/mcp-runbook-executor/rbac-fnb-r1-binding-read.yaml
COPY config/runbooks/RB-VAULT-OWNERSHIP-BACKFILL-001.yaml config/runbooks/RB-VAULT-CANONICAL-IMPORT-001.yaml config/runbooks/RB-VAULT-RECON-BACKFILL-001.yaml config/runbooks/RB-ADMIN-CONTROLCENTRE-DEPLOY-001.yaml config/runbooks/rb-kcm-host-swap-001.yaml config/runbooks/RB-KOREPULSE-IMAGE-BUILD-001.yaml config/runbooks/RB-KOREPULSE-RBAC-APPLY-001.yaml config/runbooks/RB-KOREPULSE-ROLLOUT-001.yaml config/runbooks/RB-PREGENESIS-READINESS-ROLLOUT-001.yaml ./config/runbooks/
COPY deploy/k8s/mcp-runbook-executor/rbac-korepulse-rollout.yaml ./deploy/k8s/mcp-runbook-executor/rbac-korepulse-rollout.yaml
COPY Infrastructure/helm/korenet-umbrella/charts/korepulse ./Infrastructure/helm/korenet-umbrella/charts/korepulse
COPY Scripts/rb_admin_ingress_duplicate_cleanup_001.py ./Scripts/rb_admin_ingress_duplicate_cleanup_001.py
COPY config/runbooks/RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001.yaml ./config/runbooks/RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001.yaml
COPY Scripts/rb_verify_ingress_duplicate_cleanup_001.py ./Scripts/rb_verify_ingress_duplicate_cleanup_001.py
COPY config/runbooks/RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001.yaml ./config/runbooks/RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001.yaml
COPY Scripts/rb_korebank_payroll_ingress_consolidate_001.py ./Scripts/rb_korebank_payroll_ingress_consolidate_001.py
COPY config/runbooks/RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001.yaml ./config/runbooks/RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001.yaml
COPY Scripts/rb_korebank_payroll_release_rollout_001.py ./Scripts/rb_korebank_payroll_release_rollout_001.py
COPY Scripts/rb_split_brain_converge_001.py ./Scripts/rb_split_brain_converge_001.py
COPY Scripts/rb_korebridge_image_readiness_001.py ./Scripts/rb_korebridge_image_readiness_001.py
COPY config/runbooks/RB-KOREBRIDGE-IMAGE-READINESS-001.yaml ./config/runbooks/RB-KOREBRIDGE-IMAGE-READINESS-001.yaml
COPY config/runbooks/rb-krn-split-brain-converge-001.yaml ./config/runbooks/rb-krn-split-brain-converge-001.yaml
COPY config/runbooks/RB-UMA-SPLIT-BRAIN-CONVERGE-001.yaml ./config/runbooks/RB-UMA-SPLIT-BRAIN-CONVERGE-001.yaml
COPY config/runbooks/RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001.yaml ./config/runbooks/RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001.yaml
COPY config/runbooks/RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml ./config/runbooks/RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml
COPY config/pipeline-project-domain-map.yaml ./config/pipeline-project-domain-map.yaml
COPY config/pipeline-project-one-install.json ./config/pipeline-project-one-install.json
COPY config/pipeline-project-runtime-evidence.json ./config/pipeline-project-runtime-evidence.json
COPY config/pipeline-project-operational-evidence.json ./config/pipeline-project-operational-evidence.json
COPY config/pipeline-project-registration-receipt.json ./config/pipeline-project-registration-receipt.json
COPY config/fleet/service-inventory.option3.yaml ./config/fleet/service-inventory.option3.yaml
COPY Scripts/rb_koreoracle_image_build_001.py ./Scripts/rb_koreoracle_image_build_001.py
COPY Scripts/rb_korevaults_image_build_001.py ./Scripts/rb_korevaults_image_build_001.py
COPY config/runbooks/RB-KOREORACLE-IMAGE-BUILD-001.yaml ./config/runbooks/RB-KOREORACLE-IMAGE-BUILD-001.yaml
COPY config/runbooks/RB-KOREVAULTS-IMAGE-BUILD-001.yaml ./config/runbooks/RB-KOREVAULTS-IMAGE-BUILD-001.yaml
COPY Scripts/rb_payment_reconciliation_image_build_001.py ./Scripts/rb_payment_reconciliation_image_build_001.py
COPY config/runbooks/RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml ./config/runbooks/RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml
COPY Scripts/rb_teams_approvals_image_build_001.py ./Scripts/rb_teams_approvals_image_build_001.py
COPY config/runbooks/RB-TEAMS-APPROVALS-IMAGE-BUILD-001.yaml ./config/runbooks/RB-TEAMS-APPROVALS-IMAGE-BUILD-001.yaml
COPY Scripts/rb_approval_restore_image_build_001.py ./Scripts/rb_approval_restore_image_build_001.py
COPY config/runbooks/RB-APPROVAL-RESTORE-IMAGE-BUILD-001.yaml ./config/runbooks/RB-APPROVAL-RESTORE-IMAGE-BUILD-001.yaml
COPY config/runbooks/RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001.yaml ./config/runbooks/RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001.yaml
COPY Scripts/rb_teams_approvals_messaging_repair_001.py ./Scripts/rb_teams_approvals_messaging_repair_001.py
COPY config/runbooks/RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001.yaml ./config/runbooks/RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001.yaml
COPY Scripts/rb_audit_topic_capacity_repair_001.py ./Scripts/rb_audit_topic_capacity_repair_001.py
COPY config/runbooks/RB-AUDIT-TOPIC-CAPACITY-REPAIR-001.yaml ./config/runbooks/RB-AUDIT-TOPIC-CAPACITY-REPAIR-001.yaml
COPY Scripts/rb_infrastructure_events_capacity_repair_001.py ./Scripts/rb_infrastructure_events_capacity_repair_001.py
COPY config/runbooks/RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001.yaml ./config/runbooks/RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001.yaml
COPY MSTeamsNotification.Module/Runbooks/rb_infrastructure_events_teams_dispatcher_rollout_001.py ./MSTeamsNotification.Module/Runbooks/rb_infrastructure_events_teams_dispatcher_rollout_001.py
COPY config/runbooks/RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001.yaml ./config/runbooks/RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001.yaml
COPY Scripts/rb_koreoracle_repair_001.py ./Scripts/rb_koreoracle_repair_001.py
COPY Scripts/rb_microsoft_fabric_e2e_001.py ./Scripts/rb_microsoft_fabric_e2e_001.py
COPY config/runbooks/RB-MICROSOFT-FABRIC-E2E-001.yaml ./config/runbooks/RB-MICROSOFT-FABRIC-E2E-001.yaml
COPY Scripts/rb_ledgergraph_mssql_001.py ./Scripts/rb_ledgergraph_mssql_001.py
COPY config/runbooks/RB-LEDGERGRAPH-MSSQL-001.yaml ./config/runbooks/RB-LEDGERGRAPH-MSSQL-001.yaml
COPY db/migrations/2026_10_08_ledger_graph_materialization_mssql.sql ./db/migrations/2026_10_08_ledger_graph_materialization_mssql.sql
COPY Scripts/rb_crm_sql_schema_align_001.py ./Scripts/rb_crm_sql_schema_align_001.py
COPY Scripts/rb_pcf_state_schema_prepare_001.py ./Scripts/rb_pcf_state_schema_prepare_001.py
COPY config/runbooks/RB-PCF-STATE-SCHEMA-PREPARE-001.yaml ./config/runbooks/RB-PCF-STATE-SCHEMA-PREPARE-001.yaml
COPY services/payment-confirmation-fabric/pcf/migrations/20261012_operational_state_v1.sql ./services/payment-confirmation-fabric/pcf/migrations/20261012_operational_state_v1.sql
COPY config/runbooks/RB-CRM-SQL-SCHEMA-ALIGN-001.yaml ./config/runbooks/RB-CRM-SQL-SCHEMA-ALIGN-001.yaml
COPY services/crm-portal/migrations/002_crm_prod_alignment.sql ./services/crm-portal/migrations/002_crm_prod_alignment.sql
COPY services/crm-portal/migrations/004_crm_pnr_go_live_anchor.sql ./services/crm-portal/migrations/004_crm_pnr_go_live_anchor.sql
COPY services/crm-portal/migrations/005_crm_oauth_ephemera.sql ./services/crm-portal/migrations/005_crm_oauth_ephemera.sql
COPY Scripts/rb_crm_sql_cutover_resync_001.py ./Scripts/rb_crm_sql_cutover_resync_001.py
COPY config/runbooks/RB-CRM-SQL-CUTOVER-RESYNC-001.yaml ./config/runbooks/RB-CRM-SQL-CUTOVER-RESYNC-001.yaml
COPY services/crm-portal/tools/crm_parity.py ./services/crm-portal/tools/crm_parity.py
COPY services/crm-portal/main_schema.py ./services/crm-portal/main_schema.py
COPY services/crm-portal/main_schema_contract.json ./services/crm-portal/main_schema_contract.json
COPY services/crm-portal/import_preflight.py ./services/crm-portal/import_preflight.py
COPY services/crm-portal/import_source_queries.py ./services/crm-portal/import_source_queries.py
COPY services/crm-portal/sqlserver_store.py ./services/crm-portal/sqlserver_store.py
COPY infra/microsoft-fabric-integration/main.bicep ./infra/microsoft-fabric-integration/main.bicep
COPY infra/microsoft-fabric-integration/main.bicepparam ./infra/microsoft-fabric-integration/main.bicepparam
COPY infra/microsoft-fabric-integration/main.json ./infra/microsoft-fabric-integration/main.json
COPY MicrosoftFabric.Integration.Module/k8s.yaml ./MicrosoftFabric.Integration.Module/k8s.yaml
COPY Scripts/rb_benjii_dashboard_rollout_001.py ./Scripts/rb_benjii_dashboard_rollout_001.py
COPY deploy/k8s/globalpipelines/deployment.yaml ./deploy/k8s/globalpipelines/deployment.yaml
COPY services/koretreasury/k8s.yaml ./services/koretreasury/k8s.yaml
COPY deploy/omega10/treasury-os/k8s.yaml ./deploy/omega10/treasury-os/k8s.yaml
COPY Scripts/rb_omegafinal_product_fabric_deploy_001.py ./Scripts/rb_omegafinal_product_fabric_deploy_001.py
COPY config/runbooks/RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001.yaml ./config/runbooks/RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001.yaml
COPY Scripts/rb_omegafinal_product_fabric_consumers_rollout_001.py ./Scripts/rb_omegafinal_product_fabric_consumers_rollout_001.py
COPY config/runbooks/RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001.yaml ./config/runbooks/RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001.yaml
COPY services/shared/omegafinal_product_fabric.v1.json ./services/shared/omegafinal_product_fabric.v1.json
COPY Scripts/rb_emirates_tenant_ingress_rollout_001.py ./Scripts/rb_emirates_tenant_ingress_rollout_001.py
COPY Infrastructure/k8s/korenet-portal/ingress.yaml ./Infrastructure/k8s/korenet-portal/ingress.yaml
COPY config/runbooks/RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001.yaml ./config/runbooks/RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001.yaml
COPY Scripts/rb_fnb_edge_deploy_001.py ./Scripts/rb_fnb_edge_deploy_001.py
COPY services/fnb-edge/k8s.yaml ./services/fnb-edge/k8s.yaml
COPY config/runbooks/RB-FNB-EDGE-DEPLOY-001.yaml ./config/runbooks/RB-FNB-EDGE-DEPLOY-001.yaml
COPY Scripts/rb_estate_deploy_wave_001.py ./Scripts/rb_estate_deploy_wave_001.py
COPY config/runbooks/RB-ESTATE-DEPLOY-WAVE-001.yaml ./config/runbooks/RB-ESTATE-DEPLOY-WAVE-001.yaml
COPY services/bank-node/k8s.yaml ./services/bank-node/k8s.yaml
COPY services/fnb-agent-node/k8s.yaml ./services/fnb-agent-node/k8s.yaml
COPY services/fnb-qa-harness/k8s.yaml ./services/fnb-qa-harness/k8s.yaml
COPY services/korekyc-register-sync/k8s.yaml ./services/korekyc-register-sync/k8s.yaml
COPY services/payment-confirmation-fabric/k8s.yaml ./services/payment-confirmation-fabric/k8s.yaml
COPY services/swift-gpi-oracle/k8s.yaml ./services/swift-gpi-oracle/k8s.yaml
COPY CardManagementPortal.Module/k8s.yaml ./CardManagementPortal.Module/k8s.yaml
COPY CredentialLifecycle.Host/k8s.yaml ./CredentialLifecycle.Host/k8s.yaml
COPY FX.Module/k8s.yaml ./FX.Module/k8s.yaml
COPY GBCC.PerBankAutomation.Module/k8s.yaml ./GBCC.PerBankAutomation.Module/k8s.yaml
COPY KoreNet.StripeWebhook/k8s.yaml ./KoreNet.StripeWebhook/k8s.yaml
COPY SentinelWebApi/k8s.yaml ./SentinelWebApi/k8s.yaml
COPY SentinelWebApp/k8s.yaml ./SentinelWebApp/k8s.yaml

FROM scratch AS runtime-payload-3
COPY config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml /payload/config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml
WORKDIR /payload
COPY config/runbooks/rb-ncd-sidecar-port-repair-001.yaml ./config/runbooks/rb-ncd-sidecar-port-repair-001.yaml
COPY config/runbooks/rb-ncd-portal-statefulset-rollout-001.yaml ./config/runbooks/rb-ncd-portal-statefulset-rollout-001.yaml
COPY Scripts/operations/export_executor_evidence.py ./Scripts/operations/export_executor_evidence.py
COPY Scripts/rb_pipeline_treasury_init_001.py Scripts/rb_vault_attribute_confirmed_credit_001.py ./Scripts/
COPY config/treasury/treasury-accounts-global.yaml config/treasury/pipeline-project-treasury.proposal.yaml ./config/treasury/
COPY Scripts/sovereign_cutover_v1_runbook.py ./Scripts/sovereign_cutover_v1_runbook.py
COPY Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py ./Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py
COPY Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py ./Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py
COPY Scripts/execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py ./Scripts/execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py
COPY Scripts/execute_standard_bank_intrabank_bw_maiden_zar7777777_001.py ./Scripts/execute_standard_bank_intrabank_bw_maiden_zar7777777_001.py
COPY Scripts/execute_standard_bank_intrabank_bw_maiden_zar9500000_001.py ./Scripts/execute_standard_bank_intrabank_bw_maiden_zar9500000_001.py
COPY Scripts/execute_emergency_payroll_dispatch.py ./Scripts/execute_emergency_payroll_dispatch.py
COPY Scripts/execute_korenet_go_live_prod_001.py ./Scripts/execute_korenet_go_live_prod_001.py
COPY Scripts/execute_ingress_wave_runbook.py ./Scripts/execute_ingress_wave_runbook.py
COPY Scripts/rb_corridor_rescore_001.py ./Scripts/rb_corridor_rescore_001.py
COPY Scripts/rb_golive_remediation_validate_001.py ./Scripts/rb_golive_remediation_validate_001.py
COPY Scripts/rb_one_kore_blueprint_validate_001.py ./Scripts/rb_one_kore_blueprint_validate_001.py
COPY Scripts/rb_koreid_registry_migrate_001.py ./Scripts/rb_koreid_registry_migrate_001.py
COPY Scripts/rb_koreid_workforce_issue_001.py ./Scripts/rb_koreid_workforce_issue_001.py
COPY Scripts/rb_onboarding_backfill_purge_001.py ./Scripts/rb_onboarding_backfill_purge_001.py
COPY Scripts/rb_mcp_fleet_digest_rollout_001.py ./Scripts/rb_mcp_fleet_digest_rollout_001.py
COPY Scripts/governed_workflow_dispatch.py ./Scripts/governed_workflow_dispatch.py
COPY Scripts/rb_mcp_bob_first_deploy_001.py ./Scripts/rb_mcp_bob_first_deploy_001.py
COPY Scripts/rb_unified_memory_brain_convergence_001.py ./Scripts/rb_unified_memory_brain_convergence_001.py
COPY Scripts/rb_mcp_golive_preflight_config_repair_001.py ./Scripts/rb_mcp_golive_preflight_config_repair_001.py
COPY Scripts/rb_sa_bank_edge_images_build_001.py ./Scripts/rb_sa_bank_edge_images_build_001.py
COPY Scripts/rb_sa_bank_edge_observers_rollout_001.py ./Scripts/rb_sa_bank_edge_observers_rollout_001.py
COPY Scripts/rb_sa_bank_edge_mssql_bootstrap_001.py ./Scripts/rb_sa_bank_edge_mssql_bootstrap_001.py
COPY Scripts/rb_cbe_eswatini_edge_mssql_bootstrap_001.py ./Scripts/rb_cbe_eswatini_edge_mssql_bootstrap_001.py
COPY Scripts/rb_sbs_eswatini_edge_mssql_bootstrap_001.py ./Scripts/rb_sbs_eswatini_edge_mssql_bootstrap_001.py
COPY Scripts/rb_sa_bank_edge_mssql_infra_001.py ./Scripts/rb_sa_bank_edge_mssql_infra_001.py
COPY Scripts/rb_globalpipelines_image_build_001.py ./Scripts/rb_globalpipelines_image_build_001.py
COPY Scripts/rb_korebank_payroll_images_build_001.py ./Scripts/rb_korebank_payroll_images_build_001.py
COPY Scripts/rb_omega_control_plane_image_build_001.py ./Scripts/rb_omega_control_plane_image_build_001.py
COPY Scripts/rb_globalpipelines_rollout_001.py Scripts/rb_korevaults_rollout_001.py Scripts/rb_mtls_trust_bundle_rotate_001.py Scripts/rb_search_discovery_catalog_infra_001.py Scripts/rb_search_discovery_catalog_image_build_001.py Scripts/rb_search_discovery_catalog_rollout_001.py ./Scripts/
COPY Scripts/rb_tier_one_trading_image_build_001.py ./Scripts/rb_tier_one_trading_image_build_001.py
COPY Scripts/rb_tier_one_trading_rollout_001.py ./Scripts/rb_tier_one_trading_rollout_001.py
COPY Scripts/rb_portal_aad_callbacks_001.py ./Scripts/rb_portal_aad_callbacks_001.py
COPY Scripts/rb_crypto_browser_rollout_001.py ./Scripts/rb_crypto_browser_rollout_001.py
COPY config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml ./config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml
COPY Scripts/rb_koretradex_operational_rollout_001.py ./Scripts/rb_koretradex_operational_rollout_001.py
COPY Scripts/rb_koretradex_gitops_prepare_001.py Scripts/prepare_koretradex_gitops.py ./Scripts/
COPY config/runbooks/RB-KORETRADEX-GITOPS-PREPARE-001.yaml ./config/runbooks/RB-KORETRADEX-GITOPS-PREPARE-001.yaml
COPY Scripts/rb_korenet_cloud_m365_signin_001.py ./Scripts/rb_korenet_cloud_m365_signin_001.py
COPY Scripts/rb_approvals_portal_auth_repair_001.py ./Scripts/rb_approvals_portal_auth_repair_001.py
COPY Scripts/rb_abnamro_route_repair_001.py ./Scripts/rb_abnamro_route_repair_001.py
COPY Scripts/rb_abnamro_account_information_rollout_001.py ./Scripts/rb_abnamro_account_information_rollout_001.py
COPY Scripts/rb_omegafinal_portal_search_bulk_rollout_001.py ./Scripts/rb_omegafinal_portal_search_bulk_rollout_001.py
COPY config/runbooks/RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001.yaml ./config/runbooks/RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001.yaml
COPY Scripts/rb_treasury_mirror_image_build_001.py ./Scripts/rb_treasury_mirror_image_build_001.py
COPY Scripts/rb_treasury_mirror_rollout_001.py ./Scripts/rb_treasury_mirror_rollout_001.py
COPY Scripts/rb_ado_mcp_fleet_pipeline_setup_001.py ./Scripts/rb_ado_mcp_fleet_pipeline_setup_001.py
COPY Scripts/rb_copilot_prime_catalog_deploy_001.py ./Scripts/rb_copilot_prime_catalog_deploy_001.py
COPY Scripts/rb_bob_m365_hub_plugin_publish_001.py ./Scripts/rb_bob_m365_hub_plugin_publish_001.py
COPY Scripts/rb_bob_teams_twoway_repair_001.py ./Scripts/rb_bob_teams_twoway_repair_001.py
COPY Scripts/rb_teams_bot_callback_ingress_repair_001.py ./Scripts/rb_teams_bot_callback_ingress_repair_001.py
COPY Scripts/rb_deploy_001.py ./Scripts/rb_deploy_001.py
COPY Scripts/rb_vz_mtls_cert_reissue_001.py ./Scripts/rb_vz_mtls_cert_reissue_001.py
COPY Scripts/rb_swift_confirmation_escalation_tx_001.py ./Scripts/rb_swift_confirmation_escalation_tx_001.py
COPY Scripts/rb_rtgs_private_egress_001.py ./Scripts/rb_rtgs_private_egress_001.py
COPY config/runbooks/RB-RTGS-PRIVATE-EGRESS-001.yaml ./config/runbooks/RB-RTGS-PRIVATE-EGRESS-001.yaml
COPY infra/generated/rtgs-private-egress.json ./infra/generated/rtgs-private-egress.json
COPY infra/generated/rtgs-private-egress.prod.parameters.json ./infra/generated/rtgs-private-egress.prod.parameters.json
COPY RTGSConnector.Module/k8s.yaml ./RTGSConnector.Module/k8s.yaml
COPY Scripts/rb_bofa_prologis_edge_converge_001.py ./Scripts/rb_bofa_prologis_edge_converge_001.py
COPY Scripts/rb_standardbank_edge_letsencrypt_001.py ./Scripts/rb_standardbank_edge_letsencrypt_001.py
COPY Scripts/execute_pnr_golive_route_repair_20260612.py Scripts/rb_fnb_kore_collective_account_pair_sync_001.py Scripts/rb_all_account_unification_orchestrator_001.py ./Scripts/
FROM scratch AS runtime-payload-4
WORKDIR /payload
COPY Scripts/execute_pnr_golive_arm_20260612.py ./Scripts/execute_pnr_golive_arm_20260612.py
COPY Scripts/force_lift_liquidity_blanket_quantum_sovereign.py ./Scripts/force_lift_liquidity_blanket_quantum_sovereign.py
COPY Scripts/verify_emp001_january_payroll_runbook.py ./Scripts/verify_emp001_january_payroll_runbook.py
COPY Infrastructure/edge-nodes/terraform-mssql ./Infrastructure/edge-nodes/terraform-mssql
COPY config/runbooks/RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001.yaml ./config/runbooks/RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001.yaml
COPY config/runbooks/RB-CBE-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001.yaml ./config/runbooks/RB-CBE-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001.yaml
COPY config/runbooks/RB-SBS-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001.yaml ./config/runbooks/RB-SBS-ESWATINI-EDGE-MSSQL-BOOTSTRAP-001.yaml
COPY config/runbooks/RB-SA-BANK-EDGE-MSSQL-INFRA-001.yaml ./config/runbooks/RB-SA-BANK-EDGE-MSSQL-INFRA-001.yaml
COPY config/runbooks/RB-MICROSOFT-FABRIC-MSSQL-ROLLOUT-001.yaml ./config/runbooks/RB-MICROSOFT-FABRIC-MSSQL-ROLLOUT-001.yaml
COPY Scripts/rb_prologis_tenant_provision_001.py ./Scripts/rb_prologis_tenant_provision_001.py
COPY Scripts/rb_standardbank_credential_identity_provision_001.py ./Scripts/rb_standardbank_credential_identity_provision_001.py
COPY Scripts/rb_investec_pb_secret_provision_001.py ./Scripts/rb_investec_pb_secret_provision_001.py
COPY Scripts/issue_fleet_koreids.py ./Scripts/issue_fleet_koreids.py
COPY Scripts/rb_fnb_bw_maiden_cheque_pair_sync_001.py ./Scripts/rb_fnb_bw_maiden_cheque_pair_sync_001.py
COPY Scripts/rb_fnb_duplicate_pairing_retire_001.py ./Scripts/rb_fnb_duplicate_pairing_retire_001.py
COPY Scripts/rb_fnb_account_onboard_001.py ./Scripts/rb_fnb_account_onboard_001.py
COPY Scripts/rb_bank_pairing_nostro_classify_001.py ./Scripts/rb_bank_pairing_nostro_classify_001.py
COPY korenet_infrastructure/genesis/__init__.py ./korenet_infrastructure/genesis/__init__.py
COPY korenet_infrastructure/genesis/block07_canonical.py ./korenet_infrastructure/genesis/block07_canonical.py
COPY korenet_infrastructure/genesis/block07_sovereign_genesis_orchestrator.py ./korenet_infrastructure/genesis/block07_sovereign_genesis_orchestrator.py
COPY korenet_infrastructure/genesis/block07_signature.py ./korenet_infrastructure/genesis/block07_signature.py
COPY Scripts/rb_korenet_data_preserve_001.py ./Scripts/rb_korenet_data_preserve_001.py
COPY Scripts/rb_korechain_evidence_archive_001.py ./Scripts/rb_korechain_evidence_archive_001.py
COPY Scripts/rb_block07_sovereign_ceremony_001.py ./Scripts/rb_block07_sovereign_ceremony_001.py
COPY Scripts/rb_block07_canonical_verify_001.py ./Scripts/rb_block07_canonical_verify_001.py
COPY Scripts/rb_korechain_contract_registry_001.py ./Scripts/rb_korechain_contract_registry_001.py
COPY Scripts/rb_csrb_disbursement_001.py ./Scripts/rb_csrb_disbursement_001.py
COPY Scripts/rb_investec_kore_collective_samos_001.py ./Scripts/rb_investec_kore_collective_samos_001.py
COPY Scripts/rb_stdbank_sbsa_bw_maiden_samos_001.py ./Scripts/rb_stdbank_sbsa_bw_maiden_samos_001.py
COPY Scripts/rb_investec_capitec_kore_collective_samos_001.py ./Scripts/rb_investec_capitec_kore_collective_samos_001.py
COPY Scripts/rb_investec_fnb_bw_maiden_samos_001.py ./Scripts/rb_investec_fnb_bw_maiden_samos_001.py
COPY Scripts/rb_investec_fnb_kore_chain_zar5000_001.py ./Scripts/rb_investec_fnb_kore_chain_zar5000_001.py
COPY Scripts/rb_zar_batch_rail_dispatch_001.py ./Scripts/rb_zar_batch_rail_dispatch_001.py
COPY Scripts/rb_citi_bofa_mlg_iolta_001.py ./Scripts/rb_citi_bofa_mlg_iolta_001.py
COPY Scripts/rb_kcsa_usdt_erc20_withdraw_001.py ./Scripts/rb_kcsa_usdt_erc20_withdraw_001.py
COPY config/runbooks/rb-investec-kore-collective-zar7777777-001.yaml ./config/runbooks/rb-investec-kore-collective-zar7777777-001.yaml
COPY config/runbooks/rb-investec-sbsa-bw-maiden-zar7777777-001.yaml ./config/runbooks/rb-investec-sbsa-bw-maiden-zar7777777-001.yaml
COPY config/runbooks/rb-investec-capitec-kore-collective-zar7777777-001.yaml ./config/runbooks/rb-investec-capitec-kore-collective-zar7777777-001.yaml
COPY config/runbooks/rb-investec-fnb-bw-maiden-zar7777777-001.yaml ./config/runbooks/rb-investec-fnb-bw-maiden-zar7777777-001.yaml
COPY config/runbooks/rb-investec-fnb-kore-chain-zar5000-001.yaml ./config/runbooks/rb-investec-fnb-kore-chain-zar5000-001.yaml
COPY config/runbooks/rb-standardbank-intrabank-bw-maiden-zar9500000-001.yaml ./config/runbooks/rb-standardbank-intrabank-bw-maiden-zar9500000-001.yaml
COPY config/runbooks/rb-zar-batch-rail-dispatch-001.yaml ./config/runbooks/rb-zar-batch-rail-dispatch-001.yaml
COPY deployments/sovereign_evidence/signoffs/ZAR-7777777-77-BATCH-20261007 ./deployments/sovereign_evidence/signoffs/ZAR-7777777-77-BATCH-20261007
COPY config/runbooks/rb-citi-bofa-mlg-iolta-fedwire-usd7777777-001.yaml ./config/runbooks/rb-citi-bofa-mlg-iolta-fedwire-usd7777777-001.yaml
COPY config/runbooks/RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001.yaml ./config/runbooks/RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001.yaml
COPY config/vaults/koresafe-kore-collective-usdt-vault.yaml ./config/vaults/koresafe-kore-collective-usdt-vault.yaml
COPY Scripts/rb_korenet_omegafinal_migration_001.py ./Scripts/rb_korenet_omegafinal_migration_001.py
COPY Scripts/rb_eternal_seal_001.py ./Scripts/rb_eternal_seal_001.py
COPY config/runbooks/RB-ETERNAL-SEAL-001.yaml ./config/runbooks/RB-ETERNAL-SEAL-001.yaml
COPY Scripts/rb_ethereum_stack_verify_001.py ./Scripts/rb_ethereum_stack_verify_001.py
COPY config/runbooks/RB-ETHEREUM-STACK-VERIFY-001.yaml ./config/runbooks/RB-ETHEREUM-STACK-VERIFY-001.yaml
COPY config/runbooks/RB-KORENET-OMEGAFINAL-MIGRATION-001.yaml ./config/runbooks/RB-KORENET-OMEGAFINAL-MIGRATION-001.yaml
COPY config/runbooks/RB-FASTAPI-AUTONOMY-OMEGAFINAL-ROLLOUT-001.yaml ./config/runbooks/RB-FASTAPI-AUTONOMY-OMEGAFINAL-ROLLOUT-001.yaml
COPY config/runbooks/RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml ./config/runbooks/RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml
COPY config/runbooks/RB-OMEGA-CONTROL-PLANE-ROLLOUT-001.yaml ./config/runbooks/RB-OMEGA-CONTROL-PLANE-ROLLOUT-001.yaml
COPY config/blockchain/omegafinal-ledger-target.v1.json ./config/blockchain/omegafinal-ledger-target.v1.json
COPY config/blockchain/genesis-monetary-layers.v1.json ./config/blockchain/genesis-monetary-layers.v1.json
COPY config/blockchain/reserve-attestations.v1.json ./config/blockchain/reserve-attestations.v1.json
COPY config/blockchain/reserve-attestation-job-manifest.json ./config/blockchain/reserve-attestation-job-manifest.json
COPY config/blockchain/reserve-attestation-evidence/ ./config/blockchain/reserve-attestation-evidence/
COPY config/runbooks/RB-RESERVE-ATTESTATION-001.yaml ./config/runbooks/RB-RESERVE-ATTESTATION-001.yaml
COPY Scripts/rb_reserve_attestation_001.py ./Scripts/rb_reserve_attestation_001.py
COPY Scripts/verify_genesis_block07.py ./Scripts/verify_genesis_block07.py
COPY config/blockchain/csrb-allocation-register.v1.json ./config/blockchain/csrb-allocation-register.v1.json
COPY config/runbooks/RB-CSRB-DISBURSEMENT-001.yaml ./config/runbooks/RB-CSRB-DISBURSEMENT-001.yaml
COPY Scripts/rb_csrb_instruction_posting_001.py ./Scripts/rb_csrb_instruction_posting_001.py
COPY Scripts/rb_csrb_paired_wallet_funding_001.py ./Scripts/rb_csrb_paired_wallet_funding_001.py
COPY Scripts/post_csrb_disbursement_instructions.py ./Scripts/post_csrb_disbursement_instructions.py
COPY Scripts/korenet_cluster_keys.py ./Scripts/korenet_cluster_keys.py
COPY Scripts/korenet_mssql.py ./Scripts/korenet_mssql.py
COPY config/runbooks/RB-CSRB-INSTRUCTION-POSTING-001.yaml ./config/runbooks/RB-CSRB-INSTRUCTION-POSTING-001.yaml
COPY config/runbooks/RB-CSRB-PAIRED-WALLET-FUNDING-001.yaml ./config/runbooks/RB-CSRB-PAIRED-WALLET-FUNDING-001.yaml
COPY config/blockchain/csrb-allocation-register.v1.7-amendments.json ./config/blockchain/csrb-allocation-register.v1.7-amendments.json
COPY config/vaults/csrb-currency-vault-pairing.v1.yaml ./config/vaults/csrb-currency-vault-pairing.v1.yaml
# RB-FABRICDB-AMOUNT-MIGRATE-001 pins this artifact by SHA-256, so the image copy
# cannot silently diverge from Fabric.Data without the handler refusing to run it.
COPY Fabric.Data/Migrations/20260918000002_ShadowLedgerAmountNumeric.sql ./fabric-amount-migration.sql
COPY config/runbooks/RB-FABRICDB-AMOUNT-MIGRATE-001.yaml ./config/runbooks/RB-FABRICDB-AMOUNT-MIGRATE-001.yaml
COPY config/runbooks/RB-MCP-VERIFICATION-ROLLOUT-001.yaml ./config/runbooks/RB-MCP-VERIFICATION-ROLLOUT-001.yaml
COPY Scripts/dispatch_payroll_via_settlement.py ./Scripts/dispatch_payroll_via_settlement.py
COPY config/runbooks/rb-payroll-settlement-dispatch-001.yaml ./config/runbooks/rb-payroll-settlement-dispatch-001.yaml
COPY Scripts/rb_payroll_settlement_rows_rebuild_001.py ./Scripts/rb_payroll_settlement_rows_rebuild_001.py
COPY Scripts/rb_payroll_dual_signoff_batch_001.py ./Scripts/rb_payroll_dual_signoff_batch_001.py
COPY config/runbooks/rb-payroll-settlement-rows-rebuild-001.yaml ./config/runbooks/rb-payroll-settlement-rows-rebuild-001.yaml
COPY config/runbooks/rb-payroll-dual-signoff-batch-001.yaml ./config/runbooks/rb-payroll-dual-signoff-batch-001.yaml
COPY korenet_infrastructure/sovereign/emergency_payroll_crm.py ./korenet_infrastructure/sovereign/emergency_payroll_crm.py
COPY korenet_infrastructure/sovereign/emergency_payroll_rails.py ./korenet_infrastructure/sovereign/emergency_payroll_rails.py
COPY korenet_infrastructure/uetr.py ./korenet_infrastructure/uetr.py
COPY korenet_infrastructure/banking_rails ./korenet_infrastructure/banking_rails
COPY services/crm-portal/payroll_card_vault_policy.py ./services/crm-portal/payroll_card_vault_policy.py

# Bulk handler payload in its own scratch stage — every file copied here
# exactly once, so the stage produces no empty-diff layers (a scratch-stage
# identical-overwrite layer is what failed export with "layer does not exist").
# All registered script-backed runbooks dispatch through the generic
# SCRIPT_RUNBOOK_SCRIPTS table (src/scriptRunbookRegistry.ts); ship the whole
# Scripts/ and runbook-spec trees so every registered handler resolves in-image.
FROM scratch AS runtime-payload-bulk
WORKDIR /payload
COPY Scripts/ ./Scripts/
COPY runbooks/ ./runbooks/
COPY config/runbooks/ ./config/runbooks/
COPY services/koreone-chip/schema/V001__chip_events.sql services/koreone-chip/schema/V002__chip_event_deliveries.sql ./services/koreone-chip/schema/

# Handler payload previously copied straight into the runtime stage; kept in
# its own scratch stage so the runtime image stays well under the overlay
# layer limit. Each file is copied exactly once in this stage.
COPY config/runbooks/RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001.yaml ./config/runbooks/RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001.yaml
COPY config/runbooks/RB-QUEST-KOREBRIDGE-REPIN-001.yaml ./config/runbooks/RB-QUEST-KOREBRIDGE-REPIN-001.yaml
COPY config/runbooks/RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001.yaml ./config/runbooks/RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001.yaml
COPY config/runbooks/RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001.yaml ./config/runbooks/RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001.yaml
COPY config/runbooks/RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001.yaml ./config/runbooks/RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001.yaml
COPY config/runbooks/RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml ./config/runbooks/RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml
COPY Scripts/rb_health_restart_001.py ./Scripts/rb_health_restart_001.py
COPY config/runbooks/RB-HEALTH-RESTART-001.yaml ./config/runbooks/RB-HEALTH-RESTART-001.yaml
COPY Scripts/rb_svc_rollout_restart_001.py ./Scripts/rb_svc_rollout_restart_001.py
COPY config/runbooks/RB-SVC-ROLLOUT-RESTART-001.yaml ./config/runbooks/RB-SVC-ROLLOUT-RESTART-001.yaml
COPY Scripts/rb_teams_estate_converge_001.py ./Scripts/rb_teams_estate_converge_001.py
COPY config/runbooks/RB-TEAMS-ESTATE-CONVERGE-001.yaml ./config/runbooks/RB-TEAMS-ESTATE-CONVERGE-001.yaml
COPY Scripts/rb_watchdog_route_repair_001.py ./Scripts/rb_watchdog_route_repair_001.py
COPY config/runbooks/RB-WATCHDOG-ROUTE-REPAIR-001.yaml ./config/runbooks/RB-WATCHDOG-ROUTE-REPAIR-001.yaml
COPY Scripts/rb_svc_rollout_restart_001.py ./Scripts/rb_svc_rollout_restart_001.py
COPY config/runbooks/RB-SVC-ROLLOUT-RESTART-001.yaml ./config/runbooks/RB-SVC-ROLLOUT-RESTART-001.yaml
COPY Scripts/rb_teams_estate_converge_001.py ./Scripts/rb_teams_estate_converge_001.py
COPY config/runbooks/RB-TEAMS-ESTATE-CONVERGE-001.yaml ./config/runbooks/RB-TEAMS-ESTATE-CONVERGE-001.yaml
COPY Scripts/rb_blockchainmonitor_image_build_001.py ./Scripts/rb_blockchainmonitor_image_build_001.py
COPY config/runbooks/RB-BLOCKCHAINMONITOR-IMAGE-BUILD-001.yaml ./config/runbooks/RB-BLOCKCHAINMONITOR-IMAGE-BUILD-001.yaml
COPY Scripts/rb_escrow_image_build_001.py ./Scripts/rb_escrow_image_build_001.py
COPY config/runbooks/RB-ESCROW-IMAGE-BUILD-001.yaml ./config/runbooks/RB-ESCROW-IMAGE-BUILD-001.yaml
COPY Scripts/rb_fx_image_build_001.py ./Scripts/rb_fx_image_build_001.py
COPY config/runbooks/RB-FX-IMAGE-BUILD-001.yaml ./config/runbooks/RB-FX-IMAGE-BUILD-001.yaml
COPY Scripts/rb_missing_image_remediation_001.py ./Scripts/rb_missing_image_remediation_001.py
COPY Scripts/missing_image_remediation_worker.py ./Scripts/missing_image_remediation_worker.py
COPY config/runbooks/RB-MISSING-IMAGE-REMEDIATION-001.yaml ./config/runbooks/RB-MISSING-IMAGE-REMEDIATION-001.yaml
COPY config/releases/missing-image-remediation.v1.json ./config/releases/missing-image-remediation.v1.json
COPY config/releases/teams-approval-pod-template.v1.json ./config/releases/teams-approval-pod-template.v1.json
COPY config/releases/treasury-regional-pod-template.v1.json ./config/releases/treasury-regional-pod-template.v1.json
COPY config/runbooks/RB-MCP-SETTLEMENT-ROLLOUT-001.yaml ./config/runbooks/RB-MCP-SETTLEMENT-ROLLOUT-001.yaml
COPY config/runbooks/RB-WATCHDOG-ROLLOUT-001.yaml ./config/runbooks/RB-WATCHDOG-ROLLOUT-001.yaml
FROM scratch AS runtime-payload-5
WORKDIR /payload
COPY Scripts/rb_api_redis_read_rbac_apply_001.py ./Scripts/rb_api_redis_read_rbac_apply_001.py
COPY Scripts/rb_gadget_audit_read_prerequisites_001.py Scripts/generate_approval_envelope.py ./Scripts/
COPY config/runbooks/RB-GADGET-AUDIT-READ-PREREQUISITES-001.yaml ./config/runbooks/
COPY config/runbooks/RB-ZERO-REPLICA-PIN-SCALE-001.yaml ./config/runbooks/
COPY deploy/k8s/mcp-runbook-executor/rbac-gadget-audit-read.yaml ./deploy/k8s/mcp-runbook-executor/
COPY config/runbooks/RB-API-REDIS-READ-RBAC-APPLY-001.yaml ./config/runbooks/RB-API-REDIS-READ-RBAC-APPLY-001.yaml
COPY deploy/k8s/mcp-runbook-executor/rbac-api-redis-verification.yaml ./deploy/k8s/mcp-runbook-executor/rbac-api-redis-verification.yaml
COPY config/runbooks/RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001.yaml config/runbooks/RB-KOREVAULTS-ROLLOUT-001.yaml config/runbooks/RB-MTLS-TRUST-BUNDLE-ROTATE-001.yaml config/runbooks/RB-MCP-BOB-ROLLOUT-001.yaml ./config/runbooks/
COPY deploy/k8s/mcp-korevaults ./deploy/k8s/mcp-korevaults
COPY config/runbooks/RB-TIER-ONE-TRADING-IMAGE-BUILD-001.yaml ./config/runbooks/RB-TIER-ONE-TRADING-IMAGE-BUILD-001.yaml
COPY deploy/k8s/tier-one-trading/deployment.yaml ./deploy/k8s/tier-one-trading/deployment.yaml
COPY clients/kcm1-trading/ingress.yaml ./clients/kcm1-trading/ingress.yaml
COPY deploy/k8s/korenet-vip-cloud-ingress.yaml ./deploy/k8s/korenet-vip-cloud-ingress.yaml
COPY config/runbooks/RB-KORENET-CLOUD-M365-SIGNIN-001.yaml ./config/runbooks/RB-KORENET-CLOUD-M365-SIGNIN-001.yaml
COPY Infrastructure/k8s/abnamro-ingress.yaml ./Infrastructure/k8s/abnamro-ingress.yaml
COPY Infrastructure/k8s/abnamro-credentials-page.yaml ./Infrastructure/k8s/abnamro-credentials-page.yaml
COPY config/runbooks/RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001.yaml ./config/runbooks/RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001.yaml
COPY services/search-events/searchevents/pipeline-project-discovery-catalog.json ./services/search-events/searchevents/pipeline-project-discovery-catalog.json
COPY services/benjii-prime/ingress.yaml ./services/benjii-prime/ingress.yaml
COPY deploy/k8s/bofa-prologis-edge.yaml ./deploy/k8s/bofa-prologis-edge.yaml
COPY deploy/k8s/standardbank-edge.yaml ./deploy/k8s/standardbank-edge.yaml
COPY config/runbooks/rb-standardbank-edge-letsencrypt-001.yaml ./config/runbooks/rb-standardbank-edge-letsencrypt-001.yaml
COPY Infrastructure/apim/korenet-api-gateway/generated/main.json ./Infrastructure/apim/korenet-api-gateway/generated/main.json
COPY Infrastructure/apim/korenet-api-gateway/generated/main.prod.parameters.json ./Infrastructure/apim/korenet-api-gateway/generated/main.prod.parameters.json
COPY MSTeamsNotification.Module/TeamsAgentManifests/production_zips/bob-the-builder-copilot-manifest-v90014.0.0.zip ./MSTeamsNotification.Module/TeamsAgentManifests/production_zips/bob-the-builder-copilot-manifest-v90014.0.0.zip
COPY config/runbooks/RB-INVESTEC-PB-SECRET-PROVISION-001.yaml ./config/runbooks/RB-INVESTEC-PB-SECRET-PROVISION-001.yaml
COPY docs/runbooks/registration/QUORUM_REQUEST_RB-INVESTEC-PB-SECRET-PROVISION-001.json ./docs/runbooks/registration/QUORUM_REQUEST_RB-INVESTEC-PB-SECRET-PROVISION-001.json
COPY Infrastructure/edge-nodes/helm/korenet-edge ./Infrastructure/edge-nodes/helm/korenet-edge
COPY Infrastructure/edge-nodes/gateway ./Infrastructure/edge-nodes/gateway
COPY EdgeNode.Service ./EdgeNode.Service
COPY Tools/mcp-bank-server ./Tools/mcp-bank-server
COPY Infrastructure/edge-nodes/configs/absa.yaml ./Infrastructure/edge-nodes/configs/absa.yaml
COPY Infrastructure/edge-nodes/configs/standard_bank.yaml ./Infrastructure/edge-nodes/configs/standard_bank.yaml
COPY Infrastructure/edge-nodes/configs/fnb.yaml ./Infrastructure/edge-nodes/configs/fnb.yaml
COPY Infrastructure/edge-nodes/configs/capitec.yaml ./Infrastructure/edge-nodes/configs/capitec.yaml
COPY Infrastructure/edge-nodes/configs/investec.yaml ./Infrastructure/edge-nodes/configs/investec.yaml
COPY Infrastructure/edge-nodes/configs/nedbank.yaml ./Infrastructure/edge-nodes/configs/nedbank.yaml
COPY Infrastructure/edge-nodes/configs/bidvest.yaml ./Infrastructure/edge-nodes/configs/bidvest.yaml
COPY config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml ./config/runbooks/RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml
COPY config/runbooks/RB-SA-BANK-EDGE-IMAGES-BUILD-001.yaml ./config/runbooks/RB-SA-BANK-EDGE-IMAGES-BUILD-001.yaml
COPY _all_employees_extracted.json ./_all_employees_extracted.json
COPY infra/agent-registry/agents.yaml ./infra/agent-registry/agents.yaml
COPY execute_global_vault_sync_and_pairing_release.py ./execute_global_vault_sync_and_pairing_release.py
COPY deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json ./deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json
COPY deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json ./deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json
COPY deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json ./deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json
COPY deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json ./deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json
COPY deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar7777777/runbook_plan.json ./deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar7777777/runbook_plan.json
COPY deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar7777777/runbook_registration_request.json ./deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar7777777/runbook_registration_request.json
COPY deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar9500000/runbook_plan.json ./deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar9500000/runbook_plan.json
COPY deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar9500000/runbook_registration_request.json ./deployments/sovereign_evidence/standard_bank_intrabank_bw_maiden_zar9500000/runbook_registration_request.json
COPY deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_plan.json ./deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_plan.json
COPY deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_registration_request.json ./deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_registration_request.json
COPY deployments/sovereign_evidence/onboarding_backfill_purge_20260713/runbook_plan.json ./deployments/sovereign_evidence/onboarding_backfill_purge_20260713/runbook_plan.json
COPY deployments/sovereign_evidence/onboarding_backfill_purge_20260713/runbook_registration_request.json ./deployments/sovereign_evidence/onboarding_backfill_purge_20260713/runbook_registration_request.json
# RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE stage-12 arming handler + gate artifacts.
# The handler re-verifies every gate itself against these baked-in authority records;
# it never trusts parameter claims. All docs ship un-armed / unsigned-or-signed
# exactly as registered — the image carries evidence, not authority.
COPY Scripts/rb_master_sovereign_armable_001.py ./Scripts/rb_master_sovereign_armable_001.py
COPY docs/runbooks/RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.yaml ./docs/runbooks/RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.yaml
COPY docs/runbooks/registration/QUORUM_REQUEST_RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.json ./docs/runbooks/registration/QUORUM_REQUEST_RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.json
COPY docs/runbooks/registration/WITNESS_DECISION_LOG_RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.json ./docs/runbooks/registration/WITNESS_DECISION_LOG_RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.json
COPY docs/runbooks/tools/golive_readiness_check.py ./docs/runbooks/tools/golive_readiness_check.py
COPY docs/runbooks/tools/verify_quorum.py ./docs/runbooks/tools/verify_quorum.py
COPY docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-FULL-STACK-V1_20260629T222904Z.json ./docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-FULL-STACK-V1_20260629T222904Z.json
COPY KoreNet.API/Fleet/fleet-sovereign-control-planes.json ./KoreNet.API/Fleet/fleet-sovereign-control-planes.json
COPY Scripts/rb_unified_orch_live_enable_001.py ./Scripts/rb_unified_orch_live_enable_001.py
COPY docs/runbooks/RB-UNIFIED-ORCH-LIVE-ENABLE-001.yaml ./docs/runbooks/RB-UNIFIED-ORCH-LIVE-ENABLE-001.yaml
COPY docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-UNIFIED-ORCH-SHADOW-001_20260726T045729Z.json ./docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-UNIFIED-ORCH-SHADOW-001_20260726T045729Z.json
# RB-OMEGAFINAL-VAULT-DEMOTE-001 Stage D handler + gate artifacts.
# Same fail-closed contract as stage-12 arming: the handler re-verifies the
# Stage A verdict window, live Stage C reconciliation, and the regulator
# evidence pack itself — the image carries evidence, not authority.
COPY Scripts/rb_omegafinal_vault_demote_001.py ./Scripts/rb_omegafinal_vault_demote_001.py
COPY Scripts/omegafinal_stage_a_daily_verdict.py ./Scripts/omegafinal_stage_a_daily_verdict.py
COPY docs/runbooks/RB-OMEGAFINAL-VAULT-DEMOTE-001.yaml ./docs/runbooks/RB-OMEGAFINAL-VAULT-DEMOTE-001.yaml
COPY config/blockchain/omegafinal-vault-cutover.v1.yaml ./config/blockchain/omegafinal-vault-cutover.v1.yaml
COPY config/blockchain/genesis-monetary-layers.v2.json ./config/blockchain/genesis-monetary-layers.v2.json
COPY deployments/sovereign_evidence/stage-d-demote-evidence-pack-20260929.json ./deployments/sovereign_evidence/stage-d-demote-evidence-pack-20260929.json
COPY deployments/sovereign_evidence/stage-d-demote-evidence-pack-20260930.json ./deployments/sovereign_evidence/stage-d-demote-evidence-pack-20260930.json
COPY korenet_infrastructure/orchestration/__init__.py ./korenet_infrastructure/orchestration/__init__.py
COPY korenet_infrastructure/orchestration/sovereign_stack_unified_orchestrator.py ./korenet_infrastructure/orchestration/sovereign_stack_unified_orchestrator.py
# RB-GODMODE-ORCH-DRYVERIFY-001 / -PRODVERIFY-002 + RB-MASTER-VAULT-SYNC-001 handlers.
# Same fail-closed contract: handlers re-verify gates themselves; PRODVERIFY
# rejects dryRun and fails on stub/mock output (anti-stub guard in index.ts).
COPY Scripts/execute_godmode_autonomous_orchestrator.py ./Scripts/execute_godmode_autonomous_orchestrator.py
COPY Scripts/master_vault_hydrate_topology.py ./Scripts/master_vault_hydrate_topology.py
COPY Scripts/korenet_lick_client.py ./Scripts/korenet_lick_client.py
# RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 handler - fail-closed; live ops
# still require exact confirmation phrase + dryRun=false inside the script.
COPY Scripts/execute_customer_visible_full_stack_go_live_v1.py ./Scripts/execute_customer_visible_full_stack_go_live_v1.py
# RB-TRUELAYER-PAYMENT-INITIATE-001 handler — dryRun defaults TRUE; the live leg
# re-verifies the confirmation phrase, the kill-switch env, and the gate-issued
# executionIntentObject.authorizationReference/approvedBy before signing.
COPY Scripts/rb_truelayer_payment_initiate_001.py ./Scripts/rb_truelayer_payment_initiate_001.py
# RB-ABNAMRO-SWIFT-INITIATE-001 handler — builds the bound pain.001.001.03
# instruction and transmits over bank-issued mTLS; fails closed on absent cert.
COPY Scripts/rb_abnamro_swift_initiate_001.py ./Scripts/rb_abnamro_swift_initiate_001.py
# sovereign-liquidity-production-deploy-v1 handler + its phase scripts and the
# KoreChain deployment manifests it wires the address registry from.
COPY Scripts/execute_sovereign_liquidity_production_deploy_v1.py ./Scripts/execute_sovereign_liquidity_production_deploy_v1.py
# Tenant-onboard and diagnostic rollout handlers — gated, digest-bound, dry-run
# by default; all confirmation/approval/PNR gates unchanged.
COPY Scripts/rb_tyganpay_tenant_onboard_001.py ./Scripts/rb_tyganpay_tenant_onboard_001.py
COPY deploy/k8s/tyganpay-tenant.yaml ./deploy/k8s/tyganpay-tenant.yaml
COPY Scripts/rb_ttouch_tenant_onboard_001.py ./Scripts/rb_ttouch_tenant_onboard_001.py
COPY deploy/k8s/ttouch-tenant.yaml ./deploy/k8s/ttouch-tenant.yaml
COPY Scripts/rb_chat_gateway_rollout_001.py ./Scripts/rb_chat_gateway_rollout_001.py
COPY Scripts/rb_gadget_portal_rollout_001.py ./Scripts/rb_gadget_portal_rollout_001.py
COPY Scripts/rb_gadget_audit_backends_repair_001.py ./Scripts/rb_gadget_audit_backends_repair_001.py
COPY Scripts/rb_investec_pb_diagnostic_rollout_001.py ./Scripts/rb_investec_pb_diagnostic_rollout_001.py
COPY config/runbooks/RB-CHAT-GATEWAY-ROLLOUT-001.yaml ./config/runbooks/RB-CHAT-GATEWAY-ROLLOUT-001.yaml
COPY config/runbooks/RB-GADGET-PORTAL-ROLLOUT-001.yaml ./config/runbooks/RB-GADGET-PORTAL-ROLLOUT-001.yaml
COPY config/runbooks/RB-GADGET-AUDIT-BACKENDS-REPAIR-001.yaml ./config/runbooks/RB-GADGET-AUDIT-BACKENDS-REPAIR-001.yaml
COPY config/runbooks/RB-GADGET-AUDIT-READ-PREREQUISITES-001.yaml ./config/runbooks/RB-GADGET-AUDIT-READ-PREREQUISITES-001.yaml
COPY config/runbooks/RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001.yaml ./config/runbooks/RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001.yaml
COPY config/runbooks/RB-TYGANPAY-TENANT-ONBOARD-001.yaml ./config/runbooks/RB-TYGANPAY-TENANT-ONBOARD-001.yaml
COPY config/runbooks/RB-TTOUCH-TENANT-ONBOARD-001.yaml ./config/runbooks/RB-TTOUCH-TENANT-ONBOARD-001.yaml
COPY config/runbooks/RB-PCF-PRESERVATION-STORAGE-PROVISION-001.yaml ./config/runbooks/RB-PCF-PRESERVATION-STORAGE-PROVISION-001.yaml
COPY config/releases/investec-pb-diagnostic.v1.json ./config/releases/investec-pb-diagnostic.v1.json
COPY docs/treasury/sovereign-liquidity/scripts/ ./docs/treasury/sovereign-liquidity/scripts/
COPY Infrastructure/helm/korenet-umbrella/ ./Infrastructure/helm/korenet-umbrella/
COPY KoreNet.Blockchain/deployments/korechain-production-20260611.json ./KoreNet.Blockchain/deployments/korechain-production-20260611.json
COPY KoreNet.Blockchain/deployments/lockmint-bridge-korechain.json ./KoreNet.Blockchain/deployments/lockmint-bridge-korechain.json
COPY KoreNet.Blockchain/deployments/korebtc-bridge-korechain.json ./KoreNet.Blockchain/deployments/korebtc-bridge-korechain.json
# Remaining registered script handlers — copied in so every executable runbook
# resolves a real handler in the image. Gating posture is unchanged: exact
# confirmation phrase + RS256 approval envelope + PNR preflight still gate
# every one of these before a single line runs.
COPY runbooks/RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py ./runbooks/RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py
COPY runbooks/RB-STRIPE-CARD-ISSUING-001.py ./runbooks/RB-STRIPE-CARD-ISSUING-001.py
# Universal Node Mesh allocation manifests verified by the in-process
# phase-evidence verifier (declared counts: 77 validators / 38 regions,
# 6 core groups / 42 nodes / 6 cores).
COPY config/fleet/universal-validator-regional-allocation.omegafinal.json ./config/fleet/universal-validator-regional-allocation.omegafinal.json
COPY config/fleet/universal-core-regional-allocation.omegafinal.json ./config/fleet/universal-core-regional-allocation.omegafinal.json
# Bridge/Arena/Ledger-Live rollout spec + the deploy artifacts its
# stage-evidence verifier checks for presence and digest integrity.
COPY config/runbooks/RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001.yaml ./config/runbooks/RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001.yaml
COPY db/azure-sql/030_bridge_arena_ledgerlive.sql ./db/azure-sql/030_bridge_arena_ledgerlive.sql
COPY services/continental-bridge/k8s.yaml ./services/continental-bridge/k8s.yaml
COPY services/arena/k8s.yaml ./services/arena/k8s.yaml
COPY manifests/continental-bridge.desired-state.json ./manifests/continental-bridge.desired-state.json
COPY manifests/arena.desired-state.json ./manifests/arena.desired-state.json
COPY manifests/ledger-live-bridge.desired-state.json ./manifests/ledger-live-bridge.desired-state.json

# Stage 2: Runtime
FROM node:20-bookworm-slim AS runtime
ARG SOURCE_SHA
ENV KORENET_IMAGE_SOURCE_SHA=${SOURCE_SHA}
LABEL org.opencontainers.image.source="https://github.com/korenet/korenet"
LABEL org.opencontainers.image.description="KoreNet Runbook Executor — Gated State-Change API"
LABEL org.korenet.delivery.profile="omegafinal"
LABEL org.korenet.branding.profile="omega_full"
LABEL org.korenet.brand="KoreNet"
LABEL org.korenet.sovereignty="sovereign"

ARG HELM_VERSION=v4.3.0
ARG HELM_SHA256=86584a54def73570558f66f5111cc53dfed56689637ae32c1201205d494f54fb
ARG KUBELOGIN_VERSION=v0.2.19
ARG TERRAFORM_VERSION=1.16.3
ARG TERRAFORM_SHA256=093b6ae9a2228af5029c41606bc96eb583553528aad1bfe7e0b4d62fc91e25d8

RUN apt-get -o Acquire::Retries=5 update \
  && apt-get -o Acquire::Retries=5 upgrade -y \
  && apt-get -o Acquire::Retries=5 install -y --no-install-recommends ca-certificates curl git python3 python3-pip python3-requests tar unzip wget \
  && ln -s /usr/bin/python3 /usr/local/bin/python \
  && rm -rf /var/lib/apt/lists/*
# Azure SDK for the corridor.scored publish path (RB-CORRIDOR-RESCORE-001).
# Binary wheels exist for cryptography/azure-identity so no build toolchain is
# required. --break-system-packages is needed on PEP 668 Debian Python.
RUN pip3 install --no-cache-dir --break-system-packages --quiet --progress-bar off azure-servicebus azure-identity azure-storage-blob==12.30.1 cryptography pyyaml eth-account==0.13.7 PyJWT reportlab pyodbc defusedxml==0.7.1

# Microsoft ODBC Driver for SQL Server — required by Scripts/korenet_mssql.py
# (post-cutover Azure SQL lane used by CSRB funding and the eternal seal).
RUN apt-get -o Acquire::Retries=5 update \
  && apt-get -o Acquire::Retries=5 install -y --no-install-recommends curl gnupg2 unixodbc ca-certificates \
  && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc \
    | gpg --batch --yes --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
  && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" \
    > /etc/apt/sources.list.d/mssql-release.list \
  && apt-get -o Acquire::Retries=5 update \
  && ACCEPT_EULA=Y apt-get -o Acquire::Retries=5 install -y --no-install-recommends msodbcsql18 \
  && rm -rf /var/lib/apt/lists/* \
  && python3 -c "import importlib.util; assert importlib.util.find_spec('psycopg') is None; assert importlib.util.find_spec('psycopg2') is None; import pyodbc"

RUN addgroup --system mcpgroup && adduser --system --ingroup mcpgroup mcpuser

RUN wget -qO /usr/local/bin/kubectl "https://dl.k8s.io/release/$(wget -qO- https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" \
  && chmod +x /usr/local/bin/kubectl

COPY --from=kubelogin-build /out/kubelogin /usr/local/bin/kubelogin
RUN chmod +x /usr/local/bin/kubelogin \
  && kubelogin --version

RUN wget -qO /tmp/helm.tar.gz "https://get.helm.sh/helm-${HELM_VERSION}-linux-amd64.tar.gz" \
  && echo "${HELM_SHA256}  /tmp/helm.tar.gz" | sha256sum -c - \
  && tar -xzf /tmp/helm.tar.gz -C /tmp \
  && mv /tmp/linux-amd64/helm /usr/local/bin/helm \
  && chmod +x /usr/local/bin/helm \
  && helm version --short \
  && rm -rf /tmp/helm.tar.gz /tmp/linux-amd64

RUN wget -qO /tmp/terraform.zip "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_amd64.zip" \
  && echo "${TERRAFORM_SHA256}  /tmp/terraform.zip" | sha256sum -c - \
  && unzip -q /tmp/terraform.zip -d /usr/local/bin \
  && chmod +x /usr/local/bin/terraform \
  && terraform version \
  && rm -f /tmp/terraform.zip

WORKDIR /app
COPY Tools/runbook-executor/package*.json ./
# npm is only needed to install; the runtime entrypoint is node, and npm's bundled
# dependencies are the largest remaining vulnerability source in this image.
RUN npm ci --omit=dev --ignore-scripts && npm cache clean --force \
  && rm -rf /usr/local/lib/node_modules/npm /usr/local/bin/npm /usr/local/bin/npx

COPY --from=builder /app/dist ./dist
COPY --from=redis-verifier-build /redis-publish ./redis-verifier

COPY --from=runtime-payload-5 /payload/ ./
COPY --from=runtime-payload /payload/ ./
COPY --from=runtime-payload-2 /payload/ ./
COPY --from=runtime-payload-3 /payload/ ./
COPY --from=runtime-payload-4 /payload/ ./
COPY --from=runtime-payload-bulk /payload/ ./

RUN test -s dist/index.js \
  && test -s dist/ncdSidecarRepairRunbook.js \
  && test -s dist/ncdPortalRolloutRunbook.js \
  && test -s dist/omegaFinalProductionLiveRunbookHandler.js \
  && test -s dist/omegaFinalProductionLiveRunbookController.js \
  && test -s dist/evidenceArtifact.js \
  && test -s dist/universalNodeMeshOmegaFinalRunbook.js \
  && test -s dist/mlgIoltaSovereignPayoutRunbook.js \
  && test -s dist/bridgeArenaLedgerLiveRunbook.js \
  && test -s config/runbooks/rb-ncd-sidecar-port-repair-001.yaml \
  && test -s config/runbooks/rb-ncd-portal-statefulset-rollout-001.yaml \
  && node -e "const assert = require('node:assert/strict'); const repair = require('./dist/ncdSidecarRepairRunbook'); const rollout = require('./dist/ncdPortalRolloutRunbook'); assert.equal(repair.NCD_SIDECAR_REPAIR_RUNBOOK_ID, 'RB-NCD-SIDECAR-PORT-REPAIR-001'); assert.equal(typeof repair.dispatchNcdSidecarRepairRunbook, 'function'); assert.equal(rollout.NCD_PORTAL_ROLLOUT_RUNBOOK_ID, 'RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001'); assert.equal(typeof rollout.dispatchNcdPortalRolloutRunbook, 'function'); const mesh = require('./dist/universalNodeMeshOmegaFinalRunbook'); assert.equal(mesh.UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID, 'RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001'); const iolta = require('./dist/mlgIoltaSovereignPayoutRunbook'); assert.equal(iolta.MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID, 'RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001'); const bridge = require('./dist/bridgeArenaLedgerLiveRunbook'); assert.equal(bridge.BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID, 'RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001');"

USER mcpuser

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/healthz || exit 1

CMD ["node", "dist/index.js"]
