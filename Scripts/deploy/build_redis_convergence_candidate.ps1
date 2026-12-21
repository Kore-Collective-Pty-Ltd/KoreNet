[CmdletBinding()]
param(
    [string]$Tag = '',
    [string]$BaseImage = '',
    [string]$PayloadImage = 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:bb7d138674bd06b4a806477092f980df209738259101fab18ca05e5a759a1b32',
    [string]$PayloadSourceSha = '074f6ce9511ea9fea380e54e5a17f263298add2a',
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$recipe = Join-Path $repo 'Tools/runbook-executor/Dockerfile.redis-convergence'
$imagePattern = '^korenetsacr\.azurecr\.io/mcp/runbook-executor@sha256:[a-f0-9]{64}$'
$correlationId = [guid]::NewGuid().ToString()
$allowedFiles = @('approvalNonceStore.js', 'approvalNonceStore.js.map')
$instructions = @(Get-Content -LiteralPath $recipe | Where-Object { $_.Trim() })
$copies = @($instructions | Where-Object { $_ -cmatch '^COPY ' })
if ($copies.Count -ne 2 -or
    $copies[0] -cne 'COPY runtime-overlay/approvalNonceStore.js /app/dist/approvalNonceStore.js' -or
    $copies[1] -cne 'COPY runtime-overlay/approvalNonceStore.js.map /app/dist/approvalNonceStore.js.map' -or
    @($instructions | Where-Object { $_ -cmatch '^(ENV|USER|ENTRYPOINT|CMD|ADD) ' }).Count -ne 0 -or
    @($instructions | Where-Object { $_ -cmatch '^FROM ' }).Count -ne 1 -or
    $instructions[1] -cne 'FROM ${EXECUTOR_BASE_IMAGE}') {
    throw 'Convergence recipe may only inherit its pinned base and overlay the two reviewed provenance files.'
}
if ($PayloadImage -notmatch $imagePattern -or $PayloadSourceSha -notmatch '^[a-f0-9]{40}$' -or
    ($BaseImage -and $BaseImage -notmatch $imagePattern)) {
    throw 'Canonical immutable executor digests and a full payload source SHA are required.'
}
if (-not $Tag) {
    $Tag = 'redis-convergence-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ') + '-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
}
if ($Tag -notmatch '^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}$') { throw 'Invalid candidate tag.' }
if ($ValidateOnly) {
    [pscustomobject]@{
        eventType = 'executor.redis.convergence.recipe.validated'
        correlationId = $correlationId; causationId = $correlationId
        timestampUtc = [DateTime]::UtcNow.ToString('o')
        status = 'RECIPE_VALIDATED_NOT_BUILT'; runtimeFiles = $allowedFiles
        productionChanged = $false; permissionsChanged = $false
    } | ConvertTo-Json
    return
}

function Get-ConvergedExecutor {
    $raw = & kubectl --context akskoreneet -n korenet-copilot get deployment mcp-runbook-executor --request-timeout=20s -o json
    if ($LASTEXITCODE -ne 0) { throw 'Live executor baseline is unavailable.' }
    $deployment = ($raw -join "`n") | ConvertFrom-Json
    $containers = @($deployment.spec.template.spec.containers | Where-Object name -eq 'mcp-runbook-executor')
    if ($containers.Count -ne 1 -or $containers[0].image -notmatch $imagePattern) {
        throw 'One canonical digest-pinned executor container is required.'
    }
    $desired = $deployment.spec.replicas
    if ($desired -lt 1 -or $deployment.status.observedGeneration -ne $deployment.metadata.generation -or
        $deployment.status.replicas -ne $desired -or $deployment.status.readyReplicas -ne $desired -or
        $deployment.status.updatedReplicas -ne $desired -or $deployment.status.availableReplicas -ne $desired) {
        throw 'Wait for the current executor rollout to converge before building another candidate.'
    }
    return [ordered]@{
        uid = $deployment.metadata.uid; generation = $deployment.metadata.generation
        image = $containers[0].image; desired = $desired
        observedAtUtc = [DateTime]::UtcNow.ToString('o')
    }
}

