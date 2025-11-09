FROM node:18-alpine

WORKDIR /app

COPY package*.json ./
RUN npm install --only=production

COPY src/ ./src/

RUN addgroup -g 1001 -S nodejs && \
    adduser -S bitcoin -u 1001 && \
    mkdir -p /app/logs && \
    chown -R bitcoin:nodejs /app/logs

USER bitcoin

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD node src/healthcheck.js

CMD ["node", "src/server.js"]
