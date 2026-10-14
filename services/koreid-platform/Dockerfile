# KoreID Sovereign Identity Platform.
# Build context is the services/ directory so the shared doctrine modules
# (services/shared) and this service (services/koreid-platform) are both available:
#   az acr build --registry korenetsacr --image koreid-platform:TAG \
#     --file services/koreid-platform/Dockerfile services
FROM python:3.11-slim-bookworm
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 libcurl4 unixodbc \
    && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb
WORKDIR /app
COPY koreid-platform/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY koreid-platform/sql_event_store.py /app/sql_event_store.py
ARG CACHEBUST=0
# Canonical shared doctrine primitive (single source of truth).
COPY shared/koreid.py /app/
# Service modules.
COPY koreid-platform/domain.py koreid-platform/crypto.py koreid-platform/validators.py \
     koreid-platform/risk.py koreid-platform/store.py koreid-platform/webauthn.py \
     koreid-platform/vc.py koreid-platform/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
