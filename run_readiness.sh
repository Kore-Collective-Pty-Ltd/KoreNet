#!/bin/bash
cd "C:\Code\KoreNetFinal\KoreNet"
mkdir -p readiness_logs
> readiness_results.txt
run_pod() {
  ns=$1; pod=$2
  MSYS_NO_PATHCONV=1 kubectl exec -i -n "$ns" "$pod" -- sh -c 'cat > /tmp/eval_readiness.py' < eval_readiness.py 2>/dev/null
  MSYS_NO_PATHCONV=1 kubectl exec -n "$ns" "$pod" -- python /tmp/eval_readiness.py > "readiness_logs/$pod.log" 2>&1
  res=$(grep "^RESULT" "readiness_logs/$pod.log" | tail -1)
  echo "$ns|$pod|$res" >> readiness_results.txt
}
export -f run_pod 2>/dev/null || true
jobs_max=12
while read -r p; do
  pod=${p#pod/}
  run_pod default "$pod" &
  while [ "$(jobs -r | wc -l)" -ge "$jobs_max" ]; do sleep 2; done
done < pods_default.txt
while read -r p; do
  pod=${p#pod/}
  run_pod korenet "$pod" &
  while [ "$(jobs -r | wc -l)" -ge "$jobs_max" ]; do sleep 2; done
done < pods_korenet.txt
wait
echo DONE
