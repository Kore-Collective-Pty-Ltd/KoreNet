# Benjii Prime control-plane SDK host — production image.
# Multi-stage: build (tsc) -> slim runtime. Non-root, read-only-friendly.

FROM node:20-slim AS build
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci || npm install --no-audit --no-fund
COPY tsconfig.json tsconfig.build.json ./
COPY src ./src
RUN npm run build

FROM node:20-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci --omit=dev || npm install --omit=dev --no-audit --no-fund
COPY --from=build /app/dist ./dist
# Non-root runtime user (least privilege).
USER node
EXPOSE 8080
CMD ["node", "dist/host/main.js"]
