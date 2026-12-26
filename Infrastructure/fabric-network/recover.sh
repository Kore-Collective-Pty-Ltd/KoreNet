#!/bin/sh
# Post-restart recovery: chaincode server + gateway PROCESSES die with the pod
# even though all state (crypto, ledgers, installed chaincode) survives on the PVC.
# This restarts them with their recorded package IDs. Everything else
# (channel membership, committed definitions, anchored documents) needs no recovery.
set -x
cd /shared || exit 1

pkill kvserver 2>/dev/null; pkill docanchor 2>/dev/null; pkill fabgw 2>/dev/null; sleep 1

if [ -f /shared/pkgid.txt ] && [ -x /shared/cc/kvserver ]; then
  CHAINCODE_CCID="$(cat /shared/pkgid.txt)" CHAINCODE_SERVER_ADDRESS=0.0.0.0:9999 \
    nohup /shared/cc/kvserver >/shared/cc/kvserver.log 2>&1 &
fi
if [ -f /shared/anchor-pkgid.txt ] && [ -x /shared/cc/docanchor ]; then
  CHAINCODE_CCID="$(cat /shared/anchor-pkgid.txt)" CHAINCODE_SERVER_ADDRESS=0.0.0.0:9998 \
    nohup /shared/cc/docanchor >/shared/cc/docanchor.log 2>&1 &
fi
if [ -x /shared/cc/fabgw ]; then
  nohup /shared/cc/fabgw >/shared/cc/fabgw.log 2>&1 &
fi
sleep 2
echo "--- kv check ---"
peer chaincode query -C omegachannel -n kv -c '{"function":"get","Args":["omega"]}' 2>&1 | tail -1
echo "--- anchor check ---"
peer chaincode query -C omegachannel -n docanchor -c '{"function":"verify","Args":["omega-cascade-evidence-20261226-001"]}' 2>&1 | tail -1
echo "--- gateway check ---"
/usr/bin/curl -s --max-time 5 http://localhost:8085/health 2>&1 | head -1
echo "RECOVERY_DONE"
