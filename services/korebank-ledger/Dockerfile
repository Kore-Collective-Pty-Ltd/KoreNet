# KoreBank Core Ledger & ISO20022 Payments Hub (propose-only; never executes).
# Build context is services/ so shared modules are available if needed:
#   az acr build --registry korenetsacr --image korebank-ledger:TAG \
#     --file services/korebank-ledger/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korebank-ledger/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korebank-ledger/money.py korebank-ledger/iso20022.py korebank-ledger/domain.py \
     korebank-ledger/store.py korebank-ledger/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
