# Overlay: ship the updated fleet-heartbeat router onto the live Python
# korenet-infrastructure-fastapi image backing the in-cluster `fastapi` service.
# The base image already wires fleet_heartbeat_router into app.py; this overlay
# changes only the router implementation, avoiding drift in the rest of the API.
#
# Base = the exact image the default/fastapi deployment currently runs.
FROM korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:7.7.7

# Dir is writable by the runtime user, so no USER change is needed; non-root is
# preserved from the base image.
COPY fleet_heartbeat_router.py /app/korenet_infrastructure/api/fleet_heartbeat_router.py
