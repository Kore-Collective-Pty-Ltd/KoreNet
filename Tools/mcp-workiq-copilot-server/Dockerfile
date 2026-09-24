FROM node:20-alpine AS builder
WORKDIR /app
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY package*.json ./
RUN npm install --ignore-scripts
COPY tsconfig.json ./
COPY src/ ./src/
RUN npm run build

FROM node:20-alpine AS runtime
LABEL org.opencontainers.image.source="https://github.com/korenet/korenet"
LABEL org.opencontainers.image.description="KoreNet MCP Work IQ Copilot Server (read-only Microsoft Copilot grounding via Microsoft Graph)"
RUN addgroup -S mcpgroup && adduser -S mcpuser -G mcpgroup
WORKDIR /app
COPY package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force
COPY --from=builder /app/dist ./dist
USER mcpuser
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8080/health || exit 1
CMD ["node", "dist/index.js"]
