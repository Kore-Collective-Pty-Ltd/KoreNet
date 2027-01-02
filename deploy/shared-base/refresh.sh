#!/usr/bin/env bash
# Refresh korenet-shared-base from a validated korenet-api production tag.
# Usage: ./refresh.sh 20261224-main-lickfix1 2026.12.24
set -euo pipefail
SRC_TAG="${1:?source korenet-api tag}"; DATED="${2:?dated snapshot tag, e.g. 2026.12.24}"
az acr import --name korenetsacr \
  --source "korenetsacr.azurecr.io/korenet-api:${SRC_TAG}" \
  --image "korenet-shared-base:${DATED}" --force
az acr import --name korenetsacr \
  --source "korenetsacr.azurecr.io/korenet-api:${SRC_TAG}" \
  --image "korenet-shared-base:1" --force
echo "shared-base refreshed: :1 and :${DATED} now track korenet-api:${SRC_TAG}"
