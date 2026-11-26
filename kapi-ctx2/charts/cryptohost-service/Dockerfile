FROM node:18-alpine AS runtime
LABEL version="7.7.7"
WORKDIR /app

RUN apk add --no-cache python3 make g++ \
	&& rm -rf /var/cache/apk/*

COPY CryptoHostService.Module/package.json ./
COPY CryptoHostService.Module/package-lock.json* ./
RUN npm ci --omit=dev && npm cache clean --force

COPY CryptoHostService.Module/ ./

RUN addgroup -g 1001 -S nodejs \
	&& adduser -S cryptohost -u 1001 -G nodejs \
	&& mkdir -p logs \
	&& chown -R cryptohost:nodejs /app

USER cryptohost

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
	CMD node src/healthcheck.js

CMD ["npm", "start"]
