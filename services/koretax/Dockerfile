# KoreTax (propose-only; no tax filing / withholding remittance execution).
#   az acr build --registry korenetsacr --image koretax:TAG \
#     --file services/koretax/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY koretax/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY koretax/money.py koretax/tax.py koretax/domain.py \
     koretax/store.py koretax/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
