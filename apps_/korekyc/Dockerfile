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
COPY scripts/native/sharp-libvips-linux-x64-1.3.3-crcfix.tar.gz scripts/native/sharp-zlib-ng-provenance.json /backport/
RUN printf '1e34b059643966a162b55d44b730b6ca332b0c4ff483874d8d8e53f4f6188c14  /backport/sharp-libvips-linux-x64-1.3.3-crcfix.tar.gz\n' | sha256sum -c - && \
	test -f node_modules/@img/sharp-libvips-linux-x64/lib/libvips-cpp.so.8.18.6 && \
	tar -xzf /backport/sharp-libvips-linux-x64-1.3.3-crcfix.tar.gz -C node_modules/@img/sharp-libvips-linux-x64 lib/libvips-cpp.so.8.18.6 versions.json THIRD-PARTY-NOTICES.md && \
	printf 'd5985b15b08a574106ca35b76fb9d1d378b73071f671b9aa43d7a1edb5027690  node_modules/@img/sharp-libvips-linux-x64/lib/libvips-cpp.so.8.18.6\n47bfd0c9d352296f915938cedce0d8aff8ec246b01ef372ed21571d6f9a10818  node_modules/@img/sharp-libvips-linux-x64/versions.json\n' | sha256sum -c -

FROM gcr.io/distroless/cc-debian13:nonroot@sha256:54df941ed0d06a1bd95ef5e0ce391fd8d9f94b64782dc9a60062727849ee3f97 AS runtime-base

FROM node:22-bookworm-slim@sha256:83f487e0a63425e5b4d146fb5e5be574bcbe1b7b843d3ebafdd95eaf7767a7e5 AS native-build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential python3 ca-certificates xz-utils patch && rm -rf /var/lib/apt/lists/*
WORKDIR /native
ADD --checksum=sha256:bb329a0a2cd0274d05519d61c667c062e06990d72e125ee2dfa8de64f0119d16 https://zlib.net/fossils/zlib-1.3.2.tar.gz /native/zlib.tar.gz
ADD --checksum=sha256:110ff14375733173d8aa54574473424fbd7dfe4b81f1ca34a759c6fe14b15b14 https://github.com/madler/zlib/commit/df84af25dc1942490e1d1c899a07619152a46148.patch /native/gzwrite-fix.patch
ADD --checksum=sha256:bbe768df8d5815d7fa76124052985332452e0a4742d39f32027550d1aab8f6fb https://nodejs.org/dist/v22.23.2/node-v22.23.2.tar.xz /native/node.tar.xz
COPY --from=runtime-base / /runtime-root/
COPY scripts/build-zlib-runtime.sh scripts/zlib-regression.c /checks/
ARG TARGETARCH
RUN --mount=type=cache,id=korekyc-node-22.23.2-zlib-1.3.2-df84af25-${TARGETARCH},target=/native/node-v22.23.2/out,sharing=locked sh /checks/build-zlib-runtime.sh

FROM scratch AS runtime
COPY --from=native-build /runtime-root/ /
COPY --from=native-build /native/node-v22.23.2/LICENSE /usr/share/korekyc/node-LICENSE
COPY --from=dependencies /backport/sharp-zlib-ng-provenance.json /usr/share/korekyc/sharp-zlib-ng-provenance.json
ENV NODE_ENV=production KYC_HOST=0.0.0.0 KYC_PORT=5187 KYC_DATA_DIRECTORY=/data
WORKDIR /app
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