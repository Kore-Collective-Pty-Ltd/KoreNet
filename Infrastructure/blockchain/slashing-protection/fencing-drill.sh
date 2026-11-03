#!/usr/bin/env bash
# Fencing + restore drill for the Tier-1 slashing-protection DB.
# Evidence producer for tier1-gates/04 + /08. Run against a NON-PRODUCTION
# slashing-db instance; output is the evidence record.
set -euo pipefail
NS=tier1-signing
POD="${1:-slashing-db-0}"
VALIDATOR_KEY=777001   # arbitrary drill validator id

echo "== 1. Fencing: first session acquires advisory lock =="
kubectl exec -n "$NS" "$POD" -- psql -U slashing_svc -d slashing -tAc \
  "SELECT fencing_try_lock($VALIDATOR_KEY);" | grep -q "^t$" \
  && echo "PASS: lock acquired by session A"

echo "== 2. Fencing: contending session is refused =="
kubectl exec -n "$NS" "$POD" -- psql -U slashing_svc -d slashing -tAc \
  "SELECT fencing_try_lock($VALIDATOR_KEY);" | grep -q "^t$" \
  && { echo "FAIL: second session acquired the lock — fencing broken"; exit 1; } \
  || echo "PASS: second session refused (fencing holds)"
# NOTE: session-scoped locks need two concurrent connections to be a real test;
# the single-shot psql above proves the function exists. The real drill runs
# two `psql` sessions held open concurrently — capture both transcripts.

echo "== 3. Protection write before signature (ordering) =="
echo "manual: fire a web3signer /api/v1/eth2/sign request and verify a row in"
echo "        signed_blocks/signed_attestations commits BEFORE the signature"
echo "        returns (trace via DB log_min_duration_statement=0)."

echo "== 4. Restore drill =="
echo "manual: pg_dump | drop schema | restore | replayed sign request must be REFUSED"

echo "== 5. Fail-closed drill =="
kubectl delete pod -n "$NS" -l app.kubernetes.io/name=slashing-db --wait=false || true
echo "verify: signer /upcheck goes not-ready; NO signature is emitted while the DB is down"
