# KoreNet Memory Mesh — dedicated memory replication plane.
# Build context is this service directory:
#   az acr build --registry korenetsacr \
#     --image memory-mesh:TAG \
#     --file services/memory-mesh/Dockerfile \
#     services/memory-mesh
FROM python:3.11-slim-bookworm

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ARG CACHEBUST=0
COPY app.py /app/app.py

RUN useradd -m -u 1000 appuser \
    && mkdir -p /var/lib/memory-mesh \
    && chown -R appuser:appuser /app /var/lib/memory-mesh
USER appuser

EXPOSE 8080
ENV HEALTH_PORT=8080

CMD ["python", "app.py"]
