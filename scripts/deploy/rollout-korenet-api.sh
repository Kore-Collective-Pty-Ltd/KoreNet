#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:?IMAGE required (registry.azurecr.io/repo:tag)}"
ROLLED=0

for NS in default korenet; do
  for DEP in korenet-korenet-api korenet-akskoreneet-korenet-api korenet-api; do
    if kubectl get deployment "${DEP}" -n "${NS}" >/dev/null 2>&1; then
      CONTAINER="$(kubectl get deployment "${DEP}" -n "${NS}" -o jsonpath='{.spec.template.spec.containers[0].name}')"
      echo "Updating ${NS}/${DEP} -> ${IMAGE}"
      kubectl set image "deployment/${DEP}" "${CONTAINER}=${IMAGE}" -n "${NS}"
      kubectl rollout status "deployment/${DEP}" -n "${NS}" --timeout=600s
      ROLLED=$((ROLLED + 1))
    fi
  done
done

if [ "${ROLLED}" -eq 0 ]; then
  echo "No KoreNet.API deployments found to update"
  exit 1
fi

echo "Rolled out ${ROLLED} deployment(s)"
