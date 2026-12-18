# KoreNet Chat Gateway — multi-stage build.
# Stage 1 builds the web SPA (Vite/React). Stage 2 is the FastAPI runtime and
# copies the built SPA in so the gateway serves chat.korenet.cloud directly.

# ---- Stage 1: build the web SPA -------------------------------------------
FROM node:20-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY web/ ./
RUN npm run build

# The installers are gitignored, so a clean checkout produces an image with no
# binaries while the page still advertises them. Reconcile the page to what the
# image actually carries rather than shipping links that 404.
RUN npm run reconcile:downloads

# ---- Stage 2: python runtime ----------------------------------------------
FROM python:3.12-slim AS runtime

# Non-root user (KoreNet doctrine: no root containers).
RUN groupadd --system app && useradd --system --gid app --home /app --shell /usr/sbin/nologin app

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_PROGRESS_BAR=off \
    PIP_NO_COLOR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080 \
    CHAT_GATEWAY_WEB_DIST=/app/web/dist \
    CHAT_GATEWAY_FILES_ROOT=/data/files \
    CHAT_GATEWAY_CONNECTORS_PATH=/data/connectors.json

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY --from=web /web/dist ./web/dist

RUN mkdir -p /data/files && chown -R app:app /app /data
USER app

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8080/health',timeout=4).status==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
