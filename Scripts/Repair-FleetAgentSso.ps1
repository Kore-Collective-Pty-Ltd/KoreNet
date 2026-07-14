#requires -Version 7.0
<#
.SYNOPSIS
  Audit / repair Microsoft Entra SSO prerequisites on every KoreNet fleet agent
  bot app registration so Microsoft 365 Copilot declarative-agent API plugins can
  acquire a user token and surface their tools.

.DESCRIPTION
  For each agent manifest under MSTeamsNotification.Module/TeamsAgentManifests/*,
  this reads the REAL bot app id from webApplicationInfo.id (which correctly
  handles the benjii-prime app-id/bot-id split) and the expected Application ID
  URI from webApplicationInfo.resource, then ensures — idempotently — that the
  Entra app registration has the SSO prerequisites the Microsoft doc requires:

    1. identifierUris contains the Application ID URI (api://teams-bot.korenet.cloud/<botId>)
    2. web.redirectUris contains https://teams.microsoft.com/api/platform/v1.0/oAuthConsentRedirect
    3. api.oauth2PermissionScopes contains an ENABLED delegated 'access_as_user' scope
    4. api.preAuthorizedApplications authorizes Microsoft's enterprise token store
       client (ab3be6b7-f5df-413d-ac2d-abf1e3fd9c0b) plus the two Teams first-party
       clients for classic bot SSO.

  All mutations are additive read-modify-write (existing values are preserved) and
  are applied via a Microsoft Graph PATCH (az rest). Default mode is -DryRun: it
  ONLY reads and reports. Pass -Apply to make changes.

  This does NOT change plugin manifests, register Teams Dev Portal SSO clients,
  republish agents, or alter KoreNet.API token-audience validation — those are
  separate steps called out in the summary.

.PARAMETER Apply
  Actually PATCH the app registrations. Without it the script is read-only.

.PARAMETER Filter
  Optional agent-folder name substring filter (e.g. 'benjii-prime') to scope a run.
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$Filter
)

$ErrorActionPreference = 'Stop'
$env:AZURE_CORE_NO_COLOR = 'true'

# Microsoft enterprise token store client (documented, required for Copilot API-plugin SSO).
$TokenStoreClientId = 'ab3be6b7-f5df-413d-ac2d-abf1e3fd9c0b'
# Teams first-party clients (classic bot/tab SSO — harmless additive pre-auth).
$TeamsWebClientId     = '1fec8e78-bce4-4aaf-ab1b-5451cc387264'
$TeamsMobileClientId  = '5e3ce6c0-2b1f-4285-8d4b-75ee78787346'
$PreAuthClientIds = @($TokenStoreClientId, $TeamsWebClientId, $TeamsMobileClientId)

$ConsentRedirect = 'https://teams.microsoft.com/api/platform/v1.0/oAuthConsentRedirect'
$ScopeValue = 'access_as_user'

$repoRoot = Split-Path -Parent $PSScriptRoot
$manifestGlob = Join-Path $repoRoot 'MSTeamsNotification.Module/TeamsAgentManifests'
if (-not (Test-Path $manifestGlob)) { throw "Manifest root not found: $manifestGlob" }

$manifests = Get-ChildItem -Path $manifestGlob -Directory |
    ForEach-Object { Join-Path $_.FullName 'manifest.json' } |
    Where-Object { Test-Path $_ }
if ($Filter) { $manifests = $manifests | Where-Object { $_ -match [regex]::Escape($Filter) } }

Write-Host "Mode: $([string]($Apply ? 'APPLY (mutating)' : 'DRY-RUN (read-only)'))  agents=$($manifests.Count)`n"

$results = [System.Collections.Generic.List[object]]::new()

foreach ($mf in $manifests) {
    $agent = Split-Path (Split-Path $mf -Parent) -Leaf
    # Teams manifests carry a UTF-8 BOM; ConvertFrom-Json tolerates it in PS7.
    try { $m = Get-Content $mf -Raw | ConvertFrom-Json } catch { Write-Host "  [$agent] SKIP: manifest parse failed"; continue }

    $appId    = $m.webApplicationInfo.id
    $resource = $m.webApplicationInfo.resource
    if (-not $appId) { Write-Host "  [$agent] SKIP: no webApplicationInfo.id"; continue }
    if (-not $resource) { $resource = "api://teams-bot.korenet.cloud/$appId" }

    $app = az ad app show --id $appId --only-show-errors 2>$null | ConvertFrom-Json
    if (-not $app) {
        $results.Add([pscustomobject]@{ agent=$agent; appId=$appId; exists=$false; uri=$false; redirect=$false; scope=$false; preauth=$false; action='APP-NOT-FOUND' })
        continue
    }

    $objectId = $app.id
    $uris = @($app.identifierUris)
    $scopes = @($app.api.oauth2PermissionScopes)
    $preauth = @($app.api.preAuthorizedApplications)
    $redirects = @($app.web.redirectUris)

    $hasUri      = $uris -contains $resource
    $existingScope = $scopes | Where-Object { $_.value -eq $ScopeValue -and $_.isEnabled } | Select-Object -First 1
    $hasScope    = [bool]$existingScope
    $scopeId     = if ($hasScope) { $existingScope.id } else { [guid]::NewGuid().ToString() }
    $hasRedirect = $redirects -contains $ConsentRedirect
    $preauthIds  = @($preauth | ForEach-Object { $_.appId })
    $missingPreauth = @($PreAuthClientIds | Where-Object { $preauthIds -notcontains $_ })
    $hasPreauth  = ($missingPreauth.Count -eq 0) -and $hasScope

    $needsWork = -not ($hasUri -and $hasScope -and $hasRedirect -and $hasPreauth)
    $action = if ($needsWork) { 'REPAIR' } else { 'OK' }

    $results.Add([pscustomobject]@{ agent=$agent; appId=$appId; exists=$true; uri=$hasUri; redirect=$hasRedirect; scope=$hasScope; preauth=$hasPreauth; action=$action })

    if (-not $needsWork) { continue }
    if (-not $Apply) { continue }

    # ---- APPLY: read-modify-write additive PATCH ----
    # NOTE: A Graph PATCH REPLACES a complex property (web, api) wholesale, so we
    # start from the FULL existing objects and only merge in the additions —
    # never dropping implicitGrant, token version, logoutUrl, knownClientApps, etc.
    $newUris = @($uris); if (-not $hasUri) { $newUris += $resource }

    $newScopes = @($scopes)
    if (-not $hasScope) {
        $newScopes += [pscustomobject]@{
            id = $scopeId; value = $ScopeValue; type = 'User'; isEnabled = $true
            adminConsentDisplayName = 'Access KoreNet fleet API as the signed-in user'
            adminConsentDescription = 'Allows the agent to call the KoreNet fleet API on behalf of the signed-in user.'
            userConsentDisplayName  = 'Access KoreNet as you'
            userConsentDescription  = 'Allows the agent to call the KoreNet fleet API as you.'
        }
    }

    $newPreauth = @($preauth)
    foreach ($cid in $PreAuthClientIds) {
        $entry = $newPreauth | Where-Object { $_.appId -eq $cid } | Select-Object -First 1
        if ($entry) {
            if ($entry.delegatedPermissionIds -notcontains $scopeId) {
                $entry.delegatedPermissionIds = @($entry.delegatedPermissionIds) + $scopeId
            }
        } else {
            $newPreauth += [pscustomobject]@{ appId = $cid; delegatedPermissionIds = @($scopeId) }
        }
    }

    # Preserve full existing web object, merge the consent redirect.
    $web = if ($app.web) { $app.web } else { [pscustomobject]@{} }
    if (-not ($web.PSObject.Properties.Name -contains 'redirectUris')) {
        $web | Add-Member -NotePropertyName redirectUris -NotePropertyValue @() -Force
    }
    $webRedirects = @($web.redirectUris)
    if ($webRedirects -notcontains $ConsentRedirect) { $webRedirects += $ConsentRedirect }
    $web.redirectUris = $webRedirects

    # Preserve full existing api object, merge scopes + preauth.
    $api = if ($app.api) { $app.api } else { [pscustomobject]@{} }
    foreach ($p in @('oauth2PermissionScopes','preAuthorizedApplications')) {
        if (-not ($api.PSObject.Properties.Name -contains $p)) {
            $api | Add-Member -NotePropertyName $p -NotePropertyValue @() -Force
        }
    }

    # Graph validates preAuthorizedApplications.delegatedPermissionIds against the
    # ALREADY-PERSISTED scopes, so a brand-new scope id can't be pre-authorized in
    # the same request. Do it in two phases: (1) URI + redirect + scope, then
    # (2) pre-authorizations referencing the now-persisted scope id.
    $patch = {
        param($obj, $payload, $label)
        $json = $payload | ConvertTo-Json -Depth 20
        $t = New-TemporaryFile
        [System.IO.File]::WriteAllText($t.FullName, $json, (New-Object System.Text.UTF8Encoding($false)))
        $out = az rest --method PATCH --uri "https://graph.microsoft.com/v1.0/applications/$obj" `
            --headers "Content-Type=application/json" --body "@$($t.FullName)" --only-show-errors 2>&1
        $ok = ($LASTEXITCODE -eq 0)
        Remove-Item $t.FullName -Force -ErrorAction SilentlyContinue
        if (-not $ok) { Write-Host "      $label FAILED: $($out -join ' ')" }
        return $ok
    }

    Write-Host "  [$agent] repair app $appId (uri=$hasUri redirect=$hasRedirect scope=$hasScope preauth=$hasPreauth)"

    # Phase 1: identifierUris + web redirect + oauth2PermissionScopes (keep existing preauth).
    $api.oauth2PermissionScopes = $newScopes
    $phase1 = [ordered]@{ identifierUris = $newUris; web = $web; api = $api }
    $ok1 = & $patch $objectId $phase1 'phase1(uri/redirect/scope)'

    # Phase 2: pre-authorize the Copilot/Teams clients against the (now persisted) scope.
    $ok2 = $true
    if ($ok1) {
        $api.preAuthorizedApplications = $newPreauth
        $phase2 = [ordered]@{ api = $api }
        $ok2 = & $patch $objectId $phase2 'phase2(preAuthorizedApplications)'
    }
    if ($ok1 -and $ok2) { Write-Host "      done" }
}

Write-Host "`n=== SUMMARY ==="
$results | Sort-Object action, agent | Format-Table agent, exists, uri, redirect, scope, preauth, action -AutoSize
$repair = @($results | Where-Object { $_.action -eq 'REPAIR' }).Count
$ok     = @($results | Where-Object { $_.action -eq 'OK' }).Count
$missing= @($results | Where-Object { $_.action -eq 'APP-NOT-FOUND' }).Count
Write-Host "OK=$ok  NEEDS-REPAIR=$repair  APP-NOT-FOUND=$missing  (mode: $([string]($Apply ? 'APPLIED' : 'DRY-RUN')))"
