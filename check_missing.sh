#!/bin/bash
# Find all deployments with :7.7.7 image that fail to pull, check what tags exist, patch to latest available

set -uo pipefail

echo "Checking images with :7.7.7 that are ImagePullBackOff..."

# Get deployments with :7.7.7 images and check each repo's tags
kubectl get deployments -n korenet-prod -o json | jq -r '
  .items[] |
  .metadata.name as $dname |
  .spec.template.spec.containers[] |
  select(.image | contains(":7.7.7")) |
  [$dname, .name, .image] |
  @tsv
' | while IFS=$'\t' read -r dname cname img; do
    repo=$(echo "$img" | sed 's|korenetsacr.azurecr.io/||' | sed 's|:7.7.7||')
    # Check if the image pull is failing (pod is in ImagePull state)
    failing=$(kubectl get pods -n korenet-prod -l "app=$dname" --no-headers 2>/dev/null | grep -c "ImagePull" || true)
    if [ "$failing" -gt 0 ] 2>/dev/null; then
        echo "FAIL $dname: repo=$repo"
    fi
done
