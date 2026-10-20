# RETIRED (PostgreSQL retirement): mirror target decommissioned; chart disabled.
FROM korenetsacr.azurecr.io/mcp/sql:77.7.7

USER root

COPY sync.js /app/escrow-mirror-sync.js

CMD ["node", "/app/escrow-mirror-sync.js"]
