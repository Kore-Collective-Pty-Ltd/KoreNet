# Enterprise ACR module build \x9d validates dockerignore allowlist, builds, verifies tag.
# Usage:
#   .\Scripts\build-module-acr.ps1 -Image banking-module -Dockerfile Banking.Module/Dockerfile
#   .\Scripts\build-module-acr.ps1 -Image livinci-orchestrator -Dockerfile services/livinci-orchestrator/Dockerfile -Wait
param(
    [Parameter(Mandatory = $true)]
    [string]$Image,
    [Parameter(Mandatory = $true)]
    [string]$Dockerfile,
    [string]$Registry = "korenetsacr",
    [string]$Tag = "7.7.7",
    [int]$MaxAttempts = 3,
    [switch]$Wait
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)

function Test-DockerignoreAllowlist {
    param([string[]]$RequiredPaths)
    $ignorePath = Join-Path (Get-Location) ".dockerignore"
    if (-not (Test-Path $ignorePath)) {
        throw ".dockerignore not found at repo root"
    }
    $content = Get-Content $ignorePath -Raw
    foreach ($path in $RequiredPaths) {
        $normalized = $path.TrimEnd("/").Replace("\", "/")
        $needDir = "!$normalized/"
        $needGlob = "!$normalized/**"
        if ($content -notmatch [regex]::Escape($needDir) -and $content -notmatch [regex]::Escape($needGlob)) {
            throw "dockerignore missing allowlist for '$normalized'. Add '!$normalized/' and '!$normalized/**'"
        }
    }
}

function Get-ModuleAllowlistFromDockerfile {
    param([string]$DockerfilePath)
    $paths = @()
    $dfDir = Split-Path $DockerfilePath -Parent
    if ($dfDir -and $dfDir -ne ".") { $paths += $dfDir.Replace("\", "/") }
    foreach ($line in Get-Content $DockerfilePath) {
        foreach ($match in [regex]::Matches($line, 'COPY\s+\["([^"/\\]+)/')) {
            $paths += $match.Groups[1].Value
        }
        if ($line -match 'COPY\s+services/([^/\s]+)/') {
            $paths += "services/$($Matches[1])"
        }
    }
    return @($paths | Select-Object -Unique)
}

if (-not (Test-Path $Dockerfile)) {
    throw "Dockerfile not found: $Dockerfile"
}

$allowlist = Get-ModuleAllowlistFromDockerfile -DockerfilePath $Dockerfile
if (@($allowlist).Count -gt 0) {
    Test-DockerignoreAllowlist -RequiredPaths $allowlist
    Write-Host "dockerignore allowlist OK: $($allowlist -join ', ')" -ForegroundColor DarkGreen
}

$attempt = 0
$runId = $null
while ($attempt -lt $MaxAttempts) {
    $attempt++
    Write-Host "ACR build attempt $attempt/$MaxAttempts -> ${Registry}/${Image}:${Tag}" -ForegroundColor Cyan

    $args = @(
        "acr", "build",
        "--registry", $Registry,
        "--image", "${Image}:${Tag}",
        "--image", "${Image}:latest",
        "--file", $Dockerfile,
        "."
    )
    if (-not $Wait) { $args += "--no-wait" }

    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & az @args 2>&1 | Out-String
    } finally {
        $ErrorActionPreference = $prevEap
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host $out -ForegroundColor Red
        if ($attempt -ge $MaxAttempts) { throw "ACR build submission failed for $Image" }
        Start-Sleep -Seconds ([Math]::Min(60, 15 * $attempt))
        continue
    }

    if ($out -match "Run ID:\s*(\w+)") { $runId = $Matches[1] }
    elseif ($out -match "Queued a build with ID:\s*(\w+)") { $runId = $Matches[1] }
    Write-Host $out.Trim()
    break
}

if ($Wait -and $runId) {
    Write-Host "Waiting for run $runId..." -ForegroundColor Yellow
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        az acr task wait --registry $Registry --run-id $runId --timeout 3600 2>&1 | Out-Null
    } finally {
        $ErrorActionPreference = $prevEap
    }

    $runJson = az acr task list-runs -r $Registry --top 20 -o json 2>$null | ConvertFrom-Json
    $run = $runJson | Where-Object { $_.runId -eq $runId } | Select-Object -First 1
    if (-not $run) {
        $run = az acr build -r $Registry --run-id $runId -o json 2>$null | ConvertFrom-Json
    }
    if ($run.status -ne "Succeeded") {
        $env:PYTHONIOENCODING = "utf-8"
        az acr task logs --registry $Registry --run-id $runId 2>&1 | Select-Object -Last 40
        throw "ACR build $runId failed (status=$($run.status))"
    }
    Write-Host "ACR run $runId status=$($run.status)" -ForegroundColor Green
}

$tags = az acr repository show-tags --name $Registry --repository $Image --orderby time_desc --top 5 -o tsv 2>$null
if ($tags -notcontains $Tag) {
    Write-Host "Tag $Tag not visible yet (build may still be running). Recent tags: $tags" -ForegroundColor Yellow
} else {
    Write-Host "Verified tag ${Image}:${Tag} in $Registry" -ForegroundColor Green
}

Write-Host "Done: ${Registry}.azurecr.io/${Image}:${Tag}"
