#!/usr/bin/env bash
#
# build.sh — build and push the KoreNet Tenant Portal container image
# to the Azure Container Registry `korenetsaacr`.
#
# Usage: ./Scripts/korenet-portal/build.sh <version>
#
# Example: ./Scripts/korenet-portal/build.sh 7.7.7
#
# Policy: no `latest` tags. Every image is pinned to an explicit semver.

set -euo pipefail

VERSION="${1:-}"
if [[ -z "$VERSION" ]]; then
  echo "usage: $0 <version>   e.g. $0 7.7.7" >&2
  exit 2
fi

if [[ "$VERSION" == "latest" ]]; then
  echo "ERROR: KoreNet production images must not use the 'latest' tag." >&2
  exit 2
fi

REGISTRY="${REGISTRY:-korenetsaacr}"
IMAGE="${IMAGE:-korenet-portal}"
CONTEXT="${CONTEXT:-$(cd "$(dirname "$0")/../.." && pwd)/korenet_portal}"

if [[ ! -d "$CONTEXT" ]]; then
  echo "ERROR: build context not found at $CONTEXT" >&2
  echo "Set CONTEXT=/path/to/korenet_portal if the source lives elsewhere." >&2
  exit 2
fi

echo "==> building ${REGISTRY}.azurecr.io/${IMAGE}:${VERSION} from ${CONTEXT}"
az acr build \
  --registry "$REGISTRY" \
  --image "${IMAGE}:${VERSION}" \
  --file "${CONTEXT}/Dockerfile" \
  "$CONTEXT"

echo "==> done. Image: ${REGISTRY}.azurecr.io/${IMAGE}:${VERSION}"
echo "==> to roll the cluster onto this image:"
echo "    kubectl -n korenet set image deployment/korenet-portal portal=${REGISTRY}.azurecr.io/${IMAGE}:${VERSION}"
echo "    kubectl -n korenet rollout status deployment/korenet-portal"
