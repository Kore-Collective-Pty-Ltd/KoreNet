<#
.SYNOPSIS
  Adds ArgoCD ignoreDifferences to the korenet-umbrella-multicluster ApplicationSet so
  the 3 blockchain StatefulSets (korechain-besu, bitcoin-node, korebtc-node) stop
  showing perpetual cosmetic OutOfSync.

.DESCRIPTION
  Definitive diff (from the ArgoCD managed-resources API, live vs target) showed the
  ONLY non-server-defaulted OutOfSync driver that is pure NOISE is:
    /spec/template/spec/containers/0/resources/limits/cpu  -> type str (live) vs int (chart)
  (Kubernetes normalises `cpu: 4` to `"4"`; ArgoCD does not auto-normalise the type.)

  This patch tells ArgoCD to ignore that specific field on the 3 StatefulSets.
  DRY-RUN by default; reversible (remove the ignoreDifferences block to revert).

  ** NOT ignored on purpose ** — the same diff also showed:
    /spec/template/spec/containers/0/env  -> list length 24 (live) vs 8 (chart)
  That is REAL drift (16 env vars exist on the live StatefulSet that the chart does not
  define). Do NOT mask it with ignoreDifferences — reconcile it: either add the missing
  env to the chart, or remove the out-of-band env from the live resource. Investigate:
    kubectl get sts korechain-besu -n korenet -o jsonpath='{.spec.template.spec.containers[0].env[*].name}'

.NOTES
  Cosmetic only. The StatefulSets are Healthy; nothing is blocked by this. A cleaner
  permanent fix for the cpu noise is to quote the value in the chart (cpu: "4").
#>
[CmdletBinding()]
param([switch]$Apply)

$ErrorActionPreference = 'Stop'
$appset = 'korenet-umbrella-multicluster'
$ns     = 'argocd'

# StatefulSets to de-noise (name + namespace as ArgoCD tracks them)
$targets = @(
  @{ name='korechain-besu';                    namespace='korenet' },
  @{ name='korenet-akskoreneet-bitcoin-node';  namespace='korenet' },
  @{ name='korenet-akskoreneet-korebtc-node';  namespace='korenet' }
)

$ignore = $targets | ForEach-Object {
  @{
    group        = 'apps'
    kind         = 'StatefulSet'
    name         = $_.name
    namespace    = $_.namespace
    jsonPointers = @('/spec/template/spec/containers/0/resources/limits/cpu')
  }
}

$patch = @{ spec = @{ template = @{ spec = @{ ignoreDifferences = $ignore } } } } | ConvertTo-Json -Depth 8

Write-Host "Mode: $(if($Apply){'APPLY'}else{'DRY-RUN'})"
Write-Host "Patch to apply to ApplicationSet/$appset (template.spec.ignoreDifferences):"
$patch -split "`n" | ForEach-Object { "  $_" }

if (-not $Apply) { Write-Host "`nDRY-RUN: re-run with -Apply to patch the ApplicationSet."; return }

$tmp = Join-Path $env:TEMP 'argocd_ignorediffs_patch.json'
$patch | Set-Content $tmp -Encoding ascii
kubectl patch applicationset $appset -n $ns --type merge --patch-file $tmp
Write-Host "Patched. Verify: kubectl get applicationset $appset -n $ns -o jsonpath='{.spec.template.spec.ignoreDifferences}'"
Write-Host "Revert: kubectl patch applicationset $appset -n $ns --type json -p '[{\"op\":\"remove\",\"path\":\"/spec/template/spec/ignoreDifferences\"}]'"
