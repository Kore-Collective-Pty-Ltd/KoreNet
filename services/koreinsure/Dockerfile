# KoreInsure (propose-only; no premium refund / claim payout execution).
#   az acr build --registry korenetsacr --image koreinsure:TAG \
#     --file services/koreinsure/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY koreinsure/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY koreinsure/money.py koreinsure/premium.py koreinsure/domain.py \
     koreinsure/store.py koreinsure/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
