# KoreCollect (propose-only; no debt-writeoff / notice-dispatch execution).
#   az acr build --registry korenetsacr --image korecollect:TAG \
#     --file services/korecollect/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korecollect/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korecollect/money.py korecollect/aging.py korecollect/domain.py \
     korecollect/store.py korecollect/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
