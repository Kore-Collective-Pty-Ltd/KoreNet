<#
.SYNOPSIS
  GATED PLATFORM PACK — prepares (does NOT auto-apply) the operator-gated M365 / Entra
  steps to give benjii-prime + the fleet Graph email, and to refresh Teams/Copilot.

.DESCRIPTION
  Everything money-movement-adjacent stays behind the KoreNet state-change gate. This
  pack itself is READ-ONLY in DRY-RUN (default): it prints the EXACT commands an
  operator with the right admin roles must run. Nothing is granted or published until
  the operator re-runs a specific step with -Apply AND holds the required directory
  role (Global Administrator / Privileged Role Administrator for consent; Teams/M365
  admin for catalog publish).

  Steps:
    1. Entra: grant the Microsoft Graph APPLICATION permissions Mail.Send (+ Mail.Read)
       to the KoreNet Graph app, with admin consent (appRoleAssignment on its SP).
    2. Teams/Copilot: refresh + re-publish all fleet agent manifests via the existing
       Scripts/Publish-AndEnable-FleetInTeams.ps1 (kept in DRY-RUN here).
    3. Graph webhooks: (re)create channel + ops-mailbox subscriptions (inbound comms).

  Fail-closed: if any identifier can't be resolved, the step aborts rather than
  guessing. No secrets are read or printed (client id / tenant id are public IDs).

.NOTES
  Resolved (public) identifiers for KoreNet production tenant:
    Graph app (clientId)  : 71ab2b92-a0c1-4c66-a3c7-868df99a822b
    Graph app SP objectId : 6237e6fc-45a7-4883-98dd-1bfddbd3c2aa
    Tenant                : c44685be-fd01-4433-a3b6-c46d3e11b82c
    Microsoft Graph appId : 00000003-0000-0000-c000-000000000000
    App role Mail.Send    : b633e1c5-b582-4048-a93e-9f11b44c7e96
    App role Mail.Read    : 810c84a8-4a9e-49e6-bf7d-12d183f40d01
#>
[CmdletBinding()]
param(
  [ValidateSet('register','consent','teams','webhooks','all')] [string]$Step = 'all',
  [switch]$Apply,
  [string]$GraphAppSp = '6237e6fc-45a7-4883-98dd-1bfddbd3c2aa',
  [string]$TenantId   = 'c44685be-fd01-4433-a3b6-c46d3e11b82c'
)

$ErrorActionPreference = 'Stop'
$env:AZURE_CORE_NO_COLOR = 'true'
$GRAPH_APP = '00000003-0000-0000-c000-000000000000'
$ROLE_MAIL_SEND = 'b633e1c5-b582-4048-a93e-9f11b44c7e96'
$ROLE_MAIL_READ = '810c84a8-4a9e-49e6-bf7d-12d183f40d01'
function Log($m){ Write-Host ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m) }
$mode = if($Apply){'APPLY'}else{'DRY-RUN'}
Log "GATED PACK  step=$Step  mode=$mode"
if($Apply){ Log "WARNING: -Apply requires the caller to hold the required admin role; steps fail-closed otherwise." }

# ---------------------------------------------------------------------------
# 0. REGISTER - every outstanding operator-gated item (this session). Read-only.
# ---------------------------------------------------------------------------
if($Step -in 'register','all'){
  Log "OUTSTANDING GATED ITEMS (operator action required):"
  Log "  [G1] Entra admin consent: Graph Mail.Send + Mail.Read on app 71ab2b92 (Global Admin)."
  Log "       Mail.Send is currently NOT consented.  ->  this pack -Step consent -Apply"
  Log "  [G2] Teams/Copilot: re-publish all 43 fleet agent manifests (M365/Teams admin)."
  Log "       ->  this pack -Step teams -Apply   (Scripts/Publish-AndEnable-FleetInTeams.ps1)"
  Log "  [G3] Graph webhooks: (re)subscribe ops mailbox + channels -> korenet-graph-events."
  Log "       ->  this pack -Step webhooks   (mcp-graph-server tools)"
  Log "  [G4] Cert/DNS: korenet.cloud CanNotDelete lock breaks cert-manager DNS-01 cleanup"
  Log "       (wildcard cert stuck -> ArgoCD umbrella OutOfSync; existing cert valid to 2026-08-19)."
  Log "       ->  Scripts/cert/enable-acme-delegated-zone.ps1 -Apply  (PR #5238), then apply"
  Log "           clusterissuer-azure-sp-issuer-cname.yaml; validate on the -STAGING issuer first (PR #5242)."
  Log "  [G5] ArgoCD: de-noise besu/bitcoin/korebtc StatefulSet OutOfSync (cpu str-vs-int)."
  Log "       ->  Scripts/argocd/apply-statefulset-ignorediffs.ps1 -Apply  (PR #5242)"
  Log "       ->  ALSO reconcile REAL env drift on those STS (live 24 env vars vs chart 8)."
  Log "  [G6] benjii contract: fold fleetReporting hub + mail_send/mail_read tools into"
  Log "       config/fleet/benjii-prime-fleet-inheritance.option3.yaml (handed to PR #5239; not on main)."
  Log "  [G7] mail_send MCP tool: add msgraph_sendMail to mcp-graph-server AFTER G1 consent lands."
  Log "  Note: benjii-prime endstate (memory/SQGA/Send-role) is mid-build by parallel sessions."
  Log ""
}

