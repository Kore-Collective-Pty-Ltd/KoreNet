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
# Assemble the runtime payload in a single layer. The previous design used
# six scratch stages with ~500 individual COPY instructions total; ACR's graph
# driver fails exporting images at that depth ("layer does not exist"). The
# manifest lists every payload file; entries absent from the curated build
# context (dockerignore) are skipped, matching COPY semantics.
FROM node:20-alpine AS payload-assembler
WORKDIR /context
COPY payload-context/ /context/
COPY Tools/runbook-executor/runtime-payload-manifest.txt /payload-manifest.txt
# Stage the canonical monetary definition explicitly, in addition to the
# manifest-driven payload copy, so missing/incorrectly curated inputs fail the build.
COPY config/blockchain/genesis-monetary-layers.v2.json /payload/config/blockchain/genesis-monetary-layers.v2.json
COPY Scripts/rb_globalpipelines_image_build_001.py /payload/Scripts/rb_globalpipelines_image_build_001.py
COPY Scripts/rb_globalpipelines_rollout_001.py /payload/Scripts/rb_globalpipelines_rollout_001.py
RUN mkdir -p /payload && while IFS='|' read -r src dst; do if [ -f "/context/$src" ]; then d=$(dirname "$dst"); mkdir -p "/payload/$d" && cp "/context/$src" "/payload/$dst"; fi; done < /payload-manifest.txt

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
COPY --from=payload-assembler /payload/ ./


RUN test -s dist/index.js \
  && test -s dist/ncdSidecarRepairRunbook.js \
  && test -s dist/ncdPortalRolloutRunbook.js \
  && test -s dist/omegaFinalProductionLiveRunbookHandler.js \
  && test -s dist/omegaFinalProductionLiveRunbookController.js \
  && test -s dist/evidenceArtifact.js \
  && test -s dist/universalNodeMeshOmegaFinalRunbook.js \
  && test -s dist/mlgIoltaSovereignPayoutRunbook.js \
  && test -s dist/bridgeArenaLedgerLiveRunbook.js \
  && test -s config/blockchain/genesis-monetary-layers.v2.json \
  && test -s config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml \
  && test -s config/runbooks/rb-ncd-sidecar-port-repair-001.yaml \
  && test -s config/runbooks/rb-ncd-portal-statefulset-rollout-001.yaml \
  && node -e "const assert = require('node:assert/strict'); const repair = require('./dist/ncdSidecarRepairRunbook'); const rollout = require('./dist/ncdPortalRolloutRunbook'); assert.equal(repair.NCD_SIDECAR_REPAIR_RUNBOOK_ID, 'RB-NCD-SIDECAR-PORT-REPAIR-001'); assert.equal(typeof repair.dispatchNcdSidecarRepairRunbook, 'function'); assert.equal(rollout.NCD_PORTAL_ROLLOUT_RUNBOOK_ID, 'RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001'); assert.equal(typeof rollout.dispatchNcdPortalRolloutRunbook, 'function'); const mesh = require('./dist/universalNodeMeshOmegaFinalRunbook'); assert.equal(mesh.UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID, 'RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001'); const iolta = require('./dist/mlgIoltaSovereignPayoutRunbook'); assert.equal(iolta.MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID, 'RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001'); const bridge = require('./dist/bridgeArenaLedgerLiveRunbook'); assert.equal(bridge.BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID, 'RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001');"

USER mcpuser

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/healthz || exit 1

CMD ["node", "dist/index.js"]
