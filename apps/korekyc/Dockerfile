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

FROM node:22-bookworm-slim@sha256:83f487e0a63425e5b4d146fb5e5be574bcbe1b7b843d3ebafdd95eaf7767a7e5 AS runtime
ENV NODE_ENV=production KYC_HOST=0.0.0.0 KYC_PORT=5187 KYC_DATA_DIRECTORY=/data
WORKDIR /app
COPY --from=dependencies /dependencies/node_modules ./node_modules
COPY package.json ./
COPY --from=build /build/dist ./dist
COPY server/app.mjs server/domain.mjs server/index.mjs server/store.mjs server/verification.mjs server/verification-cases.mjs server/operations.mjs ./server/
RUN rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack /opt/yarn-* \
	&& rm -f /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /usr/local/bin/yarn /usr/local/bin/yarnpkg /usr/local/bin/pnpm /usr/local/bin/pnpx \
	&& mkdir /data && chown node:node /data
USER node
EXPOSE 5187
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD ["node", "--input-type=module", "-e", "const response = await fetch('http://127.0.0.1:5187/health/live', {signal: AbortSignal.timeout(4000)}); process.exit(response.ok ? 0 : 1);"]
CMD ["node", "server/index.mjs"]