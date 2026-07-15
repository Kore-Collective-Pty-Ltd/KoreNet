FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DEBIAN_FRONTEND=noninteractive

# LibreOffice (headless Writer) for Vector Zulu Word → PDF letter pack.
# We pull libreoffice-core + libreoffice-writer only (not the full suite) so
# the image stays as lean as the rest of the portal allows.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libreoffice-core \
      libreoffice-writer \
      fonts-dejavu \
      fonts-liberation \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Build context for this Dockerfile is ``korenet_portal/`` (its own
# .dockerignore is permissive; the repo-root .dockerignore is locked
# down for the KoreNet API build and would exclude the FastAPI app).
#
# Per-tenant welcome-pack ZIPs are generated INTO ``korenet_portal/packs/``
# by ``scripts/build_welcome_packs.py`` before ``docker build`` is run,
# then ``COPY packs /app/packs`` bakes them into the image so
# ``/packs/<tid>/download`` serves a real file instead of redirecting
# to an expired CDN URL.

COPY pyproject.toml /app/pyproject.toml
# NOTE: install plain ``fastapi`` (NOT the ``[standard]`` extra). The extra
# drags in ``fastapi-cli[standard]`` -> ``fastapi-cloud-cli`` -> ``fastar`` /
# ``sentry-sdk`` / ``rich-toolkit`` via floating version ranges, which drift
# and break the resolve on python:3.12-slim. The portal is served by
# ``uvicorn app.main:app`` (below) and never uses the ``fastapi`` CLI. The
# only ``[standard]`` deps the app needs (jinja2, python-multipart,
# uvicorn[standard]) are pinned explicitly here; httpx is test-only.
RUN pip install \
      "fastapi==0.115.2" \
      "uvicorn[standard]==0.32.0" \
      "jinja2==3.1.4" \
      "python-multipart==0.0.12" \
      "itsdangerous==2.2.0" \
      "pyyaml==6.0.2" \
      "python-docx==1.1.2" \
      "docxtpl==0.20.0" \
      "bcrypt==4.2.0" \
      "cryptography==43.0.1" \
      "fpdf2==2.8.7"

# COPY sources are resolved RELATIVE TO THE BUILD CONTEXT, which is
# ``korenet_portal/`` (see Scripts/korenet-portal/build.sh). The repo-root
# .dockerignore excludes ``*.py`` and does NOT re-include korenet_portal, so a
# repo-root context would strip the FastAPI app — the context MUST be
# korenet_portal. Paths here are therefore context-relative (``app`` not
# ``korenet_portal/app``). ``deals.py`` resolves visibility_settlements.json via
# candidate paths (ConfigMap mount / graceful fallback) and ``main.py``
# pack_download builds packs on demand when absent, so neither the repo-root
# config/ nor welcome-packs/ nor scripts/ need to be baked in.
COPY app /app/app
COPY packs_meta /app/packs_meta

# Pre-built per-tenant welcome-pack ZIPs staged under korenet_portal/packs.
COPY packs /app/packs

# Pre-create data dirs for every tenant the portal knows about. In production
# the PVC mounts at /var/lib/korenet-portal and overlays these; the dirs
# themselves still exist on the underlying image so the container can write
# on the very first request before the PVC has any tenant folders. The
# container drops to uid=10001 at runtime, so we chown the tree here.
RUN set -eux; \
    for slug in vector-zulu absa investec sarb len24 stanbic-uganda absa-uganda ncba-uganda; do \
      mkdir -p \
        /var/lib/korenet-portal/$slug/intake \
        /var/lib/korenet-portal/$slug/tokens \
        /var/lib/korenet-portal/$slug/letters; \
    done; \
    chown -R 10001:0 /var/lib/korenet-portal

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips=*"]
