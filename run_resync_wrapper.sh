#!/bin/sh
# Runs resync_szl_pod.sh inside the korenet-api pod, riding out OOM restarts.
# Exec dies with the container on each crash, so health-check + recopy + retry
# from the aks-command pod, which survives.
POD=${POD_NAME:-korenet-api-76dc98b8f9-2xdlb}
NS=${POD_NS:-default}
FILTER=${STEPS_FILTER:-all}
for attempt in $(seq 1 ${ATTEMPTS:-40}); do
  H=$(kubectl exec -n $NS $POD -- curl -s -o /dev/null -w '%{http_code}' --max-time 60 http://[::1]:8080/health 2>/dev/null)
  if [ -z "$H" ] || [ "$H" = "000" ]; then
    echo "attempt $attempt: pod down (health=$H), waiting"
    sleep 10
    continue
  fi
  echo "attempt $attempt: health=$H — copying + running (steps=$FILTER)"
  kubectl cp resync_szl_pod.sh $NS/$POD:/tmp/resync_szl_pod.sh || { sleep 5; continue; }
  kubectl exec -n $NS $POD -- sh -c "STEPS_FILTER=$FILTER sh /tmp/resync_szl_pod.sh" && exit 0
  echo "attempt $attempt: exec terminated (pod restart?) — retrying"
  sleep 5
done
echo "exhausted attempts"
exit 1
