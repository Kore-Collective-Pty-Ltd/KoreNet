# KoreCollateral (propose-only; no collateral/value execution).
#   az acr build --registry korenetsacr --image korecollateral:TAG \
#     --file services/korecollateral/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korecollateral/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korecollateral/money.py korecollateral/haircut.py korecollateral/domain.py \
     korecollateral/store.py korecollateral/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
