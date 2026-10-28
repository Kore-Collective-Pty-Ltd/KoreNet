# Stage 1: Build
FROM node:20-alpine@sha256:fb4cd12c85ee03686f6af5362a0b0d56d50c58a04632e6c0fb8363f609372293 AS builder
WORKDIR /app
# Increase Node.js heap for TypeScript compilation with large dep trees
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY Tools/runbook-executor/package*.json ./
RUN npm ci --ignore-scripts
COPY Tools/runbook-executor/tsconfig.json ./
COPY Tools/runbook-executor/src/ ./src/
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:10.0@sha256:de4fe90a98845d75910b9769662465c84de1a934665c431279d1382b2bddc02b AS redis-verifier-build
WORKDIR /redis-verifier
COPY Tools/runbook-executor/runtime/RedisVerifier/RedisVerifier.csproj ./
RUN dotnet restore -r linux-x64
COPY Tools/runbook-executor/runtime/RedisVerifier/Program.cs ./
RUN dotnet publish -c Release -r linux-x64 --self-contained true --no-restore -o /redis-publish

# kubelogin ships no release newer than v0.2.19, whose published binary links a Go stdlib
# carrying 9 HIGH findings. Rebuilding the same released commit on a current toolchain
# clears them; the commit pin replaces the published-checksum check the download had.
FROM golang:1.26@sha256:672c944cfd07599b5f1bb179869270cdc94c6254e41db4d431259693cb286b82 AS kubelogin-build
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
COPY Scripts/ ./Scripts/
COPY config/ ./config/
COPY Scripts/rb_pipeline_rollout_001.py Scripts/rb_bob_mcp_agent_catalog_deploy_001.py ./Scripts/
COPY services/korepipeline/k8s.yaml services/korepipeline/ingress.yaml ./services/korepipeline/
COPY MSTeamsNotification.Module/TeamsAgentManifests/production_zips/hardkore-team-copilot-manifest-v90014.0.0.zip MSTeamsNotification.Module/TeamsAgentManifests/production_zips/copilot-prime-copilot-manifest-v90014.0.0.zip MSTeamsNotification.Module/TeamsAgentManifests/production_zips/benjii-prime-copilot-manifest-v90014.0.0.zip ./MSTeamsNotification.Module/TeamsAgentManifests/production_zips/
COPY Tools/runbook-executor/runtime/executor-persistence.mssql.sql ./runtime/executor-persistence.mssql.sql
COPY Tools/runbook-executor/ledger-freeze.sql ./ledger-freeze.sql
COPY Tools/runbook-executor/public/thorium/ ./public/thorium/
COPY Fabric.Data/ ./Fabric.Data/
COPY deploy/ ./deploy/
COPY KoreOracle.Module/ ./KoreOracle.Module/
COPY config/runbooks/RB-MATILDA-TENANT-PROVISION-001.yaml config/runbooks/RB-MATILDA-WELCOME-PUBLISH-001.yaml ./config/runbooks/
COPY deliverables/ ./deliverables/
# Whole directory in one layer: RB-BANK-VAULT-CREATE-001 refuses to create a vault
# that no declaration here names, so the declarations must ship with the executor.
COPY korenet_infrastructure/ ./korenet_infrastructure/
COPY Tools/runbook-executor/runtime/python-package/services-init.py ./korenet_infrastructure/services/__init__.py
COPY Tools/runbook-executor/runtime/python-package/middleware-init.py ./korenet_infrastructure/middleware/__init__.py
COPY symbolic/ ./symbolic/
COPY execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py ./execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py
COPY kore_lick_key_shim.py ./kore_lick_key_shim.py
COPY generate_superadmin_jwt_token.py ./generate_superadmin_jwt_token.py
COPY Infrastructure/ ./Infrastructure/
COPY docs/ ./docs/

