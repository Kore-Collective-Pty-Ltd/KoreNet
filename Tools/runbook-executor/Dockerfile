# Stage 1: Build
FROM node:20-alpine AS builder
WORKDIR /app
# Increase Node.js heap for TypeScript compilation with large dep trees
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY Tools/runbook-executor/package*.json ./
RUN npm install --ignore-scripts
COPY Tools/runbook-executor/tsconfig.json ./
COPY Tools/runbook-executor/src/ ./src/
RUN npm run build

# Stage 2: Runtime
FROM node:20-bookworm-slim AS runtime
LABEL org.opencontainers.image.source="https://github.com/korenet/korenet"
LABEL org.opencontainers.image.description="KoreNet Runbook Executor â€” Gated State-Change API"

RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    ca-certificates \
    python3 \
    python3-pip \
    python3-requests \
    python-is-python3 \
    wget \
  && rm -rf /var/lib/apt/lists/*

# kubectl: required by gated runbook scripts (PNR arm/route-repair) and the LIFE
# ladder probe's Identity rung (verifies bond secret, fleet WI service-account
# labels, and ZeroTrust deployment env via the Kubernetes API). Without it those
# checks silently return empty and report false-negative RED rungs.
# Pinned to the cluster server minor (AKS v1.32.x) — a kubectl >1 minor ahead of
# the API server fails discovery ("could not find the requested resource").
ARG KUBECTL_VERSION=v1.32.6
RUN wget -qO /usr/local/bin/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl" \
  && chmod +x /usr/local/bin/kubectl \
  && kubectl version --client=true --output=yaml >/dev/null 2>&1 || true

# Python deps required by sovereign orchestration runbook scripts (reportlab, qrcode, azure sdks, etc.)
COPY Scripts/requirements-orchestration.txt /tmp/requirements-orchestration.txt
RUN pip3 install --no-cache-dir --break-system-packages --progress-bar off --quiet -r /tmp/requirements-orchestration.txt

WORKDIR /app
COPY Tools/runbook-executor/package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force

COPY --from=builder /app/dist ./dist
COPY Scripts/sovereign_cutover_v1_runbook.py ./Scripts/sovereign_cutover_v1_runbook.py
COPY Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py ./Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py
COPY Scripts/execute_fnb_4one7movement_local_book_transfer_5100.py ./Scripts/execute_fnb_4one7movement_local_book_transfer_5100.py
COPY Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py ./Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py
COPY Scripts/execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py ./Scripts/execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py
COPY Scripts/execute_emergency_payroll_dispatch.py ./Scripts/execute_emergency_payroll_dispatch.py
COPY Scripts/execute_payroll_statutory_remittance_sars_labour_v1.py ./Scripts/execute_payroll_statutory_remittance_sars_labour_v1.py
COPY Scripts/execute_payroll_quorum_live_disbursement_v1.py ./Scripts/execute_payroll_quorum_live_disbursement_v1.py
COPY Scripts/load_pnr_env_from_koreconfigsa.py ./Scripts/load_pnr_env_from_koreconfigsa.py
COPY Scripts/pnr_preflight_check.py ./Scripts/pnr_preflight_check.py
COPY Scripts/execute_korenet_go_live_prod_001.py ./Scripts/execute_korenet_go_live_prod_001.py
COPY Scripts/execute_customer_visible_full_stack_go_live_v1.py ./Scripts/execute_customer_visible_full_stack_go_live_v1.py
COPY Scripts/probe_life_ladder_phase0.py ./Scripts/probe_life_ladder_phase0.py
COPY Scripts/execute_ingress_wave_runbook.py ./Scripts/execute_ingress_wave_runbook.py
COPY execute_global_vault_sync_and_pairing_release.py ./execute_global_vault_sync_and_pairing_release.py
COPY execute_fnb_treasury_observability_onboarding.py ./execute_fnb_treasury_observability_onboarding.py
COPY Tools/runbook-executor/deployments/sovereign_evidence/ ./deployments/sovereign_evidence/
COPY korenet_infrastructure/__init__.py ./korenet_infrastructure/__init__.py
COPY korenet_infrastructure/sovereign/__init__.py ./korenet_infrastructure/sovereign/__init__.py
COPY korenet_infrastructure/sovereign/ ./korenet_infrastructure/sovereign/
COPY korenet_infrastructure/services/__init__.py ./korenet_infrastructure/services/__init__.py
COPY korenet_infrastructure/services/sovereign_stack_orchestrator.py ./korenet_infrastructure/services/sovereign_stack_orchestrator.py
COPY config/vaults/ ./config/vaults/
COPY config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml ./config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml
COPY korenet_portal/visibility_settlements.json ./korenet_portal/visibility_settlements.json
# LIFE ladder Finality rung reads REPO_ROOT/config/portal/visibility_settlements.json.
COPY config/portal/visibility_settlements.json ./config/portal/visibility_settlements.json
# LIFE ladder Evidence rung resolves Teams agent manifests under
# /app/MSTeamsNotification.Module/TeamsAgentManifests (>=20 dirs with manifest.json).
COPY MSTeamsNotification.Module/TeamsAgentManifests/ ./MSTeamsNotification.Module/TeamsAgentManifests/
COPY execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py ./execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py
COPY generate_fnb_dossantos_300k_zar_ledger_deposit_pack.py ./generate_fnb_dossantos_300k_zar_ledger_deposit_pack.py
COPY kore_lick_key_shim.py ./kore_lick_key_shim.py
COPY generate_superadmin_jwt_token.py ./generate_superadmin_jwt_token.py

# Bundle the full Scripts/ and korenet_infrastructure/ trees so every registered
# runbook script (godmode orchestrator, ULL dispatch, force-liquidity-lift,
# sovereign-liquidity deploy, etc.) and its deep dependency tree is present.
COPY Scripts/ ./Scripts/
COPY korenet_infrastructure/ ./korenet_infrastructure/

# mTLS bootstrap: auto-imported at python startup when /app/_pysite is on
# PYTHONPATH; presents the SuperAdmin Universal client cert for zero-trust mTLS.
COPY Tools/runbook-executor/sitecustomize.py /app/_pysite/sitecustomize.py

# Runbook scripts seal evidence under /app/deployments/sovereign_evidence (and
# other /app subpaths). Those dirs are root-owned from the COPYs above, so the
# non-root `node` user cannot create the per-execution evidence subdirs. Make
# /app writable by node so every gated runbook can persist its evidence.
RUN chown -R node:node /app

USER node

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/healthz || exit 1

CMD ["node", "dist/index.js"]
