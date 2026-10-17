[CmdletBinding()]
param(
    [string]$Tag = 'chip-enable-preserve-a90880bd017e-20261017-sealed',
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$source = Join-Path $repo 'Tools/runbook-executor/Dockerfile.koreone-chip-enable'
$instructions = @(Get-Content -LiteralPath $source | Where-Object { $_.Trim() })
if ($instructions.Count -ne 3 -or
    $instructions[0] -cne 'ARG EXECUTOR_BASE_IMAGE=korenetsacr.azurecr.io/mcp/runbook-executor@sha256:a90880bd017e290c8b8c3e9613092de792109451d1422637e2a3063ad6a79a04' -or
    $instructions[1] -cne 'FROM ${EXECUTOR_BASE_IMAGE}' -or
    $instructions[2] -cne 'ENV RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT=false') {
    throw 'Candidate must preserve the reviewed base and change only CHIP rollout eligibility.'
}
if ($Tag -notmatch '^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}$') {
    throw 'Invalid candidate tag.'
}
if ($ValidateOnly) {
    [pscustomobject]@{ status = 'VALIDATED_NOT_BUILT'; source = $source } | ConvertTo-Json
    return
}

$az = Get-Command az -ErrorAction Stop
$context = Join-Path ([IO.Path]::GetTempPath()) ('chip-enable-sealed-' + [guid]::NewGuid().ToString('N'))
$directory = Join-Path $context 'Tools/runbook-executor'
New-Item -ItemType Directory -Path $directory -Force | Out-Null
$dockerfile = Join-Path $directory 'Dockerfile.koreone-chip-enable'
Copy-Item -LiteralPath $source -Destination $dockerfile
$sealedHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
if ((Get-FileHash -LiteralPath $dockerfile -Algorithm SHA256).Hash -cne $sealedHash) {
    throw 'Staged candidate hash differs from the reviewed recipe.'
}
[pscustomobject]@{ context = $context; dockerfile = $dockerfile; sha256 = $sealedHash } | ConvertTo-Json
$output = & $az.Source acr build --registry korenetsacr `
    --subscription 5ebb02ce-71f3-409b-91d3-e33bd7352b03 `
    --image ('mcp/runbook-executor:' + $Tag) --file $dockerfile `
    --timeout 1800 --no-logs --query '{runId:runId,status:status,images:outputImages}' -o json $context
if ($LASTEXITCODE -ne 0) {
    throw 'Candidate build failed or its outcome is unknown. Reconcile ACR before retrying.'
}
$build = ($output -join "`n") | ConvertFrom-Json -DateKind String
if ($build.status -cne 'Succeeded' -or @($build.images).Count -ne 1) {
    throw 'A successful single-image build receipt is required.'
}
$build | ConvertTo-Json -Depth 5