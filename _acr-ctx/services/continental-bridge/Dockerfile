FROM python:3.12-slim-bookworm
# Build context is the repository root — the bridge domain library and its
# OMEGAFINAL catalogs ship inside the image with the service shell.
WORKDIR /app
COPY services/continental-bridge/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY korenet_infrastructure/__init__.py ./korenet_infrastructure/__init__.py
COPY korenet_infrastructure/bridges/__init__.py ./korenet_infrastructure/bridges/__init__.py
COPY korenet_infrastructure/bridges/continental_bridge ./korenet_infrastructure/bridges/continental_bridge
COPY OMEGAFINAL-LIBRARY/27_BRIDGES ./OMEGAFINAL-LIBRARY/27_BRIDGES
COPY services/continental-bridge/cb ./cb
ENV BRIDGE_CATALOG_DIR=/app/OMEGAFINAL-LIBRARY/27_BRIDGES
EXPOSE 8080
CMD ["uvicorn", "cb.app:app", "--host", "0.0.0.0", "--port", "8080"]
