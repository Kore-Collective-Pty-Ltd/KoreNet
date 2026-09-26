# KoreKYC register sync — event-driven KoreKYC decision -> korebank-kyc-register.
#   az acr build --registry korenetsacr --image korekyc-register-sync:TAG \
#     --file services/korekyc-register-sync/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korekyc-register-sync/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY korekyc-register-sync/register_sync.py korekyc-register-sync/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
CMD ["python", "app.py"]
