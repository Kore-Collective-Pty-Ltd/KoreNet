# Ops scripts

This folder contains scripts to manage production secrets, certificates, rollout diagnostics, and in-cluster smokes for KoreNet on AKS.

Files
- generate-and-publish-secrets.sh
- generate-mtls-client-cert.sh
- set-appservice-settings.sh
- run-e2e-setup.sh
- diag-api-rollout.sh
- smoke-in-cluster.sh

Rotation and one-liners

Sentinel bearer token
- Store in Key Vault koreconfigsa as SENTINEL-BEARER (KV uses dash)
- Mirror to k8s secret sentinel-secrets with key SENTINEL_BEARER

Run:
RG=korenet-prod NS=korenet-prod KV_SECRETS=koreconfigsa ./ops/scripts/generate-and-publish-secrets.sh

Manual:
SENTINEL_BEARER="$(openssl rand -base64 48)"
az keyvault secret set --vault-name koreconfigsa --name "SENTINEL-BEARER" --value "$SENTINEL_BEARER"
kubectl -n korenet-prod create secret generic sentinel-secrets --from-literal=SENTINEL_BEARER="$SENTINEL_BEARER" --dry-run=client -o yaml | kubectl apply -f -

mTLS client cert PFX (welcome-pack style)
- PFX name: korenet-client-mtls in Key Vault korenet-kv
- Password convention: <redacted:rotate>
- SAN: api.korenet.cloud,sentinel.korenet.cloud
- K8s TLS secret: korenet-client-mtls

Run:
KV_CERTS="korenet-kv" NS="korenet-prod" PFX_NAME="korenet-client-mtls" PFX_PASS="<redacted:rotate>" CN="korenet-client" SAN="api.korenet.cloud,sentinel.korenet.cloud" ./ops/scripts/generate-mtls-client-cert.sh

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
NS=korenet-prod ./ops/scripts/smoke-in-cluster.sh

Diagnostics
NS=korenet-prod DEP=korenet-v777-production-korenet-api ./ops/scripts/diag-api-rollout.sh

Notes
- Do not store actual secret values in git. Apply via CI or secure operator shells.
- Ensure Azure CLI is logged in with service principal and kubectl context points to the production AKS cluster before running.
