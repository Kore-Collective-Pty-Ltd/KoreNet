param(
    [Parameter(Mandatory = $true)][string]$CandidateImage,
    [Parameter(Mandatory = $true)][string]$OutputDirectory,
    [string]$EvidenceFile
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent
$executor = Join-Path $repo 'Tools\runbook-executor'

function Read-KubernetesJson {
    param([string[]]$Arguments)
    $result = & kubectl @Arguments --request-timeout=20s -o json
    if ($LASTEXITCODE -ne 0) { throw 'Read-only Kubernetes evidence retrieval failed.' }
    return (($result -join "`n") | ConvertFrom-Json -ErrorAction Stop)
}

$deployment = Read-KubernetesJson -Arguments @('get', 'deployment', 'mcp-runbook-executor', '-n', 'korenet-copilot')
$selector = ($deployment.spec.selector.matchLabels.PSObject.Properties |
    ForEach-Object { $_.Name + '=' + $_.Value }) -join ','
if ([string]::IsNullOrWhiteSpace($selector)) { throw 'Executor ownership selector is missing.' }
$containers = @($deployment.spec.template.spec.containers |
    Where-Object name -EQ 'mcp-runbook-executor')
if ($containers.Count -ne 1) { throw 'Executor container is missing or ambiguous.' }
$sets = Read-KubernetesJson -Arguments @('get', 'replicasets', '-n', 'korenet-copilot', '-l', $selector)
$pods = Read-KubernetesJson -Arguments @('get', 'pods', '-n', 'korenet-copilot', '-l', $selector)
$endpoints = Read-KubernetesJson -Arguments @('get', 'endpointslices', '-n', 'korenet-copilot',
    '-l', 'kubernetes.io/service-name=mcp-runbook-executor')
$evidence = @{}
if ($EvidenceFile) {
    $evidence = Get-Content -LiteralPath $EvidenceFile -Raw | ConvertFrom-Json -ErrorAction Stop
}

# Only retain identity/health fields. Do not persist environment values or secrets.
$safeDeployment = @{
    metadata = @{
        namespace = $deployment.metadata.namespace; name = $deployment.metadata.name
        uid = $deployment.metadata.uid; generation = $deployment.metadata.generation
    }
    spec = @{
        replicas = $deployment.spec.replicas
        template = @{ spec = @{ containers = @(@{ name = 'mcp-runbook-executor'; image = $containers[0].image }) } }
    }
    status = @{
        observedGeneration = $deployment.status.observedGeneration
        readyReplicas = $deployment.status.readyReplicas
        updatedReplicas = $deployment.status.updatedReplicas
        availableReplicas = $deployment.status.availableReplicas
    }
}
$safeSets = @($sets.items | ForEach-Object {
    @{ metadata = @{ uid = $_.metadata.uid; ownerReferences = $_.metadata.ownerReferences } }
})
$safePods = @($pods.items | ForEach-Object {
    @{
        metadata = @{
            uid = $_.metadata.uid; deletionTimestamp = $_.metadata.deletionTimestamp
            ownerReferences = $_.metadata.ownerReferences
        }
        spec = @{ containers = @($_.spec.containers | Select-Object name, image) }
        status = @{
            conditions = @($_.status.conditions | Select-Object type, status)
            containerStatuses = @($_.status.containerStatuses | Select-Object name, ready, imageID)
        }
    }
})
$safeEndpoints = @($endpoints.items | ForEach-Object {
    @{
        metadata = @{ namespace = $_.metadata.namespace; labels = $_.metadata.labels }
        endpoints = @($_.endpoints | ForEach-Object {
            @{ conditions = @{ ready = $_.conditions.ready }; targetRef = $_.targetRef }
        })
    }
})
$document = @{
    baselineImage = $containers[0].image; candidateImage = $CandidateImage
    deployment = $safeDeployment; replicaSets = $safeSets; pods = $safePods
    endpointSlices = $safeEndpoints; evidence = $evidence
}
$directory = New-Item -ItemType Directory -Path $OutputDirectory -Force
$suffix = [Guid]::NewGuid().ToString()
$inputPath = Join-Path $directory.FullName "executor-preflight-input-$suffix.json"
$requestPath = Join-Path $directory.FullName "executor-rollout-request-$suffix.json"
$document | ConvertTo-Json -Depth 30 |
    Set-Content -LiteralPath $inputPath -Encoding utf8NoBOM -NoNewline

Push-Location $executor
try {
    & node .\node_modules\ts-node\dist\bin.js .\src\prepareExecutorRollout.ts $inputPath $requestPath
    $resultCode = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($resultCode -eq 2) {
    throw "Preflight is blocked. Review $requestPath; do not sign a BLOCKED_NOT_SIGNABLE request."
}
if ($resultCode -ne 0) { throw 'Release preparation failed; nothing was signed or submitted.' }
Write-Output "Prepared request: $requestPath. Operator review and signature still required. No deployment was executed."
