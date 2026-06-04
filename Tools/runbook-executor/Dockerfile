# Stage 1: Build
FROM node:20-alpine AS builder
WORKDIR /app
# Increase Node.js heap for TypeScript compilation with large dep trees
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY package*.json ./
RUN npm install --ignore-scripts
COPY tsconfig.json ./
COPY src/ ./src/
RUN npm run build

# Stage 2: Runtime
FROM node:20-alpine AS runtime
LABEL org.opencontainers.image.source="https://github.com/korenet/korenet"
LABEL org.opencontainers.image.description="KoreNet Runbook Executor â€” Gated State-Change API"

RUN apk add --no-cache python3

RUN addgroup -S mcpgroup && adduser -S mcpuser -G mcpgroup

WORKDIR /app
COPY package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force

COPY --from=builder /app/dist ./dist
COPY Scripts/sovereign_cutover_v1_runbook.py ./Scripts/sovereign_cutover_v1_runbook.py
COPY Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py ./Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py
COPY Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py ./Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py
COPY Scripts/execute_emergency_payroll_dispatch.py ./Scripts/execute_emergency_payroll_dispatch.py
COPY Scripts/execute_ingress_wave_runbook.py ./Scripts/execute_ingress_wave_runbook.py
COPY deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json ./deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json
COPY deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json ./deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json

USER mcpuser

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/healthz || exit 1

CMD ["node", "dist/index.js"]
