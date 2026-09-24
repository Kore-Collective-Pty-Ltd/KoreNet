# KoreReg (propose-only; no regulator submission / SAR filing execution).
#   az acr build --registry korenetsacr --image korereg:TAG \
#     --file services/korereg/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korereg/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korereg/money.py korereg/identifiers.py korereg/domain.py \
     korereg/store.py korereg/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
