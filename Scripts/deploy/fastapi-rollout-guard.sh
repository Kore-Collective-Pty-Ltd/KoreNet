#!/usr/bin/env bash
# Capture a healthy Deployment revision before apply; restore the exact revision
# for every touched namespace if manifest apply or rollout fails.
set -euo pipefail

mode="${1:?capture or rollback required}"
state="${2:?baseline path required}"
deployment="${DEPLOYMENT_NAME:-korenet-infrastructure-fastapi}"
container="${CONTAINER_NAME:-korenet-infrastructure-fastapi}"
namespaces=(default korenet)

revision() {
  kubectl -n "$1" get deployment "$deployment" -o 'jsonpath={.metadata.annotations.deployment\.kubernetes\.io/revision}'
}
image() {
  kubectl -n "$1" get deployment "$deployment" -o "jsonpath={.spec.template.spec.containers[?(@.name==\"$container\")].image}"
}

case "$mode" in
  capture)
    umask 077
    tmp="$(mktemp "${state}.XXXXXX")"
    trap 'rm -f "$tmp"' EXIT
    for ns in "${namespaces[@]}"; do
      kubectl -n "$ns" rollout status "deployment/$deployment" --timeout=30s
      rev="$(revision "$ns")"
      img="$(image "$ns")"
      if [[ ! "$rev" =~ ^[1-9][0-9]*$ || -z "$img" || "$img" =~ [[:space:]] ]]; then
        echo "No stable rollback baseline for $ns; refusing production rollout" >&2
        exit 1
      fi
      printf '%s\t%s\t%s\n' "$ns" "$rev" "$img" >> "$tmp"
    done
    mv "$tmp" "$state"
    trap - EXIT
    ;;
  rollback)
    candidate="${IMAGE_REF:?candidate image reference required for rollback}"
    # A partial or invalid state file cannot authorize any rollback.
    [[ -f "$state" ]] || { echo "Missing baseline; operator reconciliation required" >&2; exit 1; }
    mapfile -t rows < "$state"
    [[ "${#rows[@]}" -eq 2 ]] || { echo "Invalid baseline row count" >&2; exit 1; }
    declare -A revisions images
    for row in "${rows[@]}"; do
      IFS=$'\t' read -r ns rev img extra <<< "$row"
      if [[ "$ns" != default && "$ns" != korenet ]] || [[ ! "$rev" =~ ^[1-9][0-9]*$ || -z "$img" || -n "${extra:-}" || -v "revisions[$ns]" ]]; then
        echo "Invalid baseline record; operator reconciliation required" >&2
        exit 1
      fi
      revisions["$ns"]="$rev"
      images["$ns"]="$img"
    done
    failed=0
    for ns in "${namespaces[@]}"; do
      if ! current="$(revision "$ns")" || [[ ! "$current" =~ ^[1-9][0-9]*$ ]]; then
        echo "Cannot verify current revision in $ns; no blind rollback" >&2
        failed=1
        continue
      fi
      if [[ "$current" != "${revisions[$ns]}" ]]; then
        if ! current_image="$(image "$ns")" || [[ "$current_image" != "$candidate" ]]; then
          echo "Unexpected image in $ns; refusing to undo an unrelated rollout" >&2
          failed=1
          continue
        fi
        if ! kubectl -n "$ns" rollout undo "deployment/$deployment" --to-revision="${revisions[$ns]}"; then
          failed=1
          continue
        fi
      fi
      if ! kubectl -n "$ns" rollout status "deployment/$deployment" --timeout=300s ||
         ! restored="$(image "$ns")" || [[ "$restored" != "${images[$ns]}" ]]; then
        echo "Rollback verification failed in $ns; operator reconciliation required" >&2
        failed=1
      else
        echo "Recorded baseline image and healthy rollout verified in $ns"
      fi
    done
    exit "$failed"
    ;;
  *)
    echo "Usage: $0 capture|rollback baseline-file" >&2
    exit 2
    ;;
esac
