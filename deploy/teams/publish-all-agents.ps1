<#
.SYNOPSIS
  Robust, non-interactive publisher for KoreNet agent Teams apps to the org catalog.

  Uses APP-ONLY (client credentials) auth against Microsoft Graph so the session
  cannot drop mid-batch (the interactive Connect-MgGraph path stalls after a few
  apps). Creates a short-lived client secret on the mcp-graph app registration,
  uses it, then DELETES it. The secret value is never written to the console or
  to disk.

  For each built package it:
    1. Bumps the manifest 'version' to -Target (in a temp copy; originals untouched).
    2. Deletes any non-'published' (pending/submitted) appDefinition that would
       otherwise block the update with a Conflict.
    3. POSTs the new appDefinition (update in place) or a new app if not present.

.PARAMETER Target
  The version to stamp on every agent (e.g. 89.9.0). Must be higher than any
  currently-published version.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Target,
    [string]$AppId = '9af5cceb-3e55-4f49-9d70-8d5dadfd7e05',
    [string]$TenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    [string]$PackageDir = 'MSTeamsNotification.Module/TeamsAppPackages',
    [string]$LogFile = '_publish_appauth.log'
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Write-Log([string]$m) { $m | Out-File $LogFile -Append; Write-Host $m }

Set-Content $LogFile "app-auth publish $(Get-Date -Format o) target=$Target"

# --- 1. Ensure AppCatalog.ReadWrite.All is granted to the app (idempotent) ---
$graphSpId = az ad sp show --id 00000003-0000-0000-c000-000000000000 --query id -o tsv
$appSpId   = az ad sp show --id $AppId --query id -o tsv
$roleId    = az ad sp show --id 00000003-0000-0000-c000-000000000000 --query "appRoles[?value=='AppCatalog.ReadWrite.All' && contains(allowedMemberTypes,'Application')].id | [0]" -o tsv
$has = az rest --method GET --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$appSpId/appRoleAssignments" --query "value[?appRoleId=='$roleId'] | [0].id" -o tsv 2>$null
if (-not $has) {
    $body = @{ principalId = $appSpId; resourceId = $graphSpId; appRoleId = $roleId } | ConvertTo-Json -Compress
    $tmpJson = New-TemporaryFile
    $body | Out-File $tmpJson.FullName -Encoding ascii
    az rest --method POST --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$appSpId/appRoleAssignments" --headers "Content-Type=application/json" --body "@$($tmpJson.FullName)" | Out-Null
    Remove-Item $tmpJson.FullName -Force
    Write-Log "granted AppCatalog.ReadWrite.All (waiting 30s for propagation)"
    Start-Sleep -Seconds 30
} else {
    Write-Log "AppCatalog.ReadWrite.All already granted"
}

# --- 2. Create a short-lived client secret (value never echoed) ---
$credName = "kore-publish-temp-$(Get-Date -Format yyyyMMddHHmmss)"
$cred = az ad app credential reset --id $AppId --append --display-name $credName --years 1 -o json | ConvertFrom-Json
$secret = $cred.password
$keyId  = $cred.keyId
Write-Log "temp app credential created keyId=$keyId (value not shown)"

try {
    # --- 3. Acquire app-only Graph token (retry for secret propagation) ---
    $token = $null
    for ($i = 1; $i -le 8 -and -not $token; $i++) {
        Start-Sleep -Seconds 10
        try {
            $form = @{ grant_type = 'client_credentials'; client_id = $AppId; client_secret = $secret; scope = 'https://graph.microsoft.com/.default' }
            $resp = Invoke-RestMethod -Method POST -Uri "https://login.microsoftonline.com/$TenantId/oauth2/v2.0/token" -Body $form -ContentType 'application/x-www-form-urlencoded'
            $token = $resp.access_token
        } catch { }
    }
    if (-not $token) { throw "could not acquire app token" }
    Write-Log "app token acquired"
    $hdr = @{ Authorization = "Bearer $token" }

    # --- 4. Map catalog externalId -> app id ---
    $apps = (Invoke-RestMethod -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions&`$select=id,displayName,externalId" -Headers $hdr).value
    $map = @{}
    foreach ($ap in $apps) { $map[$ap.externalId.ToLower()] = $ap }

    $tmpdir = Join-Path $env:TEMP "kore-appauth"
    New-Item -ItemType Directory -Force -Path $tmpdir | Out-Null
    $seen = @{}; $upd = 0; $new = 0; $fail = 0

    foreach ($zip in (Get-ChildItem "$PackageDir/*.zip" | Sort-Object Name)) {
        # read manifest id
        $z = [System.IO.Compression.ZipFile]::OpenRead($zip.FullName)
        try {
            $e = $z.Entries | Where-Object { $_.Name -eq 'manifest.json' } | Select-Object -First 1
            $sr = New-Object System.IO.StreamReader($e.Open()); $mid = ((($sr.ReadToEnd()) | ConvertFrom-Json).id).ToLower(); $sr.Close()
        } finally { $z.Dispose() }
        if ($seen.ContainsKey($mid)) { continue }
        $seen[$mid] = $true
        $app = $map[$mid]

        # patch version in a temp copy
        $tmp = Join-Path $tmpdir $zip.Name
        Copy-Item $zip.FullName $tmp -Force
        $za = [System.IO.Compression.ZipFile]::Open($tmp, 'Update')
        try {
            $me = $za.Entries | Where-Object { $_.Name -eq 'manifest.json' } | Select-Object -First 1
            $rs = $me.Open(); $srr = New-Object System.IO.StreamReader($rs); $txt = $srr.ReadToEnd(); $srr.Dispose(); $rs.Dispose()
            $newtxt = [regex]::Replace($txt, '("version"\s*:\s*")\d+\.\d+\.\d+(")', ('${1}' + $Target + '${2}'), 1)
            $rs2 = $me.Open(); $rs2.SetLength(0); $sw = New-Object System.IO.StreamWriter($rs2); $sw.Write($newtxt); $sw.Dispose(); $rs2.Dispose()
        } finally { $za.Dispose() }
        $bytes = [System.IO.File]::ReadAllBytes($tmp)

        try {
            if ($app) {
                # delete any non-published (pending/submitted) appDefinition that blocks updates
                foreach ($d in $app.appDefinitions) {
                    if ($d.publishingState -and $d.publishingState -ne 'published') {
                        try { Invoke-RestMethod -Method DELETE -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)/appDefinitions/$($d.id)" -Headers $hdr | Out-Null; Write-Log "  cleared pending def on $($app.displayName) ($($d.publishingState))" } catch { }
                    }
                }
                Invoke-RestMethod -Method POST -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)/appDefinitions" -Headers $hdr -Body $bytes -ContentType 'application/zip' | Out-Null
                Write-Log "UPDATED   $($zip.Name) -> $Target"; $upd++
            } else {
                Invoke-RestMethod -Method POST -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps" -Headers $hdr -Body $bytes -ContentType 'application/zip' | Out-Null
                Write-Log "NEW       $($zip.Name) -> $Target"; $new++
            }
        } catch {
            Write-Log "FAILED    $($zip.Name) -> $($_.Exception.Message.Split([Environment]::NewLine)[0])"; $fail++
        }
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
    Write-Log "=== updated=$upd new=$new failed=$fail target=$Target ==="
}
finally {
    # --- 5. Always delete the temp credential ---
    try { az ad app credential delete --id $AppId --key-id $keyId | Out-Null; Write-Log "temp app credential deleted keyId=$keyId" }
    catch { Write-Log "WARNING: failed to delete temp credential keyId=$keyId - remove manually" }
}
