<#
.SYNOPSIS
  Option B — delegated, UNLOCKED ACME zone so cert-manager can create AND delete
  _acme-challenge TXT records without hitting the CanNotDelete lock on the
  korenet.cloud DNS zone.

.DESCRIPTION
  Root problem this solves:
    lock-korenet-dns-zone (CanNotDelete) on the korenet.cloud zone cascades to child
    record-set DELETE operations. cert-manager's DNS-01 solver can CREATE the
    _acme-challenge TXT record but can NEVER delete it during cleanup -> cleanup
    409-loops -> the ACME order never finalizes -> the wildcard Certificate is stuck
    Progressing -> the ArgoCD umbrella app (korenet-akskoreneet) is perpetually
    OutOfSync.

  This script (non-destructive; DRY-RUN by default):
    1. Creates an UNLOCKED delegate zone (default: acme.korenet.cloud).
    2. Delegates it from the parent zone via an NS record (a CREATE/UPDATE, which the
       CanNotDelete lock allows).
    3. Adds a static CNAME _acme-challenge.korenet.cloud -> _acme-challenge.<delegate>
       (also a CREATE, allowed under the lock; created once, never deleted).

  Combined with cnameStrategy: Follow on the azure-sp-issuer ClusterIssuer
  (see clusterissuer-azure-sp-issuer-cname.yaml), cert-manager follows the CNAME and
  writes/cleans-up challenge TXT records in the UNLOCKED delegate zone.

  It NEVER removes the lock and NEVER deletes existing records. The parent zone keeps
  its CanNotDelete protection.

.NOTES
  Requires: az (logged in with rights over both zones). The DNS-01 SP already holds
  subscription Owner, so no extra RBAC is needed on the new zone.
  TEST FIRST against Let's Encrypt STAGING (swap the ACME server on a copy of the
  issuer) before triggering a production re-issue.
#>
[CmdletBinding()]
param(
  [switch]$Apply,
  [string]$SubId        = '5ebb02ce-71f3-409b-91d3-e33bd7352b03',
  [string]$ParentRg     = 'korenetprod',
  [string]$ParentZone   = 'korenet.cloud',
  [string]$DelegateRg   = 'korenetprod',
  [string]$DelegateZone = 'acme.korenet.cloud',
  [string]$ChallengeLabel = '_acme-challenge'   # relative name in the parent zone
)

$ErrorActionPreference = 'Stop'
$env:AZURE_CORE_NO_COLOR = 'true'
function Log($m) { Write-Host ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m) }
$mode = if ($Apply) { 'APPLY' } else { 'DRY-RUN' }
Log "Mode: $mode  parent=$ParentZone  delegate=$DelegateZone"

az account set --subscription $SubId --only-show-errors 2>$null

# --- Pre-flight: the parent lock exists (this is what we are working AROUND, not removing) ---
$lock = az lock list --resource $ParentZone --resource-type Microsoft.Network/dnszones -g $ParentRg -o json --only-show-errors 2>$null | ConvertFrom-Json
if ($lock) { Log ("parent lock present (leaving intact): {0} [{1}]" -f $lock[0].name, $lock[0].level) }
else       { Log "note: no CanNotDelete lock currently on parent zone (Option B is still valid + future-proof)" }

# --- 1. Create the UNLOCKED delegate zone ---
$existsDeleg = az network dns zone show -g $DelegateRg -n $DelegateZone -o json --only-show-errors 2>$null
if ($existsDeleg) { Log "delegate zone already exists: $DelegateZone" }
elseif ($Apply)   { Log "creating delegate zone $DelegateZone ..."; az network dns zone create -g $DelegateRg -n $DelegateZone -o none --only-show-errors 2>&1 | Out-Null; Log "  created" }
else              { Log "DRY-RUN would create delegate zone $DelegateZone"; }

# --- 2. NS delegation record in the parent zone ---
$childLabel = ($DelegateZone -replace ("\." + [regex]::Escape($ParentZone) + "$"), '')  # e.g. 'acme'
if ($Apply) {
  $ns = (az network dns zone show -g $DelegateRg -n $DelegateZone --query nameServers -o tsv --only-show-errors 2>$null)
  if (-not $ns) { Log "ERROR: could not read delegate zone name servers (zone not ready). Re-run after creation."; exit 2 }
  Log "delegating $childLabel.$ParentZone -> delegate zone name servers"
  # idempotent: remove-then-add each NS value
  foreach ($n in $ns) {
    az network dns record-set ns add-record -g $ParentRg -z $ParentZone -n $childLabel -d $n -o none --only-show-errors 2>&1 | Out-Null
  }
  Log "  NS delegation set ($(@($ns).Count) records)"
} else {
  Log "DRY-RUN would create NS delegation $childLabel.$ParentZone -> delegate zone name servers"
}

# --- 3. Static CNAME so _acme-challenge.<parent> resolves into the delegate zone ---
$cnameTarget = "$ChallengeLabel.$DelegateZone"
if ($Apply) {
  Log "creating static CNAME $ChallengeLabel.$ParentZone -> $cnameTarget"
  az network dns record-set cname set-record -g $ParentRg -z $ParentZone -n $ChallengeLabel -c $cnameTarget --ttl 60 -o none --only-show-errors 2>&1 | Out-Null
  Log "  CNAME set"
} else {
  Log "DRY-RUN would create CNAME $ChallengeLabel.$ParentZone -> $cnameTarget"
}

Log ""
Log "NEXT STEPS (operator):"
Log "  a) kubectl apply -f Infrastructure/k8s/cert-manager/clusterissuer-azure-sp-issuer-cname.yaml"
Log "     (adds cnameStrategy: Follow + points hostedZoneName at $DelegateZone)"
Log "  b) TEST on LE staging first, then force a clean re-issue:"
Log "       kubectl delete certificaterequest korenet-cloud-wildcard-5 -n korenet-umbrella"
Log "  c) Watch: kubectl get certificate korenet-cloud-wildcard -n korenet-umbrella -w  (Ready=True)"
Log "  d) Confirm app converges: kubectl get application korenet-akskoreneet -n argocd -o jsonpath='{.status.sync.status} {.status.health.status}'"
Log "Done ($mode)."
