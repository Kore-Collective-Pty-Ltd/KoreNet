#!/usr/bin/env bash
# CI: fail if tracked ingress manifests reference private-CA / legacy TLS secret names.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

FORBIDDEN='wildcard-korenet-cloud-tls|korenet-wildcard-cloud-tls|wildcardcloudcert[^-]|secretName: korenetcloud|crm-portal-tls|ncd-portal-tls'
ALLOW='wildcardcloudcert-fullchain|wildcardvipcert'

# Also fail bare wildcardcloudcert (must use full GoDaddy chain secret)
BARE_WILDCARD='secretName: wildcardcloudcert$'

scan_files() {
  if [[ "${GITHUB_EVENT_NAME:-}" == "pull_request" ]]; then
    git diff --name-only HEAD^1 HEAD^2 \
      | grep -E '^(services|ops/ingress|Infrastructure/k8s|Infrastructure/helm/korenet-umbrella/charts)/.*\.ya?ml$' \
      | grep -vE '(^|/)(helm-manifests|rendered.*|generated-manifests)(/|\.|$)' || true
  else
    find services ops/ingress Infrastructure/k8s Infrastructure/helm/korenet-umbrella/charts \( -name '*.yaml' -o -name '*.yml' \) -type f 2>/dev/null
  fi
}

fail=0
while IFS= read -r f; do
  [[ -z "$f" ]] && continue
  [[ "$f" == *helm-manifests.yaml* ]] && continue
  [[ "$f" == *rendered*.yaml* ]] && continue
  [[ "$f" == *generated-manifests* ]] && continue
  if grep -E "secretName:.*(${FORBIDDEN})" "$f" 2>/dev/null | grep -vE "$ALLOW" >/dev/null; then
    echo "FORBIDDEN TLS secret in $f:" >&2
    grep -nE "secretName:.*(${FORBIDDEN})" "$f" | grep -vE "$ALLOW" >&2 || true
    fail=1
  fi
  if grep -E "$BARE_WILDCARD" "$f" 2>/dev/null >/dev/null; then
    echo "FORBIDDEN bare wildcardcloudcert (use wildcardcloudcert-fullchain) in $f:" >&2
    grep -nE "$BARE_WILDCARD" "$f" >&2 || true
    fail=1
  fi
  if grep -q 'cert-manager.io/cluster-issuer' "$f" 2>/dev/null && grep -q 'crm.korenet.cloud\|ncd.korenet.cloud' "$f" 2>/dev/null; then
    echo "FORBIDDEN cert-manager on CRM/NCD ingress: $f" >&2
    fail=1
  fi
done < <(scan_files)

if [[ "$fail" -ne 0 ]]; then
  echo "Use secretName: wildcardcloudcert-fullchain (GoDaddy complete_chain.crt)." >&2
  exit 1
fi
echo "ingress TLS lint OK"
