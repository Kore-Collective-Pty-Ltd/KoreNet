#!/usr/bin/env bash
set -euo pipefail

NS="${NS:-korenet-prod}"
DEP="${DEP:-korenet-api}"
LABEL="${LABEL:-app.kubernetes.io/name=korenet-api}"

echo "[1] Scale cycle and rollout status"
kubectl -n "${NS}" scale deploy "${DEP}" --replicas=0
kubectl -n "${NS}" wait --for=delete pod -l "${LABEL}" --timeout=180s || true
kubectl -n "${NS}" scale deploy "${DEP}" --replicas=1
kubectl -n "${NS}" rollout status deploy "${DEP}" --timeout=360s || true

echo
echo "[2] Objects snapshot"
kubectl -n "${NS}" get deploy "${DEP}" -o wide
kubectl -n "${NS}" get rs -l "${LABEL}" -o wide || true
kubectl -n "${NS}" get pods -l "${LABEL}" -o wide
kubectl -n "${NS}" get endpoints -l "${LABEL}" -o wide || true

echo
POD="$(kubectl -n "${NS}" get pods -l "${LABEL}" -o jsonpath='{.items[-1:].0.metadata.name}' 2>/dev/null || true)"
echo "[3] Target pod: ${POD:-<none>}"
if [ -n "${POD:-}" ]; then
  echo "---- DESCRIBE POD (first 300 lines) ----"
  kubectl -n "${NS}" describe pod "${POD}" | sed -n '1,300p' || true
  echo
  echo "---- CONTAINER ENV/MOUNTS/PROBES ----"
  kubectl -n "${NS}" get pod "${POD}" -o jsonpath='{.spec.containers[0].env}{"\n"}{.spec.containers[0].volumeMounts}{"\n"}{.spec.containers[0].readinessProbe}{"\n"}{.spec.containers[0].livenessProbe}{"\n"}' || true
  echo
  echo "---- LOGS (last 400) ----"
  kubectl -n "${NS}" logs "${POD}" --tail=400 || true
  echo
  echo "---- PREVIOUS LOGS (last 200) ----"
  kubectl -n "${NS}" logs "${POD}" --previous --tail=200 || true
fi

echo
echo "---- DEPLOYMENT PROBES/ENV/VOLUMES ----"
kubectl -n "${NS}" get deploy "${DEP}" -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}{.spec.template.spec.containers[0].env}{"\n"}{.spec.template.spec.containers[0].readinessProbe}{"\n"}{.spec.template.spec.containers[0].livenessProbe}{"\n"}{.spec.template.spec.containers[0].volumeMounts}{"\n"}{.spec.template.spec.volumes}{"\n"}' || true
echo
