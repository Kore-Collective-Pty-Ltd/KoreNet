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
FROM node:20-alpine AS runtime
LABEL org.opencontainers.image.source="https://github.com/korenet/korenet"
LABEL org.opencontainers.image.description="KoreNet Runbook Executor â€” Gated State-Change API"

RUN apk add --no-cache python3 py3-requests

RUN addgroup -S mcpgroup && adduser -S mcpuser -G mcpgroup

WORKDIR /app
COPY Tools/runbook-executor/package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force

COPY --from=builder /app/dist ./dist
COPY Scripts/sovereign_cutover_v1_runbook.py ./Scripts/sovereign_cutover_v1_runbook.py
COPY Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py ./Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py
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
COPY deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json ./deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json
COPY deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json ./deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json
COPY deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json ./deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json
COPY deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json ./deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json
COPY deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_plan.json ./deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_plan.json
COPY deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_registration_request.json ./deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_registration_request.json
COPY korenet_infrastructure/__init__.py ./korenet_infrastructure/__init__.py
COPY korenet_infrastructure/sovereign/__init__.py ./korenet_infrastructure/sovereign/__init__.py
COPY korenet_infrastructure/sovereign/ ./korenet_infrastructure/sovereign/
COPY korenet_infrastructure/sovereign/standard_bank_h2h_orchestrator.py ./korenet_infrastructure/sovereign/standard_bank_h2h_orchestrator.py
COPY korenet_infrastructure/sovereign/fourone7_standard_bank_h2h_dispatch.py ./korenet_infrastructure/sovereign/fourone7_standard_bank_h2h_dispatch.py
COPY korenet_infrastructure/sovereign/fourone7_live_swift_dispatch.py ./korenet_infrastructure/sovereign/fourone7_live_swift_dispatch.py
COPY korenet_infrastructure/sovereign/_evidence.py ./korenet_infrastructure/sovereign/_evidence.py
COPY korenet_infrastructure/sovereign/emergency_payroll_employee_pack.py ./korenet_infrastructure/sovereign/emergency_payroll_employee_pack.py
COPY korenet_infrastructure/sovereign/payroll_compliance_settlement.py ./korenet_infrastructure/sovereign/payroll_compliance_settlement.py
COPY korenet_infrastructure/sovereign/payroll_finality_credit.py ./korenet_infrastructure/sovereign/payroll_finality_credit.py
COPY korenet_infrastructure/sovereign/beneficiary_bank_reconciliation.py ./korenet_infrastructure/sovereign/beneficiary_bank_reconciliation.py
COPY korenet_infrastructure/sovereign/life_ladder_probe.py ./korenet_infrastructure/sovereign/life_ladder_probe.py
COPY korenet_infrastructure/services/__init__.py ./korenet_infrastructure/services/__init__.py
COPY korenet_infrastructure/services/sovereign_stack_orchestrator.py ./korenet_infrastructure/services/sovereign_stack_orchestrator.py
COPY config/vaults/ ./config/vaults/
COPY config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml ./config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml
COPY korenet_portal/visibility_settlements.json ./korenet_portal/visibility_settlements.json
COPY execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py ./execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py
COPY kore_lick_key_shim.py ./kore_lick_key_shim.py
COPY generate_superadmin_jwt_token.py ./generate_superadmin_jwt_token.py

USER mcpuser

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/healthz || exit 1

CMD ["node", "dist/index.js"]
