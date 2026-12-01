# KoreBank Core Ledger & ISO20022 Payments Hub (propose-only; never executes).
# Build context is services/ so shared modules are available if needed:
#   az acr build --registry korenetsacr --image korebank-ledger:TAG \
#     --file services/korebank-ledger/Dockerfile services
FROM python:3.11-slim-bookworm
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 libcurl4 unixodbc \
    && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb
WORKDIR /app
COPY korebank-ledger/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY korebank-ledger/sql_event_store.py /app/sql_event_store.py
ARG CACHEBUST=0
# Canonical payment-truth contract (single source of truth in services/shared).
COPY shared/koreid.py shared/payment_truth.py /app/
COPY korebank-ledger/money.py korebank-ledger/iso20022.py korebank-ledger/domain.py \
     korebank-ledger/store.py korebank-ledger/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
