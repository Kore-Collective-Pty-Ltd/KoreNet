# KoreLend Deposits & Lending (propose-only; no value execution).
#   az acr build --registry korenetsacr --image korelend-platform:TAG \
#     --file services/korelend-platform/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korelend-platform/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korelend-platform/money.py korelend-platform/interest.py \
     korelend-platform/underwrite.py korelend-platform/domain.py \
     korelend-platform/store.py korelend-platform/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
