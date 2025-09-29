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

3) generate-and-publish-secrets.sh
   - Generates a new SENTINEL_BEARER (or uses provided), stores it in Key Vault (koreconfigsa), and mirrors to k8s secret sentinel-secrets in korenet-prod.
   - Also updates App Service settings to reference Key Vault.
   - Env:
     - RG (default: korenet-prod)
     - NS (default: korenet-prod)
     - KV_SECRETS (default: koreconfigsa)
     - APP (default: korenetapi-prod)
     - SENTINEL_BEARER (optional preset)

   Usage:
     RG=korenet-prod NS=korenet-prod KV_SECRETS=koreconfigsa APP=korenetapi-prod ./ops/scripts/generate-and-publish-secrets.sh

4) generate-mtls-client-cert.sh
   - Generates a client certificate/key, creates a PFX with strong password, imports to Key Vault (korenet-kv), stores the password as a separate secret, and creates/updates k8s TLS secret korenet-client-mtls.
   - Env:
     - RG (default: korenet-prod)
     - NS (default: korenet-prod)
     - KV_CERTS (default: korenet-kv)
     - CN (default: korenet-client)
     - SAN (default: api.korenet.cloud,sentinel.korenet.cloud)
     - DAYS (default: 395)
     - ALG (default: rsa:2048)
     - PFX_NAME (default: korenet-client-mtls)
     - PFX_PASS (optional preset)
     - OUT_DIR (default: /tmp/korenet-mtls)

   Usage:
     KV_CERTS=korenet-kv NS=korenet-prod CN=korenet-client SAN="api.korenet.cloud,sentinel.korenet.cloud" ./ops/scripts/generate-mtls-client-cert.sh

Notes:
- Do not store actual secret values in git. Apply via CI or secure operator shells.
- Ensure Azure CLI is logged in with the service principal and kubectl context points to the production AKS cluster before running.
