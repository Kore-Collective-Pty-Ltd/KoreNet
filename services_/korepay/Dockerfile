# KorePay (propose-only; no payment / batch submission / collection execution).
#   az acr build --registry korenetsacr --image korepay:TAG \
#     --file services/korepay/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korepay/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korepay/money.py korepay/iban.py korepay/domain.py \
     korepay/store.py korepay/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
