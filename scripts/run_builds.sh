#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPTS_DIR="$REPO_ROOT/scripts"
BUILD_LIST="$REPO_ROOT/build_list.csv"
MISSING_LIST="$REPO_ROOT/missing_tags.csv"
PRESENT_LIST="$REPO_ROOT/present_tags.csv"
FILTERED_BUILD_LIST="$REPO_ROOT/build_list_missing.csv"
LOG_DIR="$REPO_ROOT/logs"
mkdir -p "$LOG_DIR"

TAG="${TAG:-7.7.7}"
ACR_NAME="${ACR_NAME:-korenetsacr}"
ACR_FQDN="${ACR_FQDN:-${ACR_NAME}.azurecr.io}"
PARALLEL="${PARALLEL:-8}"

need_tool() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required tool: $1" >&2
    exit 1
  fi
}

need_tool jq
need_tool az
need_tool docker
need_tool bash

if [ -n "${Azure_Service_Principal:-}" ]; then
  sp_json="$Azure_Service_Principal"
  clientId="$(echo "$sp_json" | jq -r '.clientId // .appId // empty')"
  clientSecret="$(echo "$sp_json" | jq -r '.clientSecret // .password // empty')"
  tenantId="$(echo "$sp_json" | jq -r '.tenantId // .tenant // empty')"

  if [ -n "$clientId" ] && [ -n "$clientSecret" ] && [ -n "$tenantId" ]; then
    echo "Logging in to Azure with Service Principal"
    az login --service-principal -u "$clientId" -p "$clientSecret" --tenant "$tenantId" >/dev/null
  fi
fi

echo "Logging in to ACR: $ACR_NAME"
az acr login --name "$ACR_NAME" >/dev/null

if [ -n "${ACR_USERNAME:-}" ] && [ -n "${ACR_PASSWORD:-}" ]; then
  echo "Docker login to $ACR_FQDN with provided username/password"
  echo "$ACR_PASSWORD" | docker login "$ACR_FQDN" -u "$ACR_USERNAME" --password-stdin >/dev/null
fi

echo "Generating build list from manifests and modules.json"
bash "$SCRIPTS_DIR/gen_build_list.sh" "$BUILD_LIST" >/dev/null

echo "Inventory existing tags in ACR"
ACR_NAME="$ACR_NAME" TAG="$TAG" bash "$SCRIPTS_DIR/inventory_acr_tags.sh" "$BUILD_LIST" "$MISSING_LIST" "$PRESENT_LIST" >/dev/null

echo "Filtering build list to only missing images"
echo "status,module,repo,dockerfile,context" > "$FILTERED_BUILD_LIST"
tail -n +2 "$MISSING_LIST" | while IFS=, read -r module repo tag; do
  awk -F',' -v m="$module" -v r="$repo" 'NR==1{next} $2==m && $3==r {print "OK,"$2","$3","$4","$5}' "$BUILD_LIST"
done >> "$FILTERED_BUILD_LIST"

missing_count=$(($(wc -l < "$MISSING_LIST")-1))
if [ "$missing_count" -le 0 ]; then
  echo "No missing images for tag $TAG. Nothing to build."
  exit 0
fi

echo "Building and pushing $missing_count image(s) in parallel (P=$PARALLEL)"
PARALLEL="$PARALLEL" ACR_FQDN="$ACR_FQDN" TAG="$TAG" LOG_DIR="$LOG_DIR" bash "$SCRIPTS_DIR/build_push_parallel.sh" "$FILTERED_BUILD_LIST"

echo "Verifying pushed tags"
ACR_NAME="$ACR_NAME" TAG="$TAG" bash "$SCRIPTS_DIR/inventory_acr_tags.sh" "$BUILD_LIST" "$MISSING_LIST" "$PRESENT_LIST" >/dev/null

echo "Done. Reports:"
echo "  Build list:         $BUILD_LIST"
echo "  Missing before:     $MISSING_LIST"
echo "  Present after:      $PRESENT_LIST"
echo "  Filtered buildlist: $FILTERED_BUILD_LIST"
echo "  Logs:               $LOG_DIR"
