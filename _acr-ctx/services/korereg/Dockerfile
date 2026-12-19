# KoreReg (propose-only; no regulator submission / SAR filing execution).
#   az acr build --registry korenetsacr --image korereg:TAG \
#     --file services/korereg/Dockerfile services
FROM python:3.11-slim-bookworm
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 libcurl4 unixodbc \
    && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb
WORKDIR /app
COPY korereg/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY korereg/sql_event_store.py /app/sql_event_store.py
ARG CACHEBUST=0
COPY korereg/money.py korereg/identifiers.py korereg/domain.py \
     korereg/store.py korereg/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
