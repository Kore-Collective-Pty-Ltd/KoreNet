# Overlay: ship the fleet-heartbeat endpoints onto the LIVE Python korenet-api
# image that actually backs the `korenet-api` service (deployment
# korenet-korenet-api). Only app.py's heartbeat wiring + the new router file are
# added; app.py has no other change since this base image, so drift is nil.
#
# Base = the exact image the service currently runs.
FROM korenetsacr.azurecr.io/korenet-api:zt-policy-25b-fix2-20260626

# Files staged from committed HEAD (not the working tree). Dir is writable by the
# runtime user (korenet/999), so no USER change is needed; non-root is preserved.
COPY fleet_heartbeat_router.py /app/korenet_infrastructure/api/fleet_heartbeat_router.py
COPY app.py /app/korenet_infrastructure/api/app.py
