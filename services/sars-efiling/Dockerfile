# SARS eFiling connector (EMP201 declaration lifecycle + gated channel submit).
#   az acr build --registry korenetsacr --image sars-efiling:TAG \
#     --file services/sars-efiling/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY sars-efiling/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY sars-efiling/money.py sars-efiling/emp201.py sars-efiling/channels.py \
     sars-efiling/domain.py sars-efiling/store.py sars-efiling/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
