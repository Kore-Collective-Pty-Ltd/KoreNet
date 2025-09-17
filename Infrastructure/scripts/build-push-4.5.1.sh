#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

VERSION="4.5.1"
ACR_NAME="korenetsacr"
ACR_LOGIN_SERVER="${ACR_NAME}.azurecr.io"

if [[ -n "${AZURE_SERVICE_PRINCIPAL_JSON:-}" ]]; then
  CLIENT_ID=$(jq -r '.clientId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  CLIENT_SECRET=$(jq -r '.clientSecret' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  TENANT_ID=$(jq -r '.tenantId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  SUB_ID=$(jq -r '.subscriptionId' <<<"$AZURE_SERVICE_PRINCIPAL_JSON")
  az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" >/dev/null
  az account set --subscription "$SUB_ID"
fi

echo "Logging into ACR: $ACR_NAME"
az acr login --name "$ACR_NAME" >/dev/null

pushd "$(git rev-parse --show-toplevel)" >/dev/null

API_DOCKERFILE="KoreNet.API/Dockerfile"
if [[ ! -f "$API_DOCKERFILE" ]]; then
  echo "Missing $API_DOCKERFILE"; exit 1
fi

echo "Building ${ACR_LOGIN_SERVER}/korenet/api:${VERSION}"
docker build -t "${ACR_LOGIN_SERVER}/korenet/api:${VERSION}" -f "$API_DOCKERFILE" .

echo "Pushing ${ACR_LOGIN_SERVER}/korenet/api:${VERSION}"
docker push "${ACR_LOGIN_SERVER}/korenet/api:${VERSION}"

echo "Tagging korebridge-module image from korenet/api:${VERSION}"
docker tag "${ACR_LOGIN_SERVER}/korenet/api:${VERSION}" "${ACR_LOGIN_SERVER}/korenet/korebridge-module:${VERSION}"
docker push "${ACR_LOGIN_SERVER}/korenet/korebridge-module:${VERSION}"

maybe_build_chart_image () {
  local chart_dir="$1"
  local repo="$2"
  if [[ -d "$chart_dir" && -f "${chart_dir}/Dockerfile" ]]; then
    echo "Building ${ACR_LOGIN_SERVER}/${repo}:${VERSION} from ${chart_dir}"
    docker build -t "${ACR_LOGIN_SERVER}/${repo}:${VERSION}" "${chart_dir}"
    docker push "${ACR_LOGIN_SERVER}/${repo}:${VERSION}"
  else
    echo "Skipping build for ${repo} (no Dockerfile in ${chart_dir})"
  fi
}

maybe_build_chart_image "Infrastructure/helm/korenet-umbrella/charts/bitcoin-service" "korenet/bitcoin-service"
maybe_build_chart_image "Infrastructure/helm/korenet-umbrella/charts/cryptohost-service" "korenet/cryptohost-service"
maybe_build_chart_image "Infrastructure/helm/korenet-umbrella/charts/fabric-data" "korenet/fabric-data"

popd >/dev/null

echo "Done. Verify tags:"
echo "  az acr repository show-tags --name ${ACR_NAME} --repository korenet/api | grep ${VERSION} || true"
echo "  az acr repository show-tags --name ${ACR_NAME} --repository korenet/korebridge-module | grep ${VERSION} || true"
