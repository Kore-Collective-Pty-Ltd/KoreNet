FROM korenetsacr.azurecr.io/mcp/sql:77.7.7

USER root
RUN cd /app && npm install pg@8 --no-save

COPY sync.js /app/escrow-mirror-sync.js

CMD ["node", "/app/escrow-mirror-sync.js"]
