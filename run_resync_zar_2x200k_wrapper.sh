#!/bin/sh
# Runs resync_zar_2x200k_pod.sh inside a throwaway curl debug pod against the
# korenet-api ClusterIP (the korenet-api image carries no curl, so the SZL
# in-pod pattern is ported to a sidecar-style runner). Keyed by existing
# UETRs/TRNs — sync/anchor re-assertion of settled records only; no value
# movement. JWT is shipped via kubectl cp (resync_zar_2x200k.env), never on
# an exec command line.
POD=${POD_NAME:-resync-zar-2x200k-runner}
NS=${POD_NS:-default}
IMG=${RUNNER_IMAGE:-curlimages/curl:latest}
FILTER=${STEPS_FILTER:-all}
LFILTER=${LEGS_FILTER:-all}

cleanup() { kubectl delete pod -n $NS $POD --ignore-not-found --wait=false >/dev/null 2>&1; }
trap cleanup EXIT

kubectl delete pod -n $NS $POD --ignore-not-found --wait=true >/dev/null 2>&1
kubectl run $POD -n $NS --image=$IMG --restart=Never -- sh -c 'sleep 7200' || exit 1
kubectl wait -n $NS --for=condition=Ready pod/$POD --timeout=120s || exit 1

MSYS_NO_PATHCONV=1 kubectl cp resync_zar_2x200k_pod.sh $NS/$POD:/tmp/resync_zar_2x200k_pod.sh || exit 1
MSYS_NO_PATHCONV=1 kubectl cp resync_zar_2x200k.env    $NS/$POD:/tmp/resync_zar_2x200k.env    || exit 1

kubectl exec -n $NS $POD -- sh -c \
  "set -a; . /tmp/resync_zar_2x200k.env; set +a; LEGS_FILTER=$LFILTER STEPS_FILTER=$FILTER sh /tmp/resync_zar_2x200k_pod.sh"
