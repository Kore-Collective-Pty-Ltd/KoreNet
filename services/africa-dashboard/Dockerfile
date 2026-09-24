# Dedicated KoreNet Africa Dashboard image.
#
# Derived FROM the platform gateway image so it inherits the EXACT
# korenet_infrastructure tree + dependencies (including the read-only
# /api/africa-dashboard router added in PR #6007) with zero drift. This image
# runs ONLY the slim africa app (services/africa-dashboard/app.py) — no
# create_app, no rail dispatcher, no payment/settlement endpoints.
#
# BASE_IMAGE is a >=#6007 korenet-infrastructure-fastapi build. Bump it to roll
# the dashboard forward with the platform image.
ARG BASE_IMAGE=korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:48e766f422ae
FROM ${BASE_IMAGE}

WORKDIR /app

# PYTHONDONTWRITEBYTECODE so a read-only root filesystem cannot break imports.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY services/africa-dashboard/app.py /app/africa_dashboard_service.py

EXPOSE 8080

CMD ["uvicorn", "africa_dashboard_service:app", "--host", "0.0.0.0", "--port", "8080"]
