# KoreTradeX authenticated trade operations (financial settlement approval-gated).
#   az acr build --registry korenetsacr --image koretradex-platform:TAG \
#     --file services/koretradex-platform/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY koretradex-platform/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY koretradex-platform/money.py koretradex-platform/finance.py \
     koretradex-platform/ucp.py koretradex-platform/risk.py \
     koretradex-platform/domain.py koretradex-platform/store.py \
     koretradex-platform/auth.py koretradex-platform/app.py /app/
COPY shared/ecosystem_control_center.py /app/
COPY shared/omegafinal_product_fabric.v1.json /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
