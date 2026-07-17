# KoreLimit (propose-only; no override-approval / breach-remediation execution).
#   az acr build --registry korenetsacr --image korelimit:TAG \
#     --file services/korelimit/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korelimit/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korelimit/money.py korelimit/limits.py korelimit/domain.py \
     korelimit/store.py korelimit/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
