# KoreNet Omega 10 — Settlement Intelligence Engine
#
# Build context is this service directory:
#   az acr build --registry korenetsacr \
#     --image omega10-settlement-intelligence:TAG \
#     --file services/omega10/settlement-intelligence/Dockerfile \
#     services/omega10/settlement-intelligence
FROM python:3.11-slim-bookworm
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc libcurl4 \
    && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb

WORKDIR /app

# System deps kept minimal; scikit-learn/numpy ship manylinux wheels.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Cache-bust: bump CACHEBUST (--build-arg) to force a fresh source copy.
ARG CACHEBUST=0
COPY sie/ /app/sie/
COPY app.py /app/app.py
# Optional: a pre-trained model can be baked in (or mounted at SIE_MODEL_PATH).
COPY models/ /app/models/

RUN useradd -m -u 1000 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080
ENV HEALTH_PORT=8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
