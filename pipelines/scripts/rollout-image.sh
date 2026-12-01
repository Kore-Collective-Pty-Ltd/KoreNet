#!/usr/bin/env bash
# Health-gated image rollout for one existing Deployment, with automatic rollback.
#
# Usage: rollout-image.sh <namespace> <deployment> <image> <health-path> <probe-path> <probe-ok-codes> [ENV=VALUE ...]
#   probe-ok-codes: '|'-separated HTTP codes that prove the new route is served (e.g. "200|401|403").
# Optional env: PROBE_BODY_REGEX (probe body must match), PORT (container port, default 8080),
#               ROLLOUT_TIMEOUT (default 900s), ALLOW_ARGO_MANAGED=true to proceed on ArgoCD-tracked workloads.
#
# Never creates a Deployment and never applies a full manifest: the live workload may
# carry config that the repository manifest does not, so only the image (and named env) change.
set -euo pipefail

NS="$1"; DEPLOY="$2"; IMAGE="$3"; HEALTH="$4"; PROBE="$5"; OK_CODES="$6"; shift 6
PORT="${PORT:-8080}"
TIMEOUT="${ROLLOUT_TIMEOUT:-900s}"

err() { echo "##vso[task.logissue type=error]$*"; }

if ! kubectl get "deployment/${DEPLOY}" -n "${NS}" >/dev/null 2>&1; then
  err "deployment/${DEPLOY} not found in namespace ${NS}; set the pipeline parameter to the live workload."
  kubectl get deployments -A -o custom-columns=NS:.metadata.namespace,NAME:.metadata.name,IMAGE:.spec.template.spec.containers[0].image \
    | grep -iE "NAME|${DEPLOY%%-*}" || true
  exit 1
fi

TRACKED="$(kubectl get "deployment/${DEPLOY}" -n "${NS}" -o json \
  | jq -r '[(.metadata.annotations // {} | keys[]), (.metadata.labels // {} | keys[])] | map(select(startswith("argocd.argoproj.io"))) | join(",")')"
if [ -n "${TRACKED}" ] && [ "${ALLOW_ARGO_MANAGED:-false}" != "true" ]; then
  err "deployment/${DEPLOY} is tracked by ArgoCD (${TRACKED}); selfHeal would revert kubectl set image. Update the ArgoCD source instead."
  exit 1
fi

CONTAINER="$(kubectl get "deployment/${DEPLOY}" -n "${NS}" -o jsonpath='{.spec.template.spec.containers[0].name}')"
PREVIOUS_IMAGE="$(kubectl get "deployment/${DEPLOY}" -n "${NS}" -o jsonpath='{.spec.template.spec.containers[0].image}')"
PREVIOUS="$(kubectl get "deployment/${DEPLOY}" -n "${NS}" -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}')"
echo "${NS}/${DEPLOY} container=${CONTAINER} revision=${PREVIOUS} image=${PREVIOUS_IMAGE}"
echo "Target image: ${IMAGE}"

rollback() {
  err "$1; rolling ${NS}/${DEPLOY} back to revision ${PREVIOUS} (${PREVIOUS_IMAGE})"
  kubectl rollout resume "deployment/${DEPLOY}" -n "${NS}" >/dev/null 2>&1 || true
  kubectl rollout undo "deployment/${DEPLOY}" -n "${NS}" --to-revision="${PREVIOUS}"
  kubectl rollout status "deployment/${DEPLOY}" -n "${NS}" --timeout="${TIMEOUT}" || true
  exit 1
}

# Pause so the env and image change roll out as one revision.
kubectl rollout pause "deployment/${DEPLOY}" -n "${NS}"
if [ "$#" -gt 0 ]; then
  kubectl set env "deployment/${DEPLOY}" -n "${NS}" -c "${CONTAINER}" "$@" || rollback "set env failed"
fi
kubectl set image "deployment/${DEPLOY}" -n "${NS}" "${CONTAINER}=${IMAGE}" || rollback "set image failed"
kubectl rollout resume "deployment/${DEPLOY}" -n "${NS}"

kubectl rollout status "deployment/${DEPLOY}" -n "${NS}" --timeout="${TIMEOUT}" || rollback "rollout did not complete"

LOCAL_PORT=$((18000 + RANDOM % 1000))
kubectl port-forward "deployment/${DEPLOY}" -n "${NS}" "${LOCAL_PORT}:${PORT}" >/tmp/pf-"${DEPLOY}".log 2>&1 &
PF_PID=$!
trap 'kill ${PF_PID} 2>/dev/null || true' EXIT

healthy=false
for _ in $(seq 1 30); do
  if curl -sf "http://127.0.0.1:${LOCAL_PORT}${HEALTH}" >/dev/null; then healthy=true; break; fi
  sleep 5
done
"${healthy}" || rollback "${HEALTH} did not return 2xx"
echo "${HEALTH}: OK"

CODE="$(curl -s -o /tmp/probe-"${DEPLOY}".json -w '%{http_code}' "http://127.0.0.1:${LOCAL_PORT}${PROBE}" || true)"
echo "${PROBE}: HTTP ${CODE}"
head -c 600 /tmp/probe-"${DEPLOY}".json || true; echo
echo "${CODE}" | grep -qxE "${OK_CODES}" || rollback "${PROBE} returned ${CODE}, expected ${OK_CODES}"
if [ -n "${PROBE_BODY_REGEX:-}" ] && ! grep -qE "${PROBE_BODY_REGEX}" /tmp/probe-"${DEPLOY}".json; then
  rollback "${PROBE} body did not match ${PROBE_BODY_REGEX}"
fi
echo "${NS}/${DEPLOY} rolled out to ${IMAGE} and verified."
