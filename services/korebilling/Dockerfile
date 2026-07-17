# KoreBilling (propose-only; no charge / refund execution).
#   az acr build --registry korenetsacr --image korebilling:TAG \
#     --file services/korebilling/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korebilling/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korebilling/money.py korebilling/billing.py korebilling/domain.py \
     korebilling/store.py korebilling/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
