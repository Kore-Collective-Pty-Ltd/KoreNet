[CmdletBinding()]
param(
    [string]$Tag = '',
    [string]$BaseImage = '',
    [string]$VerifyCandidateImage = '',
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$source = Join-Path $repo 'Tools/runbook-executor/Dockerfile.koreone-chip-enable'
$instructions = @(Get-Content -LiteralPath $source | Where-Object { $_.Trim() })
if ($instructions.Count -ne 3 -or
    $instructions[0] -cne 'ARG EXECUTOR_BASE_IMAGE' -or
    $instructions[1] -cne 'FROM ${EXECUTOR_BASE_IMAGE}' -or
    $instructions[2] -cne 'ENV RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT=false') {
    throw 'Candidate must preserve the reviewed base and change only CHIP rollout eligibility.'
}
if (-not $Tag) {
    $Tag = 'chip-enable-' + [DateTime]::UtcNow.ToString('yyyyMMddHHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
}
if ($Tag -notmatch '^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}$') {
    throw 'Invalid candidate tag.'
}
if ($ValidateOnly) {
    [pscustomobject]@{ status = 'VALIDATED_NOT_BUILT'; source = $source } | ConvertTo-Json
    return
}

$az = Get-Command az -ErrorAction Stop
$kubectl = Get-Command kubectl -ErrorAction Stop
$raw = & $kubectl.Source --context akskoreneet get deployment mcp-runbook-executor -n korenet-copilot -o json
if ($LASTEXITCODE -ne 0) { throw 'Cannot verify the live executor baseline.' }
$live = ($raw -join "`n") | ConvertFrom-Json
$containers = @($live.spec.template.spec.containers | Where-Object name -eq 'mcp-runbook-executor')
if ($containers.Count -ne 1) { throw 'Expected exactly one executor container.' }
$currentImage = $containers[0].image
if ($currentImage -notmatch '^korenetsacr\.azurecr\.io/mcp/runbook-executor@sha256:[a-f0-9]{64}$') {
    throw 'Live executor must use the canonical repository and an immutable digest.'
}
if ($BaseImage -and $BaseImage -cne $currentImage) {
    throw 'Requested base is not the current executor image. Refusing a stale build.'
}
$replicas = [int]$live.spec.replicas
if ($replicas -lt 1 -or $live.status.readyReplicas -ne $replicas -or
    $live.status.updatedReplicas -ne $replicas -or $live.status.availableReplicas -ne $replicas -or
    $live.status.observedGeneration -lt $live.metadata.generation) {
    throw 'The live executor baseline must be fully Ready before building.'
}
$BaseImage = $currentImage
if ($VerifyCandidateImage) {
    if ($VerifyCandidateImage -notmatch '^korenetsacr\.azurecr\.io/mcp/runbook-executor@sha256:[a-f0-9]{64}$') {
        throw 'Candidate must use the canonical repository and an immutable digest.'
    }
    $docker = Get-Command docker -ErrorAction Stop
    & $docker.Source pull --quiet $BaseImage
    if ($LASTEXITCODE -ne 0) { throw 'Base image pull failed.' }
    & $docker.Source pull --quiet $VerifyCandidateImage
    if ($LASTEXITCODE -ne 0) { throw 'Candidate image pull failed.' }
    $raw = & $docker.Source image inspect $BaseImage $VerifyCandidateImage
    if ($LASTEXITCODE -ne 0) { throw 'Image inspection failed.' }
    $images = @(($raw -join "`n") | ConvertFrom-Json -Depth 100)
    if ($images.Count -ne 2 -or
        ($images[0].RootFS.Layers -join ',') -cne ($images[1].RootFS.Layers -join ',')) {
        throw 'Candidate filesystem differs from the live base.'
    }
    $flag = @($images[1].Config.Env | Where-Object { $_.StartsWith('RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT=') })
    if ($flag.Count -ne 1 -or $flag[0] -cne 'RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT=false') {
        throw 'Candidate CHIP rollout eligibility flag is invalid.'
    }
    foreach ($image in $images) {
        $image.Config.Env = @($image.Config.Env | Where-Object { -not $_.StartsWith('RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT=') })
    }
    if (($images[0].Config | ConvertTo-Json -Depth 100 -Compress) -cne
        ($images[1].Config | ConvertTo-Json -Depth 100 -Compress)) {
        throw 'Candidate changes unrelated runtime configuration.'
    }
    [pscustomobject]@{
        status = 'VERIFIED_NOT_DEPLOYED'; baseImage = $BaseImage; candidateImage = $VerifyCandidateImage
        deploymentUid = $live.metadata.uid; filesystemLayersIdentical = $true
        runtimeConfigurationPreserved = $true; onlyChangedSetting = 'RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT=false'
    } | ConvertTo-Json
    return
}
$context = Join-Path ([IO.Path]::GetTempPath()) ('chip-enable-sealed-' + [guid]::NewGuid().ToString('N'))
$directory = Join-Path $context 'Tools/runbook-executor'
New-Item -ItemType Directory -Path $directory -Force | Out-Null
$dockerfile = Join-Path $directory 'Dockerfile.koreone-chip-enable'
Copy-Item -LiteralPath $source -Destination $dockerfile
$sealedHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
if ((Get-FileHash -LiteralPath $dockerfile -Algorithm SHA256).Hash -cne $sealedHash) {
    throw 'Staged candidate hash differs from the reviewed recipe.'
}
[pscustomobject]@{
    context = $context; dockerfile = $dockerfile; sha256 = $sealedHash
    baseImage = $BaseImage; deploymentUid = $live.metadata.uid; generation = $live.metadata.generation
    tag = $Tag
} | ConvertTo-Json
$output = & $az.Source acr build --registry korenetsacr `
    --subscription 5ebb02ce-71f3-409b-91d3-e33bd7352b03 `
    --image ('mcp/runbook-executor:' + $Tag) --file $dockerfile `
    --build-arg ('EXECUTOR_BASE_IMAGE=' + $BaseImage) `
    --timeout 1800 --no-logs --query '{runId:runId,status:status,images:outputImages}' -o json $context
if ($LASTEXITCODE -ne 0) {
    throw 'Candidate build failed or its outcome is unknown. Reconcile ACR before retrying.'
}
$build = ($output -join "`n") | ConvertFrom-Json -DateKind String
if ($build.status -cne 'Succeeded' -or @($build.images).Count -ne 1) {
    throw 'A successful single-image build receipt is required.'
}
$build | ConvertTo-Json -Depth 5
