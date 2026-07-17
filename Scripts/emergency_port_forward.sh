#!/usr/bin/env bash
set -euo pipefail
NS="${1:-default}"; SVC="${2:-api}"; L="${3:-8443}"; R="${4:-443}"
kubectl -n "$NS" port-forward svc/"$SVC" "$L":"$R"
