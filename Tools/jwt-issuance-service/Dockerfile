# Stage 1: Build
FROM node:20-alpine AS builder
WORKDIR /app
ENV NODE_OPTIONS=--max-old-space-size=4096
COPY package*.json ./
RUN npm install --ignore-scripts
COPY tsconfig.json ./
COPY src/ ./src/
RUN npm run build

# Stage 2: Runtime
FROM node:20-alpine AS runtime
LABEL org.opencontainers.image.source="https://github.com/Kore-Collective-Pty-Ltd/KoreNet"
LABEL org.opencontainers.image.description="KoreNet JWT Issuance Service (RS256, role-scoped)"

# Non-root user
RUN addgroup -S jwtgroup && adduser -S jwtuser -G jwtgroup

WORKDIR /app
COPY package*.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force
COPY --from=builder /app/dist ./dist

USER jwtuser

EXPOSE 8081

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD wget -qO- http://localhost:8081/healthz || exit 1

CMD ["node", "dist/index.js"]