FROM scratch AS runtime-payload-2
WORKDIR /payload
COPY Scripts/ ./Scripts/
COPY config/ ./config/
COPY deploy/ ./deploy/
COPY Scripts/rb_vault_ownership_backfill_001.py Scripts/rb_vault_canonical_import_001.py Scripts/rb_vault_recon_backfill_001.py Scripts/rb_admin_controlcentre_deploy_001.py Scripts/rb_kcm_host_swap_001.py Scripts/rb_crm_benjii_search_rollout_001.py Scripts/rb_korepulse_image_build_001.py Scripts/rb_korepulse_rbac_apply_001.py Scripts/rb_korepulse_rollout_001.py Scripts/rb_pregenesis_readiness_rollout_001.py Scripts/rb_journal_repair_master_vault_001.py Scripts/rb_vault_seed_journal_backfill_001.py ./Scripts/
COPY config/runbooks/RB-VAULT-OWNERSHIP-BACKFILL-001.yaml config/runbooks/RB-VAULT-CANONICAL-IMPORT-001.yaml config/runbooks/RB-VAULT-RECON-BACKFILL-001.yaml config/runbooks/RB-ADMIN-CONTROLCENTRE-DEPLOY-001.yaml config/runbooks/rb-kcm-host-swap-001.yaml config/runbooks/RB-KOREPULSE-IMAGE-BUILD-001.yaml config/runbooks/RB-KOREPULSE-RBAC-APPLY-001.yaml config/runbooks/RB-KOREPULSE-ROLLOUT-001.yaml config/runbooks/RB-PREGENESIS-READINESS-ROLLOUT-001.yaml ./config/runbooks/
COPY Infrastructure/ ./Infrastructure/
COPY MSTeamsNotification.Module/ ./MSTeamsNotification.Module/
COPY db/ ./db/
COPY services/ ./services/
COPY infra/ ./infra/
COPY MicrosoftFabric.Integration.Module/ ./MicrosoftFabric.Integration.Module/
COPY CardManagementPortal.Module/ ./CardManagementPortal.Module/
COPY CredentialLifecycle.Host/ ./CredentialLifecycle.Host/
COPY FX.Module/ ./FX.Module/
COPY GBCC.PerBankAutomation.Module/ ./GBCC.PerBankAutomation.Module/
COPY KoreNet.StripeWebhook/ ./KoreNet.StripeWebhook/
COPY SentinelWebApi/ ./SentinelWebApi/
COPY SentinelWebApp/ ./SentinelWebApp/

FROM scratch AS runtime-payload-3
COPY config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml /payload/config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml
WORKDIR /payload
COPY config/ ./config/
COPY Scripts/ ./Scripts/
COPY Scripts/rb_pipeline_treasury_init_001.py Scripts/rb_vault_attribute_confirmed_credit_001.py ./Scripts/
COPY config/treasury/treasury-accounts-global.yaml config/treasury/pipeline-project-treasury.proposal.yaml ./config/treasury/
COPY Scripts/rb_globalpipelines_rollout_001.py Scripts/rb_korevaults_rollout_001.py Scripts/rb_mtls_trust_bundle_rotate_001.py Scripts/rb_search_discovery_catalog_infra_001.py Scripts/rb_search_discovery_catalog_image_build_001.py Scripts/rb_search_discovery_catalog_rollout_001.py ./Scripts/
COPY Scripts/rb_koretradex_gitops_prepare_001.py Scripts/prepare_koretradex_gitops.py ./Scripts/
COPY infra/ ./infra/
COPY RTGSConnector.Module/ ./RTGSConnector.Module/
COPY Scripts/execute_pnr_golive_route_repair_20260612.py Scripts/rb_fnb_kore_collective_account_pair_sync_001.py Scripts/rb_all_account_unification_orchestrator_001.py ./Scripts/
FROM scratch AS runtime-payload-4
WORKDIR /payload
COPY Scripts/ ./Scripts/
COPY Infrastructure/ ./Infrastructure/
COPY config/ ./config/
COPY korenet_infrastructure/ ./korenet_infrastructure/
COPY deployments/ ./deployments/
# RB-FABRICDB-AMOUNT-MIGRATE-001 pins this artifact by SHA-256, so the image copy
# cannot silently diverge from Fabric.Data without the handler refusing to run it.
COPY Fabric.Data/Migrations/20260918000002_ShadowLedgerAmountNumeric.sql ./fabric-amount-migration.sql
COPY services/ ./services/

