ARG BASE_IMAGE=korenetsacr.azurecr.io/mcp/runbook-executor@sha256:681b66cfb62ea7c12ea90482c8bbfc82a19eb0e24f10f7716d687806310e24d9
FROM ${BASE_IMAGE}
ARG BASE_IMAGE
ARG SOURCE_SNAPSHOT
ARG PAYLOAD_MANIFEST_SHA256
COPY runtime-overlay/ /app/dist/
COPY config/runbooks/RB-PCF-PRESERVATION-STORAGE-PROVISION-001.yaml /app/config/runbooks/RB-PCF-PRESERVATION-STORAGE-PROVISION-001.yaml
COPY payload-manifest.json /app/pcf-preservation-overlay-manifest.json
ENV RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE=false
RUN node --check /app/dist/index.js && node -e "const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');const bytes=fs.readFileSync('/app/pcf-preservation-overlay-manifest.json');assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),process.env.PAYLOAD_MANIFEST_SHA256);for(const item of JSON.parse(bytes)){const target='/app/'+item.path.replace(/^runtime-overlay\//,'dist/');assert.equal(crypto.createHash('sha256').update(fs.readFileSync(target)).digest('hex'),item.sha256,item.path);}assert.equal(typeof require('/app/dist/approvalEnvelope').hashApprovalParameters,'function');"
LABEL org.opencontainers.image.revision="${SOURCE_SNAPSHOT}" \
      io.korenet.release.base.image="${BASE_IMAGE}" \
      io.korenet.release.pcf-preservation-overlay.sha256="${PAYLOAD_MANIFEST_SHA256}"