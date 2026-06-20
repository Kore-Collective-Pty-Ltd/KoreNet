#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NAMESPACE="${NAMESPACE:-korenet}"
REQUIRED_TAG="${REQUIRED_TAG:-4.5.1}"

kubectl get ns "$NAMESPACE" >/dev/null 2>&1

OUTDATED=0
readarray -t DEPLOY_LINES < <(kubectl -n "$NAMESPACE" get deploy -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .spec.template.spec.containers[*]}{.image}{" "}{end}{"\n"}{end}')
for line in "${DEPLOY_LINES[@]}"; do
  name="$(awk '{print $1}' <<<"$line")"
  images="$(cut -d' ' -f2- <<<"$line" | xargs)"
  if [[ -z "$name" || -z "$images" ]]; then
    continue
  fi
  if ! grep -q ":${REQUIRED_TAG}\b" <<<"$images"; then
    echo "Outdated: $name -> $images"
    OUTDATED=$((OUTDATED+1))
    kubectl -n "$NAMESPACE" rollout restart deploy "$name" || true
  fi
done

echo "Outdated deployments found: $OUTDATED"
