# KoreFees (propose-only; no fee-charge / rebate-payout execution).
#   az acr build --registry korenetsacr --image korefees:TAG \
#     --file services/korefees/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korefees/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korefees/money.py korefees/fees.py korefees/domain.py \
     korefees/store.py korefees/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
