FROM node:22-bookworm-slim@sha256:83f487e0a63425e5b4d146fb5e5be574bcbe1b7b843d3ebafdd95eaf7767a7e5 AS build
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json vite.config.ts index.html ./
COPY src ./src
COPY public ./public
RUN npm run build

FROM node:22-bookworm-slim@sha256:83f487e0a63425e5b4d146fb5e5be574bcbe1b7b843d3ebafdd95eaf7767a7e5 AS dependencies
WORKDIR /dependencies
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
RUN mkdir /runtime-data && chown 65532:65532 /runtime-data

FROM gcr.io/distroless/cc-debian12:nonroot@sha256:9dac0a79194e45a7da0158a9c6da57b217585af0786db3845d1f0ec1a0dd182f AS runtime
ENV NODE_ENV=production KYC_HOST=0.0.0.0 KYC_PORT=5187 KYC_DATA_DIRECTORY=/data
WORKDIR /app
COPY --from=dependencies /usr/local/bin/node /usr/local/bin/node
COPY --from=dependencies --chown=65532:65532 /runtime-data /data
COPY --from=dependencies /dependencies/node_modules ./node_modules
COPY package.json ./
COPY --from=build /build/dist ./dist
COPY server/app.mjs server/domain.mjs server/index.mjs server/store.mjs server/verification.mjs server/verification-cases.mjs server/operations.mjs ./server/
USER 65532:65532
ENTRYPOINT []
EXPOSE 5187
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD ["node", "--input-type=module", "-e", "const response = await fetch('http://127.0.0.1:5187/health/live', {signal: AbortSignal.timeout(4000)}); process.exit(response.ok ? 0 : 1);"]
CMD ["node", "server/index.mjs"]