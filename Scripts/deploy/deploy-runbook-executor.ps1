# Build mcp/runbook-executor from a minimal staged context and roll out on AKS.
param(
    [string]$Tag = "",
    [string]$Registry = "korenetsacr",
    [string]$Namespace = "korenet-copilot",
    [string]$Deployment = "mcp-runbook-executor",
    [switch]$SkipBuild,
    [switch]$SkipRollout
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
Set-Location $RepoRoot

if (-not $Tag) {
    $Tag = "payroll-parallel-250-$((git rev-parse --short HEAD))"
}

$Image = "${Registry}.azurecr.io/mcp/runbook-executor:${Tag}"
$StageRoot = & (Join-Path $PSScriptRoot "stage-runbook-executor-context.ps1")

try {
    if (-not $SkipBuild) {
        Write-Host "Staging context: $StageRoot"
        Write-Host "ACR build -> $Image"
        az acr build `
            --registry $Registry `
            --image "mcp/runbook-executor:$Tag" `
            --file Tools/runbook-executor/Dockerfile `
            $StageRoot
        if ($LASTEXITCODE -ne 0) {
            throw "ACR build failed for $Image"
        }
    }

    if (-not $SkipRollout) {
        # Single-writer deploy: Lease mutex + digest pinning + atomic patch.
        # Direct `kubectl set image` races other writers (observed: truncated
        # digest -> InvalidImageName, competing rollout generations).
        Write-Host "Rolling $Namespace/$Deployment to $Image (lease-guarded)"
        python (Join-Path $PSScriptRoot "deploy_runbook_executor.py") `
            --image "mcp/runbook-executor:$Tag" `
            --namespace $Namespace `
            --deployment $Deployment `
            --holder ("ps1-" + $PID)
        if ($LASTEXITCODE -ne 0) {
            throw "Guarded rollout failed for $Image"
        }
    }

    Write-Host "Done: $Image"
}
finally {
    # Remove this run's unique staged context so it can't be reused or accumulate.
    if ($StageRoot -and (Test-Path $StageRoot)) {
        Remove-Item -Path $StageRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
