# Stage 1: Build
FROM node:20-alpine AS builder
WORKDIR /app
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY package*.json ./
RUN npm ci --ignore-scripts
COPY tsconfig.json ./
COPY src/ ./src/
RUN npm run build

# Stage 2: Runtime
FROM node:20-alpine AS runtime
LABEL org.opencontainers.image.source="https://github.com/Kore-Collective-Pty-Ltd/KoreNet"
LABEL org.opencontainers.image.description="KoreNet MCP GitHub Webhook Receiver"
LABEL org.korenet.delivery.profile="omegafinal"
LABEL org.korenet.branding.profile="omega_full"
LABEL org.korenet.brand="KoreNet"
LABEL org.korenet.sovereignty="sovereign"

RUN addgroup -S mcpgroup && adduser -S mcpuser -G mcpgroup

WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev --ignore-scripts && npm cache clean --force

COPY --from=builder /app/dist ./dist

USER mcpuser
EXPOSE 8080

CMD ["node", "dist/index.js"]
