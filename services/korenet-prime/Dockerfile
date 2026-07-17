# KoreNet Prime — Agent OS control plane.
# Build context is the services/ directory (mirrors benjii-prime) so shared
# doctrine modules can be added later without changing the build invocation:
#   az acr build --registry korenetsacr --image korenet-prime:TAG \
#     --file services/korenet-prime/Dockerfile services
FROM python:3.11-slim
WORKDIR /app
COPY korenet-prime/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY korenet-prime/db.py korenet-prime/embeddings.py korenet-prime/eventfabric.py korenet-prime/memory.py korenet-prime/registry.py korenet-prime/trust.py korenet-prime/commandcentre.py korenet-prime/knowledgegraph.py korenet-prime/fleet_seed.py korenet-prime/app.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
