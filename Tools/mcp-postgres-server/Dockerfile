# KoreNet MCP PostgreSQL read-only server.
# This server ships a pre-built dist/ (compiled TypeScript). The image installs
# production dependencies against the committed package.json and runs the
# compiled entrypoint directly.
FROM node:20-alpine AS runtime
LABEL org.opencontainers.image.source="https://github.com/Kore-Collective-Pty-Ltd/KoreNet"
LABEL org.opencontainers.image.description="KoreNet MCP PostgreSQL Read-Only Server"

RUN addgroup -S mcpgroup && adduser -S mcpuser -G mcpgroup

WORKDIR /app
COPY package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force

COPY dist ./dist

USER mcpuser

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/healthz || exit 1

CMD ["node", "dist/index.js"]
