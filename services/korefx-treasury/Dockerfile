# KoreFX Treasury (propose-only; no value execution).
#   az acr build --registry korenetsacr --image korefx-treasury:TAG \
#     --file services/korefx-treasury/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korefx-treasury/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korefx-treasury/money.py korefx-treasury/fxrate.py korefx-treasury/domain.py \
     korefx-treasury/store.py korefx-treasury/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