# ---------------------------------------------------------------------------
# 1. Entra admin consent: Mail.Send (+ Mail.Read) application permission
# ---------------------------------------------------------------------------
if($Step -in 'consent','all'){
  Log "STEP 1 - Entra admin consent (Global Admin / Privileged Role Admin required)"
  $graphSp = (az ad sp show --id $GRAPH_APP --query id -o tsv --only-show-errors 2>$null)
  if(-not ($graphSp -match '^[0-9a-f-]{36}$')){ Log "  ABORT: could not resolve Microsoft Graph SP objectId"; exit 2 }
  Log "  Microsoft Graph SP objectId = $graphSp"
  foreach($r in @(@{n='Mail.Send';id=$ROLE_MAIL_SEND}, @{n='Mail.Read';id=$ROLE_MAIL_READ})){
    $already = (az rest --method GET --url "https://graph.microsoft.com/v1.0/servicePrincipals/$GraphAppSp/appRoleAssignments" --query "value[?appRoleId=='$($r.id)'] | [0].appRoleId" -o tsv --only-show-errors 2>$null)
    if($already -eq $r.id){ Log "  $($r.n): ALREADY consented (skip)"; continue }
    $body = @{ principalId=$GraphAppSp; resourceId=$graphSp; appRoleId=$r.id } | ConvertTo-Json -Compress
    if($Apply){
      Log "  granting $($r.n) ..."
      # NOTE: az.cmd on Windows mangles inline --body JSON ("Unable to read JSON request
      # payload"). Pass the body via a temp file (--body @file) so the payload survives, and
      # DO NOT swallow stderr - a failed grant must surface, never report a false success.
      $bf = Join-Path ([System.IO.Path]::GetTempPath()) ("grant_" + $r.n + ".json")
      [System.IO.File]::WriteAllText($bf, $body, (New-Object System.Text.UTF8Encoding($false)))
      $out = (az rest --method POST --url "https://graph.microsoft.com/v1.0/servicePrincipals/$GraphAppSp/appRoleAssignments" --headers 'Content-Type=application/json' --body "@$bf" --query id -o tsv --only-show-errors 2>&1)
      Remove-Item $bf -Force -ErrorAction SilentlyContinue
      $verify = (az rest --method GET --url "https://graph.microsoft.com/v1.0/servicePrincipals/$GraphAppSp/appRoleAssignments" --query "value[?appRoleId=='$($r.id)'] | [0].appRoleId" -o tsv --only-show-errors 2>$null)
      if($verify -eq $r.id){ Log "  $($r.n): GRANTED (assignmentId=$out)" }
      else { Log "  $($r.n): FAILED - grant did not land. az response: $out"; $script:GateFailed = $true }
    } else {
      Log "  DRY-RUN would grant $($r.n) via (body passed as @tempfile to survive az.cmd quoting):"
      Log "    az rest --method POST --url https://graph.microsoft.com/v1.0/servicePrincipals/$GraphAppSp/appRoleAssignments --headers 'Content-Type=application/json' --body '@<tempfile>'  # body=$body"
    }
  }
  if($Apply){ Log "  post-grant Mail.Send state:"; az rest --method GET --url "https://graph.microsoft.com/v1.0/servicePrincipals/$GraphAppSp/appRoleAssignments" --query "value[?appRoleId=='$ROLE_MAIL_SEND'].appRoleId" -o tsv --only-show-errors 2>&1 | ForEach-Object { Log "    consented=$_" } }
}

# ---------------------------------------------------------------------------
# 2. Teams / Copilot re-publish (uses the existing fleet publish script)
# ---------------------------------------------------------------------------
if($Step -in 'teams','all'){
  Log "STEP 2 - Teams/Copilot fleet re-publish (M365/Teams admin required)"
  $pub = 'Scripts/Publish-AndEnable-FleetInTeams.ps1'
  if(-not (Test-Path $pub)){ Log "  NOTE: $pub not found in cwd; run from repo root" }
  else {
    if($Apply){ Log "  invoking $pub (operator-gated inside that script) ..."; & pwsh -NoProfile -File $pub }
    else       { Log "  DRY-RUN: review + run manually -> pwsh -File $pub    (regenerates + org-catalog publishes all 43 agent manifests)" }
  }
}

# ---------------------------------------------------------------------------
# 3. Graph webhooks (inbound Teams channel + ops mailbox subscriptions)
# ---------------------------------------------------------------------------
if($Step -in 'webhooks','all'){
  Log "STEP 3 - Graph webhook subscriptions (inbound comms -> korenet-graph-events)"
  Log "  These are created via the mcp-graph-server tools (operator/agent-gated), not raw az:"
  Log "    msgraph_subscribeToOpsMailbox   (acbops@korenet.cloud Inbox -> korenet-graph-events)"
  Log "    msgraph_subscribeToChannel      (per ops Teams channel)"
  Log "    msgraph_renewSubscription       (before Graph expiry cap)"
  Log "  Reconcile existing: msgraph_listSubscriptions"
}

Log "Done ($mode). Nothing was applied unless -Apply was set AND you held the required admin role."
