FROM node:18-bullseye-slim

RUN apt-get update && apt-get install -y \
    curl \
    wget \
    htop \
    iotop \
    dstat \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --shell /bin/bash korenow

WORKDIR /app

COPY package*.json ./
RUN npm ci --only=production --silent

COPY . ./
RUN chown -R korenow:korenow /app

USER korenow

ENV NODE_ENV=production \
    PRODUCTION_MODE=true \
    PERFORMANCE_MODE=ultra-high \
    CDN_ENABLED=true \
    CACHING_STRATEGY=aggressive \
    LOAD_BALANCING=enabled \
    AUTO_SCALING=true \
    UV_THREADPOOL_SIZE=128 \
    NODE_OPTIONS="--max-old-space-size=4096"

EXPOSE 9000

HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:9000/health || exit 1

CMD ["node", "performance_service.js"]