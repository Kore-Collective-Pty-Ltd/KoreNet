#requires -Version 7
<#
  Capture the FULL Graph error body (the real RAI/jailbreak/validation reason) for each
  agent that failed the UPDATE publish. Read-mostly: it re-attempts the appDefinitions POST
  once per agent and, on failure, dumps error.code + error.message + innererror + any RAI
  classification detail from $_.ErrorDetails.Message (which Invoke-MgGraphRequest populates
  with the raw JSON response body). No delete/create.
#>
param(
    [string[]]$Slugs = @('corridor-agent', 'eternal-dragon-kingdom', 'koredoctor', 'korehq'),
    [string]$TargetVersion = '90000.0.0'
)
$ErrorActionPreference = 'Stop'
$pz = Join-Path $PSScriptRoot 'MSTeamsNotification.Module\TeamsAgentManifests\production_zips'
& (Join-Path $PSScriptRoot 'Scripts\Connect-FleetGraphSession.ps1') -Mode Full

function Get-ExternalIdFromZip { param([string]$ZipPath)
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName())
    Expand-Archive -Path $ZipPath -DestinationPath $tmp -Force
    try { (Get-Content (Join-Path $tmp 'manifest.json') -Raw | ConvertFrom-Json).id } finally { Remove-Item $tmp -Recurse -Force -EA SilentlyContinue }
}

# catalog externalId -> id
$catalog = @{}
$next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
while ($next) { $page = Invoke-MgGraphRequest -Method GET -Uri $next; foreach ($a in @($page.value)) { if ($a.externalId) { $catalog[[string]$a.externalId] = [string]$a.id } }; $next = $page.'@odata.nextLink' }

foreach ($slug in $Slugs) {
    Write-Output "`n================ $slug ================"
    $zip = Get-ChildItem $pz -Filter "$slug-copilot-manifest-v$TargetVersion.zip" | Select-Object -First 1
    if (-not $zip) { Write-Output "  NO ZIP for $slug at v$TargetVersion"; continue }
    $ext = Get-ExternalIdFromZip -ZipPath $zip.FullName
    $id = $catalog[[string]$ext]
    Write-Output "  externalId=$ext teamsAppId=$id"
    if (-not $id) { Write-Output "  NOT IN CATALOG"; continue }
    $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$id/appDefinitions"
    try {
        Invoke-MgGraphRequest -Method POST -Uri $uri -InputFilePath $zip.FullName -ContentType 'application/zip' | Out-Null
        Write-Output "  RESULT: SUCCEEDED this attempt (was flaky/transient)"
    } catch {
        Write-Output "  RESULT: FAILED"
        Write-Output "  Exception : $($_.Exception.Message)"
        $body = $_.ErrorDetails.Message
        if (-not $body -and $_.Exception.Response) {
            try { $body = $_.Exception.Response.Content.ReadAsStringAsync().Result } catch {}
        }
        if ($body) {
            Write-Output "  --- RAW ERROR BODY ---"
            try {
                $j = $body | ConvertFrom-Json
                Write-Output "  code   : $($j.error.code)"
                Write-Output "  message: $($j.error.message)"
                if ($j.error.innererror) { Write-Output "  inner  : $($j.error.innererror | ConvertTo-Json -Depth 6 -Compress)" }
            } catch {
                Write-Output ("  " + ($body -replace '\s+', ' '))
            }
        } else {
            Write-Output "  (no response body captured)"
        }
    }
}
