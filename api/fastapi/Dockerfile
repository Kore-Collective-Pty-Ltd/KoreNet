FROM python:3.11-slim-bookworm
LABEL version="7.7.12"

WORKDIR /app

# Install Microsoft ODBC Driver 18 for SQL Server (required by pyodbc).
# python:3.11-slim-bookworm is Debian 12; use the Microsoft Debian 12 repository.
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb     && apt-get update     && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 libcurl4 unixodbc     && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb

# Copy requirements first for better caching (all deps use binary wheels, no gcc needed)
COPY api/fastapi/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code and shared infrastructure package
COPY api/fastapi/ .
COPY korenet_infrastructure/ korenet_infrastructure/
COPY config/runbooks/rb-autonomous-operator-access-v1.yaml config/runbooks/rb-autonomous-operator-access-v1.yaml
COPY governance/bank-root/ governance/bank-root/
COPY config/governance/ config/governance/

# Expose port
EXPOSE 8080

# Run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
