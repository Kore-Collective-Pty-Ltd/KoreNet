# =============================================================================
# KoreNet stray-Helm-release cleanup — OWNER-APPROVAL command set
# Prepared by Copilot Prime, 2026-07-16. NOTHING here runs automatically.
# Root cause of the strays is already fixed (PR #5345 gated the CI re-spray).
# This is the residual "helm uninstall" cleanup, split by SAFETY.
#
# Cluster: akskoreneet / RG korenetprod. Namespace: korenet.
# Run from a shell that HAS helm + kubectl context set to akskoreneet.
# =============================================================================

# -----------------------------------------------------------------------------
# HARD GUARD — never uninstall the real umbrella or any akskoreneet-owned release.
# -----------------------------------------------------------------------------
$FORBIDDEN = '^(korenet-akskoreneet|korenet)$|^korenet-akskoreneet-'

# =============================================================================
# TIER 1 — GENUINELY SAFE (1 release)
# `sentinel-inbound-worker`: :7.7.7 stub, has a HEALTHY real sibling
# `korenet-akskoreneet-sentinel-inbound-worker` (10/10), has NO Service and NO
# ingress -> nothing routes to or selects it. Removing it is non-disruptive.
# =============================================================================
$TIER1_SAFE = @(
  'sentinel-inbound-worker'
)

foreach ($rel in $TIER1_SAFE) {
  if ($rel -match $FORBIDDEN) { Write-Host "REFUSING (forbidden): $rel"; continue }
  Write-Host "=== helm uninstall (dry-run) $rel ==="
  helm uninstall $rel -n korenet --dry-run
  # After reviewing dry-run output, remove --dry-run to execute:
  # helm uninstall $rel -n korenet
}

# =============================================================================
# TIER 2 — DO NOT BLIND-UNINSTALL (102 releases)
# These are :7.7.7 stub strays that DO have a healthy korenet-akskoreneet-<name>
# sibling, BUT their bare-named Service is a LIVE nginx ingress backend
# (ingress addr 172.191.98.135). Uninstalling them deletes the Service the
# ingress routes to -> ~100 routes 503. There are DUPLICATE ingresses (one for
# the bare `<svc>` stray, one for `korenet-akskoreneet-<svc>` real).
#
# CORRECT remediation (owner-gated, sequenced — NOT a one-liner):
#   1. For each hostname/path, confirm which ingress is authoritative and
#      repoint the bare `<svc>` route to `korenet-akskoreneet-<svc>` (or delete
#      the duplicate stray ingress if the akskoreneet host already serves it).
#   2. Verify no client depends on the bare `<svc>.korenet.svc` in-cluster DNS.
#   3. THEN `helm uninstall <svc> -n korenet` per release.
# The full 102-name list is in: %TEMP%\_stray_analysis\ (routed strays).
# =============================================================================

# =============================================================================
# TIER 3 — NEEDS REVIEW (no bare deploy matched / not on stub tag)
# 15 releases had no bare `<svc>` deploy on a stub tag (e.g. real image, or a
# differently-named workload). e.g. elite-bank is on a REAL :7.7.8-gunicornfix
# tag => NOT a stray. Do not remove without per-release inspection.
# List in: %TEMP%\_stray_analysis\groupB_review.txt + skipped set.
# =============================================================================

# Also NOTE: ns `default` has its own umbrella release `korenet` (rev 26) plus
# ~214 more releases. That is a SEPARATE, larger review (default = primary
# fleet) and is intentionally OUT OF SCOPE here.
