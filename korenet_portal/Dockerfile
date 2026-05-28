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

COPY pyproject.toml /app/pyproject.toml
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
      "cryptography==43.0.1"

COPY app /app/app
COPY packs_meta /app/packs_meta

# Pre-create the Vector Zulu data dir so the entry-point doesn't race the PVC
# mount on first boot. The PVC overlays this in production. The container
# drops to uid=10001 at runtime, so we chown the tree here — otherwise the
# portal cannot write tokens / letters / intake submissions.
RUN mkdir -p /var/lib/korenet-portal/vector-zulu/intake \
             /var/lib/korenet-portal/vector-zulu/tokens \
             /var/lib/korenet-portal/vector-zulu/letters \
 && chown -R 10001:0 /var/lib/korenet-portal

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips=*"]
