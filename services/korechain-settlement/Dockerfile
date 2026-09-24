# KoreChain Settlement & Tokenization (propose-only; no on-chain execution).
#   az acr build --registry korenetsacr --image korechain-settlement:TAG \
#     --file services/korechain-settlement/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korechain-settlement/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korechain-settlement/tokenamount.py korechain-settlement/domain.py \
     korechain-settlement/store.py korechain-settlement/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
