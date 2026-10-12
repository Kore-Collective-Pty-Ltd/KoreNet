# KoreTreasury (propose-only; no cash movement / sweep settlement execution).
#   az acr build --registry korenetsacr --image koretreasury:TAG \
#     --file services/koretreasury/Dockerfile services
FROM python:3.11-slim-bookworm
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
     && apt-get update \
     && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \
     && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb
WORKDIR /app
COPY koretreasury/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY koretreasury/money.py koretreasury/liquidity.py koretreasury/domain.py \
     koretreasury/store.py koretreasury/mirror.py koretreasury/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
