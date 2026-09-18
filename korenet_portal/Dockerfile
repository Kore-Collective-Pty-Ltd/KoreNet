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

# IMPORTANT: this Dockerfile expects ``docker build`` to be invoked with the
# REPO ROOT as the build context, not ``korenet_portal/`` itself:
#
#   docker build -f korenet_portal/Dockerfile -t korenet-portal:7.7.12 .
#
# We need access to ``welcome-packs/`` and ``Scripts/build_welcome_packs.py``
# at build time so the per-tenant welcome-pack ZIPs can be assembled INSIDE
# the container (rather than relying on a pre-build step that may not have
# been run).
COPY korenet_portal/pyproject.toml /app/pyproject.toml
RUN pip install \
      "fastapi[standard]==0.115.2" \
      "uvicorn[standard]==0.32.0" \
      "jinja2==3.1.4" \
      "python-multipart==0.0.12" \
      "itsdangerous==2.2.0" \
      "pyyaml==6.0.2" \
      "python-docx==1.1.2" \
      "docxtpl==0.20.0" \
      "bcrypt==4.2.0" \
      "cryptography==43.0.1" \
      "fpdf2==2.8.7" \
      "requests==2.31.0"

COPY config/portal/visibility_settlements.json /app/config/portal/visibility_settlements.json
COPY config/banks/emirates-banks.yaml /app/config/banks/emirates-banks.yaml
COPY korenet_portal/app /app/app
COPY korenet_portal/packs_meta /app/packs_meta
COPY welcome-packs /app/welcome-packs
# Mirrors the repository layout so `from Scripts...` resolves the same way here
# as it does on a developer's box.
COPY Scripts/build_welcome_packs.py /app/Scripts/build_welcome_packs.py

# Sovereign package closure the portal imports at runtime. The sovereign
# package __init__ is lazy (PEP 562 __getattr__), so only the modules the
# portal actually imports get loaded. Keep this list in sync with every
# `from korenet_infrastructure.sovereign...` import in app/main.py:
#   Euroclear report endpoint : euroclear_report -> ncd_registry
#   pack country grouping      : pack_country_registry -> global_institution_registry, sa_bank_registry
# Third-party deps of this closure (fpdf2, pyyaml) are in the pip set above.
COPY korenet_infrastructure/__init__.py /app/korenet_infrastructure/__init__.py
COPY korenet_infrastructure/sovereign/__init__.py /app/korenet_infrastructure/sovereign/__init__.py
COPY korenet_infrastructure/sovereign/ncd_registry.py /app/korenet_infrastructure/sovereign/ncd_registry.py
COPY korenet_infrastructure/sovereign/euroclear_report.py /app/korenet_infrastructure/sovereign/euroclear_report.py
COPY korenet_infrastructure/sovereign/swift_field86.py /app/korenet_infrastructure/sovereign/swift_field86.py
COPY korenet_infrastructure/sovereign/pack_country_registry.py /app/korenet_infrastructure/sovereign/pack_country_registry.py
COPY korenet_infrastructure/sovereign/global_institution_registry.py /app/korenet_infrastructure/sovereign/global_institution_registry.py
COPY korenet_infrastructure/sovereign/sa_bank_registry.py /app/korenet_infrastructure/sovereign/sa_bank_registry.py

# Bake per-tenant welcome-pack ZIPs into the image. The build script reads
# from /app/packs_meta + /app/welcome-packs and writes ZIPs to /app/packs.
# Each tenant's pack is named <slug>-welcome-pack-v7.7.12.zip and contains
# CREDENTIALS.txt, client_config.yaml, README.md, WELCOME_LETTER.txt, the
# reference welcome-pack tree (if any), and a MANIFEST.json with SHA-256
# hashes. The script reads PACKS_META_DIR / WELCOME_PACKS_DIR / OUTPUT_DIR
# from compiled-in absolute paths relative to the repo root, so we
# temporarily relocate the build script's view of the layout so it
# resolves to /app instead of /app/korenet_portal.
RUN cd / && mkdir -p /app/packs && \
    PACKS_META_DIR=/app/packs_meta \
    WELCOME_PACKS_DIR=/app/welcome-packs \
    OUTPUT_DIR=/app/packs \
    PYTHONPATH=/app \
    python3 -c "import sys, os, pathlib; sys.path.insert(0, '/app/Scripts'); sys.path.insert(0, '/app'); \
import build_welcome_packs as b; \
b.PACKS_META_DIR = pathlib.Path('/app/packs_meta'); \
b.WELCOME_PACKS_DIR = pathlib.Path('/app/welcome-packs'); \
b.OUTPUT_DIR = pathlib.Path('/app/packs'); \
sys.exit(b.main())"

# Pre-create data dirs for every tenant the portal knows about. In production
# the PVC mounts at /var/lib/korenet-portal and overlays these; the dirs
# themselves still exist on the underlying image so the container can write
# on the very first request before the PVC has any tenant folders. The
# container drops to uid=10001 at runtime, so we chown the tree here.
RUN set -eux; \
    for slug in vector-zulu absa investec sarb len24 stanbic-uganda absa-uganda ncba-uganda bankabc-zimbabwe abc-kenya emirates-nbd emirates-islamic; do \
      mkdir -p \
        /var/lib/korenet-portal/$slug/intake \
        /var/lib/korenet-portal/$slug/tokens \
        /var/lib/korenet-portal/$slug/letters; \
    done; \
    chown -R 10001:0 /var/lib/korenet-portal

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips=*"]
