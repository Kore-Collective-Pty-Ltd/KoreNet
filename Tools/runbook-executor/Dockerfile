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

RUN apk add --no-cache python3 py3-pip
RUN python3 -m pip install --no-cache-dir --break-system-packages requests PyJWT reportlab

RUN addgroup -S mcpgroup && adduser -S mcpuser -G mcpgroup

WORKDIR /app
COPY Tools/runbook-executor/package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force

COPY --from=builder /app/dist ./dist
COPY Scripts/sovereign_cutover_v1_runbook.py ./Scripts/sovereign_cutover_v1_runbook.py
COPY Scripts/force_lift_liquidity_blanket_quantum_sovereign.py ./Scripts/force_lift_liquidity_blanket_quantum_sovereign.py
COPY Scripts/execute_godmode_autonomous_orchestrator.py ./Scripts/execute_godmode_autonomous_orchestrator.py
COPY execute_global_vault_sync_and_pairing_release.py ./execute_global_vault_sync_and_pairing_release.py

USER mcpuser

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/healthz || exit 1

CMD ["node", "dist/index.js"]
