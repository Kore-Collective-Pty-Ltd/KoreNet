# SuperNode Autonomous Operations Controller (OMEGA777 Part XIII).
# Build context is a staged directory (see pipelines/deploy-supernode-autoops.yml):
#   ctx/requirements.txt
#   ctx/supernode_autoops/
#   ctx/config/supernodes/supernode-registry.v1.yaml
#   ctx/config/supernodes/certification-matrix.v1.json
# The registry is baked in so each image is pinned to one reviewed desired state.
FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY supernode_autoops /app/supernode_autoops
COPY config/supernodes/supernode-registry.v1.yaml config/supernodes/certification-matrix.v1.json /app/config/supernodes/
RUN useradd -m -u 1000 appuser
USER 1000
ENTRYPOINT ["python", "-m", "supernode_autoops"]
