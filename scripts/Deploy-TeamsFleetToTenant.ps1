#Requires -Version 7.0
<#
.SYNOPSIS
  Build and publish KoreNet Teams fleet app packages to the tenant catalog (organization LOB apps).

.DESCRIPTION
  1. Builds production agent ZIPs (Build-AgentManifests.ps1 ? manifest 1.19)
  2. Builds main KoreNet Teams Integration bot ZIP (Build-TeamsAppPackages.ps1)
  3. Publishes each ZIP via Microsoft Graph (delegated admin token required)

.PARAMETER SkipBuild
  Skip rebuild; publish existing ZIPs only.

.PARAMETER DryRun
  List packages that would be published without calling Graph.

.PARAMETER CopilotProduction
  Publish Copilot-inclusive production_zips (v80.0.0). Default: bot-only TeamsAppPackages/*.zip.

.PARAMETER UseTeamsModule
  Publish via New-TeamsApp (MicrosoftTeams module) instead of Graph REST.

.NOTES
  Requires: az login as Global Admin / Teams Administrator with AppCatalog.ReadWrite.All (delegated).
  Graph app-only (client credentials) returns 403 for catalog publish ù use signed-in user.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [switch]$SkipBuild,
    [switch]$DryRun,
    [switch]$CopilotProduction,
    [switch]$UseTeamsModule
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$moduleDir = Join-Path $root 'MSTeamsNotification.Module'
$productionZips = Join-Path $moduleDir 'TeamsAgentManifests\production_zips'
$teamsAppPackages = Join-Path $moduleDir 'TeamsAppPackages'
$mainZip = Join-Path $teamsAppPackages 'KoreNetTeamsIntegration.zip'

function Ensure-AppCatalogGraphToken {
    $scope = 'https://graph.microsoft.com/AppCatalog.ReadWrite.All'
    $token = az account get-access-token --resource https://graph.microsoft.com --scope $scope --query accessToken -o tsv 2>&1
    if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($token)) {
        return $token.Trim()
    }

    Write-Host "`nGraph token missing AppCatalog.ReadWrite.All ù one-time admin consent required." -ForegroundColor Yellow
    Write-Host "Complete sign-in in the browser (or device code) when prompted.`n" -ForegroundColor Gray
    az login --scope $scope --tenant (az account show --query tenantId -o tsv) 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'az login failed ù cannot publish to Teams catalog without AppCatalog.ReadWrite.All' }

    $token = az account get-access-token --resource https://graph.microsoft.com --scope $scope --query accessToken -o tsv 2>&1
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($token)) {
        throw "Still missing AppCatalog.ReadWrite.All after login. Run: az login --scope $scope"
    }
    return $token.Trim()
}

function Get-GraphAccessToken {
    return Ensure-AppCatalogGraphToken
}

function Publish-TeamsAppPackage {
    param(
        [string]$ZipPath,
        [string]$DisplayLabel
    )

    if (-not (Test-Path $ZipPath)) {
        throw "ZIP not found: $ZipPath"
    }

    $sizeKb = [math]::Round((Get-Item $ZipPath).Length / 1KB, 1)
    if ($DryRun) {
        Write-Host "  [DryRun] Would publish $DisplayLabel ($sizeKb KB)" -ForegroundColor DarkGray
        return [pscustomobject]@{ success = $true; status = 'DryRun'; name = $DisplayLabel }
    }

    if (-not $PSCmdlet.ShouldProcess($DisplayLabel, 'Publish Teams app package to tenant catalog')) {
        return [pscustomobject]@{ success = $true; status = 'Skipped'; name = $DisplayLabel }
    }

    try {
        if ($UseTeamsModule) {
            if (-not (Get-Module MicrosoftTeams -ListAvailable)) {
                throw 'MicrosoftTeams module not installed. Run: Install-Module MicrosoftTeams -Scope CurrentUser'
            }
            if (-not (Get-Module MicrosoftTeams)) { Import-Module MicrosoftTeams -ErrorAction Stop }
            if (-not (Get-PSSession | Where-Object { $_.ConfigurationName -eq 'Microsoft.Exchange' -or $_.Name -match 'Teams' })) {
                $null = Ensure-AppCatalogGraphToken
                Connect-MicrosoftTeams -ErrorAction Stop | Out-Null
            }
            $app = New-TeamsApp -DistributionMethod organization -Path $ZipPath -ErrorAction Stop
            Write-Host "  [OK] $DisplayLabel (Teams module) id=$($app.Id)" -ForegroundColor Green
            return [pscustomobject]@{
                success    = $true
                status     = 'Published'
                name       = $DisplayLabel
                teamsAppId = $app.Id
            }
        }

        $token = Get-GraphAccessToken
        $uri = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps'
        $bytes = [System.IO.File]::ReadAllBytes($ZipPath)
        $response = Invoke-WebRequest -Method POST -Uri $uri `
            -Headers @{
                Authorization  = "Bearer $token"
                'Content-Type'   = 'application/zip'
            } `
            -Body $bytes `
            -UseBasicParsing

        $app = $response.Content | ConvertFrom-Json
        Write-Host "  [OK] $DisplayLabel ù id=$($app.id) externalId=$($app.externalId)" -ForegroundColor Green
        return [pscustomobject]@{
            success    = $true
            status     = 'Published'
            name       = $DisplayLabel
            teamsAppId = $app.id
            externalId = $app.externalId
        }
    } catch {
        $detail = $_.Exception.Message
        if ($_.ErrorDetails.Message) {
            try {
                $err = $_.ErrorDetails.Message | ConvertFrom-Json
                $detail = $err.error.message
            } catch { $detail = $_.ErrorDetails.Message }
        }
        Write-Host "  [FAIL] $DisplayLabel ù $detail" -ForegroundColor Red
        return [pscustomobject]@{ success = $false; status = 'Failed'; name = $DisplayLabel; error = $detail }
    }
}

Write-Host "`n=== Deploy KoreNet Teams Fleet to Tenant ===" -ForegroundColor Cyan

if (-not $SkipBuild) {
    if ($CopilotProduction) {
        Write-Host "`n[1/3] Building production agent packages (manifest 1.19, Copilot)..." -ForegroundColor Yellow
        Push-Location $moduleDir
        try {
            & (Join-Path $moduleDir 'Build-AgentManifests.ps1')
            if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-AgentManifests.ps1 exited $LASTEXITCODE" }
        } finally { Pop-Location }
    }

    Write-Host "`n[2/3] Building bot-only Teams app packages (manifest 1.16)..." -ForegroundColor Yellow
    Push-Location $moduleDir
    try {
        & (Join-Path $moduleDir 'Build-TeamsAppPackages.ps1')
        if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-TeamsAppPackages.ps1 exited $LASTEXITCODE" }
    } finally { Pop-Location }
} else {
    Write-Host "`n[1-2/3] Skipping build (-SkipBuild)" -ForegroundColor DarkGray
}

Write-Host "`n[3/3] Publishing to tenant app catalog..." -ForegroundColor Yellow
if (-not $DryRun) { $null = Ensure-AppCatalogGraphToken }
$results = [System.Collections.Generic.List[object]]::new()

if (Test-Path $mainZip) {
    $results.Add((Publish-TeamsAppPackage -ZipPath $mainZip -DisplayLabel 'KoreNet Teams Integration (main)'))
} else {
    Write-Host "  [WARN] Main package missing: $mainZip ù run build without -SkipBuild" -ForegroundColor Yellow
}

$agentZips = @()
if ($CopilotProduction) {
    if (Test-Path $productionZips) {
        $agentZips = Get-ChildItem $productionZips -Filter '*-copilot-manifest-v*.zip' | Sort-Object Name
    }
} elseif (Test-Path $teamsAppPackages) {
    $agentZips = Get-ChildItem $teamsAppPackages -Filter '*.zip' |
        Where-Object { $_.Name -ne 'KoreNetTeamsIntegration.zip' } |
        Sort-Object Name
}
foreach ($zip in $agentZips) {
    $results.Add((Publish-TeamsAppPackage -ZipPath $zip.FullName -DisplayLabel $zip.Name))
    Start-Sleep -Milliseconds 500
}

$ok = @($results | Where-Object { $_.success }).Count
$fail = @($results | Where-Object { -not $_.success }).Count
Write-Host "`n=== SUMMARY ===" -ForegroundColor White
Write-Host "Published: $ok  Failed: $fail  Total: $($results.Count)"
if ($fail -gt 0) {
    Write-Host "`nNext steps for failures:" -ForegroundColor Yellow
    Write-Host "  - Confirm signed-in user has Teams Administrator + AppCatalog.ReadWrite.All (delegated)"
    Write-Host "  - Fix manifest validation errors, rebuild, re-run without -SkipBuild"
    Write-Host "  - Or upload single ZIP manually: Teams admin ? Manage apps ? Upload"
    exit 1
}

Write-Host "`nFleet apps are in the tenant catalog (organization). Add to Setup / Permission policies for users." -ForegroundColor Green
