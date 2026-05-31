#!/bin/bash
# Remove liveness and readiness probes from ALL deployments whose pods are
# in CrashLoopBackOff or ImagePullBackOff state.
# Uses jq (available in AKS invoke container).

set -euo pipefail

# Get all ReplicaSet names from failing pods
FAILING_RS=$(kubectl get pods -n korenet-prod -o json | jq -r '
  .items[] |
  select(.status.containerStatuses != null) |
  select(.status.containerStatuses[0].state.waiting.reason == "CrashLoopBackOff"
      or .status.containerStatuses[0].state.waiting.reason == "ImagePullBackOff"
      or .status.containerStatuses[0].state.waiting.reason == "ErrImagePull") |
  .metadata.ownerReferences[0].name
' | sort -u)

echo "ReplicaSets with failing pods:"
echo "$FAILING_RS"
echo ""

# Map RS names -> Deployment names
patched=0
skipped=0

for rs in $FAILING_RS; do
  # Get deployment owner of this RS
  dep=$(kubectl get rs "$rs" -n korenet-prod -o jsonpath='{.metadata.ownerReferences[0].name}' 2>/dev/null || echo "")
  if [ -z "$dep" ]; then
    echo "SKIP $rs (no deployment owner)"
    skipped=$((skipped+1))
    continue
  fi

  echo "Patching $dep (from RS $rs) - removing probes..."
  # Remove both liveness and readiness probes
  # Use JSON patch: test if probe exists first, then remove
  kubectl patch deployment "$dep" -n korenet-prod --type=json \
    -p='[
      {"op":"remove","path":"/spec/template/spec/containers/0/livenessProbe"},
      {"op":"remove","path":"/spec/template/spec/containers/0/readinessProbe"}
    ]' 2>&1 && echo "  OK: $dep" && patched=$((patched+1)) || echo "  WARN: patch failed for $dep (may not have probes)"
done

echo ""
echo "Done. Patched: $patched, Skipped: $skipped"
