#!/bin/bash
> restart-progress.log
for ns in korenet default; do
  while read d; do
    [ -z "$d" ] && continue
    ok=0
    for i in 1 2 3; do
      if kubectl rollout restart deployment/$d -n $ns >/dev/null 2>&1; then ok=1; break; fi
      sleep 3
    done
    echo "$([ $ok = 1 ] && echo OK || echo FAIL) $ns/$d" >> restart-progress.log
    sleep 0.3
  done < restart-$ns.txt
  echo "DONE ns/$ns" >> restart-progress.log
done
