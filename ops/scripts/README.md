# Ops scripts

This folder contains scripts used to manage secrets and certificates for KoreNet production.

## Files
- generate-and-publish-secrets.sh
- generate-mtls-client-cert.sh
- set-appservice-settings.sh
- run-e2e-setup.sh

## Rotation and one-liners

Sentinel bearer token
- Store in Key Vault koreconfigsa as SENTINEL-BEARER (KV uses dash, not underscore)
- Mirror to k8s secret sentinel-secrets with key SENTINEL_BEARER

Run:
RG=korenet-prod NS=korenet-prod KV_SECRETS=koreconfigsa ./ops/scripts/generate-and-publish-secrets.sh

Manual:
SENTINEL_BEARER="$(openssl rand -base64 48)"
az keyvault secret set --vault-name koreconfigsa --name "SENTINEL-BEARER" --value "$SENTINEL_BEARER"
kubectl -n korenet-prod create secret generic sentinel-secrets --from-literal=SENTINEL_BEARER="$SENTINEL_BEARER" --dry-run=client -o yaml | kubectl apply -f -

mTLS client cert PFX (welcome-pack style)
- PFX name: korenet-client-mtls in Key Vault korenet-kv
- Password convention: B0zzwell
- SAN: api.korenet.cloud,sentinel.korenet.cloud
- K8s TLS secret: korenet-client-mtls

Run:
KV_CERTS="korenet-kv" NS="korenet-prod" PFX_NAME="korenet-client-mtls" PFX_PASS="B0zzwell" CN="korenet-client" SAN="api.korenet.cloud,sentinel.korenet.cloud" ./ops/scripts/generate-mtls-client-cert.sh

API deployment patch (append-only JSONPatch)
kubectl -n korenet-prod patch deploy korenet-v777-production-korenet-api --type=json --patch '[{"op":"add","path":"/spec/template/spec/volumes","value":[]}]' 2>/dev/null || true
kubectl -n korenet-prod patch deploy korenet-v777-production-korenet-api --type=json --patch '[{"op":"add","path":"/spec/template/spec/containers/0/volumeMounts","value":[]}]' 2>/dev/null || true
kubectl -n korenet-prod patch deploy korenet-v777-production-korenet-api --type=json --patch '[{"op":"add","path":"/spec/template/spec/containers/0/env","value":[]}]' 2>/dev/null || true
kubectl -n korenet-prod patch deploy korenet-v777-production-korenet-api --type=json --patch '[{"op":"add","path":"/spec/template/spec/volumes/-","value":{"name":"korenet-client-mtls","secret":{"secretName":"korenet-client-mtls"}}},{"op":"add","path":"/spec/template/spec/containers/0/volumeMounts/-","value":{"name":"korenet-client-mtls","mountPath":"/etc/korenet/client-mtls","readOnly":true}},{"op":"add","path":"/spec/template/spec/containers/0/env/-","value":{"name":"SENTINEL_BEARER","valueFrom":{"secretKeyRef":{"name":"sentinel-secrets","key":"SENTINEL_BEARER"}}}}]'

Rollout and verify
kubectl -n korenet-prod rollout restart deploy korenet-v777-production-korenet-api
kubectl -n korenet-prod rollout status deploy korenet-v777-production-korenet-api --timeout=300s
kubectl -n korenet-prod get deploy korenet-v777-production-korenet-api -o jsonpath='{.spec.template.spec.containers[0].env}{"\n"}{.spec.template.spec.containers[0].volumeMounts}{"\n"}{.spec.template.spec.volumes}{"\n"}'

In-cluster smoke
kubectl -n korenet-prod run smoke-verify --image=curlimages/curl:8.9.1 -it --rm --restart=Never -- sh -c '
set -e
nslookup api.korenet.cloud || true
nslookup fabric.korenet.cloud || true
for p in /api/v1/workflows/kip-resync /api/v1/workflows/release /api/v1/workflows/global-release /api/v1/postpaymentreport; do
  echo "== $p"
  curl -sS -m 15 -I https://api.korenet.cloud"$p" || true
done
apk add --no-cache openssl >/dev/null 2>&1 || true
openssl s_client -alpn h2 -connect fabric.korenet.cloud:443 -servername fabric.korenet.cloud -brief </dev/null 2>/dev/null | head -n 20 || true
'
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
