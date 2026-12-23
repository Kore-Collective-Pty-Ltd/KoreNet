FROM node:20-alpine AS builder
WORKDIR /app
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY package*.json ./
RUN npm ci --ignore-scripts
COPY tsconfig.json ./
COPY src/ ./src/
RUN ./node_modules/.bin/tsc

FROM node:20-alpine AS runtime
LABEL org.opencontainers.image.source="https://github.com/korenet/korenet"
LABEL org.opencontainers.image.description="KoreNet Sovereign Intelligence MCP gateway (ChatGPT plugin surface)"
RUN addgroup -S mcpgroup && adduser -S mcpuser -G mcpgroup
WORKDIR /app
COPY assets/ ./assets/
COPY config/ ./config/
# Before docker build, run node scripts/stageUsettl.cjs in the repository checkout.
# A missing build input must fail instead of silently using partial pairing files.
RUN rm -rf ./config/usettl
COPY dist/usettl/ ./config/usettl/
COPY package*.json ./
RUN npm ci --omit=dev --ignore-scripts && npm cache clean --force
COPY --from=builder /app/dist ./dist
USER mcpuser
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- "http://localhost:${HEALTH_PORT:-${PORT:-8080}}/health" || exit 1
CMD ["node", "dist/index.js"]
