# GENERATED Dockerfile — produced by remediate_estate_gaps.py
# Review entrypoint, ports and secrets before any deployment.
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN if [ -f requirements.txt ]; then pip install --no-cache-dir -r requirements.txt; fi
CMD ["python", "validate-bitcoin-bridge-collection.py"]
