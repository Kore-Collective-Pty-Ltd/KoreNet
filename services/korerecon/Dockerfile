# KoreRecon (propose-only; no corrective-adjustment posting execution).
#   az acr build --registry korenetsacr --image korerecon:TAG \
#     --file services/korerecon/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korerecon/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korerecon/money.py korerecon/matching.py korerecon/domain.py \
     korerecon/store.py korerecon/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
