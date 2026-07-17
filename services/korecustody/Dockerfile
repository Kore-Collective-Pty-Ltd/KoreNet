# KoreCustody (propose-only; no asset/value execution).
#   az acr build --registry korenetsacr --image korecustody:TAG \
#     --file services/korecustody/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korecustody/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korecustody/money.py korecustody/isin.py korecustody/domain.py \
     korecustody/store.py korecustody/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
