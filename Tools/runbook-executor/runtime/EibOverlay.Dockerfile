ARG BASE_IMAGE
FROM ${BASE_IMAGE}
WORKDIR /app
COPY --chown=mcpuser:mcpuser runtime-overlay/ ./dist/
COPY --chown=mcpuser:mcpuser config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml ./config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml
ENV RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT=false
USER mcpuser