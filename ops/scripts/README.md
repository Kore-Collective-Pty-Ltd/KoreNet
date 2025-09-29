Scripts to configure production runtime

1) set-appservice-settings.sh
   - Updates Azure App Service app settings for KoreNet API (JWT, SENTINEL_BEARER, RabbitMQ, AlwaysOn)
   - Env:
     - RG (default: korenet-prod)
     - APP (default: korenetapi-prod)
     - KV (default: koreconfigsa)

2) create-k8s-secrets.sh
   - Creates k8s secrets in korenet-prod:
     - sentinel-secrets (key: SENTINEL_BEARER)
     - superadmin-bearer (key: SUPERADMIN_BEARER)
   - Env:
     - NS (default: korenet-prod)
     - SENTINEL_BEARER_VAL
     - SUPERADMIN_BEARER_VAL

Note: Do not store actual secret values in git. Apply via CI or secure operator shells.
