#!/usr/bin/env bash
set -euo pipefail

RG="${RG:-korenet-prod}"
NS="${NS:-korenet-prod}"
KV_CERTS="${KV_CERTS:-korenet-kv}"
CN="${CN:-korenet-client}"
SAN="${SAN:-api.korenet.cloud,sentinel.korenet.cloud}"
DAYS="${DAYS:-395}"
ALG="${ALG:-rsa:2048}"
PFX_NAME="${PFX_NAME:-korenet-client-mtls}"
OUT_DIR="${OUT_DIR:-/tmp/korenet-mtls}"

mkdir -p "${OUT_DIR}"
KEY="${OUT_DIR}/client.key"
CSR="${OUT_DIR}/client.csr"
CRT="${OUT_DIR}/client.crt"
EXT="${OUT_DIR}/client.ext"
PFX="${OUT_DIR}/client.pfx"

if ! command -v openssl >/dev/null 2>&1; then
  echo "openssl not found" >&2
  exit 1
fi
if ! command -v az >/dev/null 2>&1; then
  echo "Azure CLI not found" >&2
  exit 1
fi
if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl not found" >&2
  exit 1
fi
if ! az account show >/dev/null 2>&1; then
  echo "Azure CLI not logged in. Run: az login --service-principal -u <APP_ID> -p <PASSWORD> --tenant <TENANT>" >&2
  exit 1
fi

IFS=',' read -r -a SAN_ARR <<< "${SAN}"
SAN_LINE="subjectAltName="
for i in "${!SAN_ARR[@]}"; do
  DNS="DNS:${SAN_ARR[$i]}"
  if [[ $i -eq 0 ]]; then SAN_LINE="${SAN_LINE}${DNS}"; else SAN_LINE="${SAN_LINE},${DNS}"; fi
done

cat > "${EXT}" <<EOF
${SAN_LINE}
extendedKeyUsage=clientAuth
keyUsage=digitalSignature,keyEncipherment
EOF

echo "Generating private key and CSR"
openssl req -newkey "${ALG}" -nodes -keyout "${KEY}" -subj "/CN=${CN}/O=Kore Collective" -out "${CSR}"
echo "Self-signing certificate for ${DAYS} days with SANs: ${SAN}"
openssl x509 -req -in "${CSR}" -signkey "${KEY}" -days "${DAYS}" -out "${CRT}" -extfile "${EXT}"

PFX_PASS="${PFX_PASS:-$(openssl rand -base64 32)}"
echo "Creating PFX bundle"
openssl pkcs12 -export -out "${PFX}" -inkey "${KEY}" -in "${CRT}" -passout pass:"${PFX_PASS}"

echo "Importing PFX into Key Vault ${KV_CERTS} as certificate ${PFX_NAME}"
set +e
az keyvault certificate import --vault-name "${KV_CERTS}" --name "${PFX_NAME}" --file "${PFX}" --password "${PFX_PASS}" >/dev/null 2>&1
CERT_IMPORT_RC=$?
set -e
if [[ ${CERT_IMPORT_RC} -ne 0 ]]; then
  echo "Certificate import failed; storing as secrets ${PFX_NAME} and ${PFX_NAME}-pass"
  az keyvault secret set --vault-name "${KV_CERTS}" --name "${PFX_NAME}" --file "${PFX}" >/dev/null
  az keyvault secret set --vault-name "${KV_CERTS}" --name "${PFX_NAME}-pass" --value "${PFX_PASS}" >/dev/null
else
  echo "Storing PFX password as secret ${PFX_NAME}-pass"
  az keyvault secret set --vault-name "${KV_CERTS}" --name "${PFX_NAME}-pass" --value "${PFX_PASS}" >/dev/null
fi

echo "Creating/Updating k8s TLS secret korenet-client-mtls in ${NS}"
kubectl -n "${NS}" create secret tls korenet-client-mtls \
  --cert="${CRT}" --key="${KEY}" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Done. Verify:"
echo " - az keyvault certificate show --vault-name ${KV_CERTS} --name ${PFX_NAME} || az keyvault secret show --vault-name ${KV_CERTS} --name ${PFX_NAME}"
echo " - az keyvault secret show --vault-name ${KV_CERTS} --name ${PFX_NAME}-pass"
echo " - kubectl -n ${NS} get secret korenet-client-mtls -o yaml | grep tls.crt -n"
