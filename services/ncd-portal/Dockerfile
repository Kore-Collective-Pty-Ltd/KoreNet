FROM python:3.11-slim

RUN echo 'Acquire::Retries "10";' > /etc/apt/apt.conf.d/80retries \
    && echo 'Acquire::http::Timeout "120";' >> /etc/apt/apt.conf.d/80retries \
    && echo 'Acquire::https::Timeout "120";' >> /etc/apt/apt.conf.d/80retries \
    && for i in 1 2 3 4 5; do \
        apt-get update && apt-get install -y --no-install-recommends libreoffice-writer \
        && rm -rf /var/lib/apt/lists/* && break; \
        echo "apt retry $i failed, sleeping 30s..."; sleep 30; rm -rf /var/lib/apt/lists/*; \
    done

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080
CMD ["python", "-m", "gunicorn", "--bind", "0.0.0.0:8080", "--timeout", "300", "--workers", "1", "app:app"]
