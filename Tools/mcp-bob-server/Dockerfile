# KoreNet MCP Bob The Builder server.
#
# Like mcp-verification-server this image is deliberately fatter than the other MCP
# servers: the server is a thin MCP wrapper around
# Scripts/Invoke-KoreNetVerificationSuite.ps1 (single source of truth), which shells
# out to pwsh and calls kubectl / curl / az. Those binaries are therefore genuine
# runtime dependencies, not conveniences.
#
# The suite is READ-ONLY - it contains no apply/delete/patch/scale/create/rollout/exec
# verbs - so the accompanying RBAC grants get/list/watch only. The server itself is
# read-only / propose-only: bob_prepareRunbookRegistration returns a proposal and never
# registers or executes. Execution stays gated on runbooks_execute.
#
# BUILD CONTEXT: Invoke-KoreNetVerificationSuite.ps1 must be staged at the root of the
# build context (same convention as mcp-verification-server).
FROM node:20-bookworm-slim AS builder
WORKDIR /app
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY package*.json ./
RUN npm install --ignore-scripts
COPY tsconfig.json ./
COPY src/ ./src/
RUN npm run build

FROM node:20-bookworm-slim AS runtime
LABEL org.opencontainers.image.description="KoreNet MCP Bob The Builder server (read-only verification catalogue + evidence validation)"

ARG KUBECTL_VERSION=v1.30.4
ENV DEBIAN_FRONTEND=noninteractive

# pwsh + kubectl + az are required by Invoke-KoreNetVerificationSuite.ps1 itself.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git gnupg apt-transport-https lsb-release \
 && curl -sSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft.gpg \
 && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/microsoft.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends powershell \
 && curl -sSLo /usr/local/bin/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl" \
 && chmod +x /usr/local/bin/kubectl \
 && curl -sSL https://aka.ms/InstallAzureCLIDeb | bash \
 && apt-get purge -y gnupg apt-transport-https \
 && apt-get autoremove -y \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force
COPY --from=builder /app/dist ./dist

# BOB_REPO_ROOT layout: the server resolves <root>/Scripts/<suite>.ps1 and reads
# receipts from <root>/receipts, so both must exist under the same root.
RUN mkdir -p /repo/Scripts /repo/receipts
COPY Invoke-KoreNetVerificationSuite.ps1 /repo/Scripts/Invoke-KoreNetVerificationSuite.ps1

# The node base image already ships a `node` user at UID 1000; reuse it rather than
# creating a second identity at the same UID (useradd exits 4 on a duplicate UID).
RUN chown -R node:node /repo

ENV BOB_REPO_ROOT=/repo \
    BOB_PWSH=pwsh \
    HEALTH_PORT=8080 \
    MCP_HTTP_ENABLED=true

USER node
EXPOSE 8080
# /readyz fail-closes with 503 when the suite script is absent.
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://localhost:8080/readyz || exit 1
CMD ["node", "dist/index.js"]