# Bulk handler payload in its own scratch stage â€” every file copied here
# exactly once, so the stage produces no empty-diff layers (a scratch-stage
# identical-overwrite layer is what failed export with "layer does not exist").
# All registered script-backed runbooks dispatch through the generic
# SCRIPT_RUNBOOK_SCRIPTS table (src/scriptRunbookRegistry.ts); ship the whole
# Scripts/ and runbook-spec trees so every registered handler resolves in-image.
FROM scratch AS runtime-payload-bulk
WORKDIR /payload
COPY Scripts/ ./Scripts/
COPY runbooks/ ./runbooks/
COPY config/ ./config/
COPY services/koreone-chip/schema/V001__chip_events.sql services/koreone-chip/schema/V002__chip_event_deliveries.sql ./services/koreone-chip/schema/

# Handler payload previously copied straight into the runtime stage; kept in
# its own scratch stage so the runtime image stays well under the overlay
# layer limit. Each file is copied exactly once in this stage.
FROM scratch AS runtime-payload-5
WORKDIR /payload
COPY config/runbooks/RB-PCF-PRESERVATION-STORAGE-PROVISION-001.yaml ./config/runbooks/RB-PCF-PRESERVATION-STORAGE-PROVISION-001.yaml
COPY Scripts/rb_gadget_portal_rollout_001.py ./Scripts/rb_gadget_portal_rollout_001.py
COPY Scripts/rb_gadget_audit_backends_repair_001.py ./Scripts/rb_gadget_audit_backends_repair_001.py
COPY config/runbooks/RB-GADGET-AUDIT-BACKENDS-REPAIR-001.yaml ./config/runbooks/RB-GADGET-AUDIT-BACKENDS-REPAIR-001.yaml
COPY Scripts/rb_chat_gateway_rollout_001.py Scripts/rb_investec_pb_diagnostic_rollout_001.py ./Scripts/
COPY config/runbooks/RB-GADGET-PORTAL-ROLLOUT-001.yaml ./config/runbooks/RB-GADGET-PORTAL-ROLLOUT-001.yaml
COPY config/runbooks/RB-CHAT-GATEWAY-ROLLOUT-001.yaml config/runbooks/RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001.yaml ./config/runbooks/
COPY config/releases/investec-pb-diagnostic.v1.json ./config/releases/
COPY services/korenet-prime/production-config.proposal.yaml ./services/korenet-prime/production-config.proposal.yaml
COPY services/korenet-prime/keyvault.proposal.yaml ./services/korenet-prime/keyvault.proposal.yaml
COPY services/omegaprime/eventbus.proposal.yaml ./services/omegaprime/eventbus.proposal.yaml
COPY config/blockchain/genesis-monetary-layers.v2.json ./config/blockchain/genesis-monetary-layers.v2.json
COPY Scripts/rb_api_redis_read_rbac_apply_001.py ./Scripts/rb_api_redis_read_rbac_apply_001.py
COPY Scripts/ ./Scripts/
COPY Scripts/rb_gadget_audit_read_prerequisites_001.py Scripts/generate_approval_envelope.py ./Scripts/
COPY config/runbooks/RB-GADGET-AUDIT-READ-PREREQUISITES-001.yaml ./config/runbooks/
COPY config/runbooks/RB-ZERO-REPLICA-PIN-SCALE-001.yaml ./config/runbooks/
COPY deploy/k8s/mcp-runbook-executor/rbac-gadget-audit-read.yaml ./deploy/k8s/mcp-runbook-executor/
COPY config/ ./config/
COPY deploy/ ./deploy/
COPY config/runbooks/RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001.yaml config/runbooks/RB-KOREVAULTS-ROLLOUT-001.yaml config/runbooks/RB-MTLS-TRUST-BUNDLE-ROTATE-001.yaml config/runbooks/RB-MCP-BOB-ROLLOUT-001.yaml ./config/runbooks/
COPY clients/ ./clients/
COPY Infrastructure/ ./Infrastructure/
COPY services/ ./services/
COPY MSTeamsNotification.Module/ ./MSTeamsNotification.Module/
COPY docs/ ./docs/
COPY EdgeNode.Service ./EdgeNode.Service
COPY Tools/ ./Tools/
COPY _all_employees_extracted.json ./_all_employees_extracted.json
COPY infra/ ./infra/
COPY execute_global_vault_sync_and_pairing_release.py ./execute_global_vault_sync_and_pairing_release.py
COPY deployments/ ./deployments/
# RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE stage-12 arming handler + gate artifacts.
# The handler re-verifies every gate itself against these baked-in authority records;
# it never trusts parameter claims. All docs ship un-armed / unsigned-or-signed
# exactly as registered â€” the image carries evidence, not authority.
COPY KoreNet.API/ ./KoreNet.API/
# RB-OMEGAFINAL-VAULT-DEMOTE-001 Stage D handler + gate artifacts.
# Same fail-closed contract as stage-12 arming: the handler re-verifies the
# Stage A verdict window, live Stage C reconciliation, and the regulator
# evidence pack itself â€” the image carries evidence, not authority.
COPY korenet_infrastructure/ ./korenet_infrastructure/
# RB-GODMODE-ORCH-DRYVERIFY-001 / -PRODVERIFY-002 + RB-MASTER-VAULT-SYNC-001 handlers.
# Same fail-closed contract: handlers re-verify gates themselves; PRODVERIFY
# rejects dryRun and fails on stub/mock output (anti-stub guard in index.ts).
# RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 handler - fail-closed; live ops
# still require exact confirmation phrase + dryRun=false inside the script.
# RB-TRUELAYER-PAYMENT-INITIATE-001 handler â€” dryRun defaults TRUE; the live leg
# re-verifies the confirmation phrase, the kill-switch env, and the gate-issued
# executionIntentObject.authorizationReference/approvedBy before signing.
# RB-ABNAMRO-SWIFT-INITIATE-001 handler â€” builds the bound pain.001.001.03
# instruction and transmits over bank-issued mTLS; fails closed on absent cert.
# sovereign-liquidity-production-deploy-v1 handler + its phase scripts and the
# KoreChain deployment manifests it wires the address registry from.
COPY KoreNet.Blockchain/ ./KoreNet.Blockchain/
# Remaining registered script handlers â€” copied in so every executable runbook
# resolves a real handler in the image. Gating posture is unchanged: exact
# confirmation phrase + RS256 approval envelope + PNR preflight still gate
# every one of these before a single line runs.
COPY runbooks/ ./runbooks/
# Universal Node Mesh allocation manifests verified by the in-process
# phase-evidence verifier (declared counts: 77 validators / 38 regions,
# 6 core groups / 42 nodes / 6 cores).
# Bridge/Arena/Ledger-Live rollout spec + the deploy artifacts its
# stage-evidence verifier checks for presence and digest integrity.
COPY db/ ./db/
COPY manifests/ ./manifests/

# Stage 2: Runtime
FROM node:20-bookworm-slim@sha256:2cf067cfed83d5ea958367df9f966191a942351a2df77d6f0193e162b5febfc0 AS runtime
ARG SOURCE_SHA
ENV KORENET_IMAGE_SOURCE_SHA=${SOURCE_SHA}
LABEL org.opencontainers.image.source="https://github.com/korenet/korenet"
LABEL org.opencontainers.image.description="KoreNet Runbook Executor â€” Gated State-Change API"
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

# Microsoft ODBC Driver for SQL Server â€” required by Scripts/korenet_mssql.py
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
