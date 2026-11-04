FROM node:22-bookworm-slim AS build
WORKDIR /work/Tools/mssql-migration/executor-persistence-copy
COPY Tools/mssql-migration/executor-persistence-copy/package.json Tools/mssql-migration/executor-persistence-copy/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY Tools/mssql-migration/executor-persistence-copy/src ./src
COPY Tools/runbook-executor/src/approval*.ts /work/Tools/runbook-executor/src/
COPY Tools/runbook-executor/src/pnrPreflight.ts /work/Tools/runbook-executor/src/pnrPreflight.ts
RUN npm run build

FROM node:22-bookworm-slim AS dependencies
WORKDIR /app
COPY Tools/mssql-migration/executor-persistence-copy/package.json Tools/mssql-migration/executor-persistence-copy/package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund && npm cache clean --force

FROM node:22-bookworm-slim
ARG SOURCE_SHA
LABEL org.opencontainers.image.title="KoreNet isolated executor history copy" \
      org.opencontainers.image.revision="${SOURCE_SHA}"
ENV NODE_ENV=production EXECUTOR_COPY_ENABLED=false
WORKDIR /app
COPY --from=dependencies --chown=node:node /app/package.json /app/package-lock.json ./
COPY --from=dependencies --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /work/Tools/mssql-migration/executor-persistence-copy/dist ./dist
COPY --chown=node:node Tools/mssql-migration/executor-persistence-copy/runtime ./runtime
USER node
ENTRYPOINT ["node", "runtime/invoke.cjs"]
CMD ["--catalog"]