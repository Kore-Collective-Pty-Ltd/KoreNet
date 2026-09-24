# KorePricing (propose-only; no P&L booking execution).
#   az acr build --registry korenetsacr --image korepricing:TAG \
#     --file services/korepricing/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korepricing/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korepricing/money.py korepricing/pricing.py korepricing/domain.py \
     korepricing/store.py korepricing/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
