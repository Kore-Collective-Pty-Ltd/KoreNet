# Golden Age System (G.A.S.) — evidence verification + genesis lifecycle.
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    unixodbc curl gnupg ca-certificates \
 && curl https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft.gpg \
 && echo "deb [signed-by=/usr/share/keyrings/microsoft.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" \
    > /etc/apt/sources.list.d/mssql.list \
 && apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY goldenage/ /app/goldenage/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "goldenage.app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
