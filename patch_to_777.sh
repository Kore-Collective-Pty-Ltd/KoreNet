#!/bin/bash
# Patch all deployments in korenet-prod that use :77.7.7 image tag to :7.7.7
set -euo pipefail

patched=0

echo "Scanning deployments for :77.7.7 image tag..."

while IFS=$'\t' read -r dname cname img; do
    newimg="${img//:77.7.7/:7.7.7}"
    echo "PATCHING $dname (container: $cname): $img -> $newimg"
    if kubectl set image deployment/"$dname" "$cname=$newimg" -n korenet-prod 2>&1; then
        patched=$((patched + 1))
    else
        echo "  ERR: failed to patch $dname"
    fi
done < <(kubectl get deployments -n korenet-prod -o json | jq -r '
  .items[] |
  .metadata.name as $dname |
  .spec.template.spec.containers[] |
  select(.image | contains(":77.7.7")) |
  [$dname, .name, .image] |
  @tsv
')

echo "Done. Patched: $patched"