$recipeSourceSha = (& git -C $repo rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $recipeSourceSha -notmatch '^[a-f0-9]{40}$') { throw 'Recipe source revision unavailable.' }
foreach ($file in @('Tools/runbook-executor/Dockerfile.redis-convergence', 'Scripts/deploy/build_redis_convergence_candidate.ps1')) {
    $expected = (& git -C $repo rev-parse ($recipeSourceSha + ':' + $file)).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Release recipe and driver must be committed before building.' }
    $actual = (& git -C $repo hash-object --no-filters (Join-Path $repo $file)).Trim()
    if ($LASTEXITCODE -ne 0 -or $actual -cne $expected) { throw 'Release source changed after its commit.' }
}
$baseline = Get-ConvergedExecutor
if ($BaseImage -and $BaseImage -cne $baseline.image) { throw 'Requested base is stale; refusing a competing release.' }
$BaseImage = $baseline.image
$root = Join-Path ([IO.Path]::GetTempPath()) ('executor-redis-convergence-' + [guid]::NewGuid().ToString('N'))
$context = Join-Path $root 'context'
$overlay = Join-Path $context 'runtime-overlay'
New-Item -ItemType Directory -Path $overlay -Force | Out-Null
$stagedRecipe = Join-Path $context 'Dockerfile'
Copy-Item -LiteralPath $recipe -Destination $stagedRecipe
$recipeHash = (Get-FileHash $stagedRecipe -Algorithm SHA256).Hash.ToLowerInvariant()
$receiptPath = Join-Path $root 'release-provenance.json'
$receipt = [ordered]@{
    eventType = 'executor.redis.convergence.candidate'
    correlationId = $correlationId; causationId = $correlationId
    timestampUtc = [DateTime]::UtcNow.ToString('o')
    status = 'PREPARING'; context = $context; recipeSourceSha = $recipeSourceSha
    recipeSha256 = $recipeHash; baseImage = $BaseImage; baseline = $baseline
    payloadImage = $PayloadImage; payloadSourceSha = $PayloadSourceSha
    tag = $Tag; productionChanged = $false; permissionsChanged = $false
    deploymentAllowed = $false; build = $null
}
$receipt | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $receiptPath -Encoding utf8
try {
    foreach ($image in @($BaseImage, $PayloadImage)) {
        & docker pull --quiet $image
        if ($LASTEXITCODE -ne 0) { throw 'Approved image pull failed; no credential fallback is permitted.' }
    }
    $raw = & docker image inspect $PayloadImage
    if ($LASTEXITCODE -ne 0) { throw 'Payload image inspection failed.' }
    $payloadMetadata = @(($raw -join "`n") | ConvertFrom-Json)[0]
    $source = @($payloadMetadata.Config.Env | Where-Object { $_.StartsWith('KORENET_IMAGE_SOURCE_SHA=') })
    if ($source.Count -ne 1 -or $source[0] -cne ('KORENET_IMAGE_SOURCE_SHA=' + $PayloadSourceSha)) {
        throw 'Payload image source revision does not match the reviewed fix.'
    }
    $container = & docker create --network none --read-only --cap-drop ALL --security-opt no-new-privileges --entrypoint node $PayloadImage -e 'process.exit(0)'
    if ($LASTEXITCODE -ne 0) { throw 'Offline payload extraction container could not be created.' }
    try {
        foreach ($file in $allowedFiles) {
            & docker cp ($container + ':/app/dist/' + $file) (Join-Path $overlay $file)
            if ($LASTEXITCODE -ne 0) { throw 'Reviewed runtime payload is missing.' }
        }
    } finally {
        & docker rm $container | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Temporary extraction-container cleanup failed.' }
    }
    $files = @(Get-ChildItem -LiteralPath $overlay -File)
    if ($files.Count -ne 2 -or @($files | Where-Object Name -notin $allowedFiles).Count -ne 0) {
        throw 'Unexpected runtime overlay contents.'
    }
    $hashes = [ordered]@{}
    foreach ($file in $allowedFiles) { $hashes[$file] = (Get-FileHash (Join-Path $overlay $file) -Algorithm SHA256).Hash.ToLowerInvariant() }
    $receipt.payloadHashes = $hashes
    $current = Get-ConvergedExecutor
    if ($current.uid -cne $baseline.uid -or $current.generation -ne $baseline.generation -or $current.image -cne $BaseImage) {
        throw 'Executor changed during preparation; candidate must be rebased before building.'
    }
    if ((Get-FileHash $stagedRecipe -Algorithm SHA256).Hash.ToLowerInvariant() -cne $recipeHash) { throw 'Sealed recipe changed.' }
    $receipt.status = 'BUILD_SUBMITTED'
    $receipt | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $receiptPath -Encoding utf8
    Write-Output ('RELEASE_RECEIPT=' + $receiptPath)
    $output = & az acr build --registry korenetsacr --subscription 5ebb02ce-71f3-409b-91d3-e33bd7352b03 `
        --image ('mcp/runbook-executor:' + $Tag) --file $stagedRecipe --platform linux/amd64 `
        --build-arg ('EXECUTOR_BASE_IMAGE=' + $BaseImage) --build-arg ('RECIPE_SOURCE_SHA=' + $recipeSourceSha) `
        --build-arg ('PROVENANCE_SOURCE_SHA=' + $PayloadSourceSha) `
        --build-arg ('PROVENANCE_PAYLOAD_SHA256=' + $hashes['approvalNonceStore.js']) `
        --build-arg ('PROVENANCE_MAP_SHA256=' + $hashes['approvalNonceStore.js.map']) `
        --timeout 1800 --no-logs --query '{runId:runId,status:status,images:outputImages}' -o json $context
    if ($LASTEXITCODE -ne 0) { throw 'Build outcome requires ACR reconciliation; do not repeat the request blindly.' }
    $build = ($output -join "`n") | ConvertFrom-Json -AsHashtable -DateKind String
    $receipt.build = $build
    if ($build.status -cne 'Succeeded' -or @($build.images).Count -ne 1 -or $build.images[0].digest -notmatch '^sha256:[a-f0-9]{64}$') {
        throw 'A successful single-image immutable build receipt is required.'
    }
    $receipt.image = 'korenetsacr.azurecr.io/mcp/runbook-executor@' + $build.images[0].digest
    $current = Get-ConvergedExecutor
    if ($current.uid -cne $baseline.uid -or $current.generation -ne $baseline.generation -or $current.image -cne $BaseImage) {
        throw 'Base changed while building; do not promote this candidate without a fresh drift review.'
    }
    $receipt.status = 'BUILT_AWAITING_PAYLOAD_AND_RUNTIME_PARITY_VERIFICATION'
    $receipt | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $receiptPath -Encoding utf8
    [pscustomobject]@{ status = $receipt.status; image = $receipt.image; baseImage = $BaseImage; receipt = $receiptPath; productionChanged = $false } | ConvertTo-Json
} catch {
    $receipt.status = 'FAILED_OR_RECONCILIATION_REQUIRED'
    $receipt.failureType = $_.Exception.GetType().Name
    $receipt | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $receiptPath -Encoding utf8
    throw
}