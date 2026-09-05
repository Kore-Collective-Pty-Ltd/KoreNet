<#
.SYNOPSIS
    Mints an RS256 approval envelope for RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001.

.DESCRIPTION
    Advancing the korenet-umbrella ArgoCD pin is the only way a merged chart change
    reaches the cluster - the ApplicationSet pins targetRevision to a commit SHA, so
    merging to main alone deploys nothing.

    targetRevision, rollbackRevision and the unavailable-deployment baseline are all
    derived live, because parametersSha256 binds the envelope to the exact parameter
    bytes and main moves frequently enough for a hand-copied SHA to go stale.

.PARAMETER Execute
    Mints for the live release. Omit for a dry run (the runbook is dryRunByDefault).
    Each mode needs its own envelope - the nonce is single-use and changing execute
    changes the hash.

.EXAMPLE
    pwsh -File Scripts/New-ArgoUmbrellaReleaseEnvelope.ps1
    pwsh -File Scripts/New-ArgoUmbrellaReleaseEnvelope.ps1 -Execute
#>
param(
    [switch]$Execute,
    [string]$SigningKeyName = 'rb-approval-bryan-maiden'
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$runbookId = 'RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001'

$rollbackRevision = (kubectl --context akskoreneet -n argocd get applicationset `
        korenet-umbrella-multicluster `
        -o jsonpath='{.spec.template.spec.source.targetRevision}').Trim()

git fetch origin main --quiet
$targetRevision = (git rev-parse origin/main).Trim()

if ($targetRevision -notmatch '^[a-f0-9]{40}$') {
    throw "targetRevision is not a lowercase 40-character sha: $targetRevision"
}
if ($rollbackRevision -notmatch '^[a-f0-9]{40}$') {
    throw "live ApplicationSet revision is not a sha: $rollbackRevision"
}
if ($targetRevision -eq $rollbackRevision) {
    throw 'targetRevision equals the live pin - nothing to release.'
}

$deploys = kubectl --context akskoreneet -n korenet get deploy -o json | ConvertFrom-Json
$baseline = @(
    $deploys.items |
        Where-Object { $_.spec.replicas -and (([int]$_.status.availableReplicas) -lt [int]$_.spec.replicas) } |
        ForEach-Object { $_.metadata.name } |
        Sort-Object -Unique
)

$parameters = [ordered]@{
    executionIntentObject             = [ordered]@{
        requestedAction = 'RELEASE_KORENET_UMBRELLA_IMMUTABLE_SHA'
        runbookId       = $runbookId
    }
    preExistingUnavailableDeployments = $baseline
    rollbackRevision                  = $rollbackRevision
    targetRevision                    = $targetRevision
}
if ($Execute) { $parameters['execute'] = $true }

# Keys must be sorted - parametersSha256 binds the exact canonical bytes.
$sorted = [ordered]@{}
foreach ($key in ($parameters.Keys | Sort-Object)) { $sorted[$key] = $parameters[$key] }
$parametersJson = $sorted | ConvertTo-Json -Depth 6 -Compress

Write-Host "runbookId        : $runbookId"
Write-Host "targetRevision   : $targetRevision"
Write-Host "rollbackRevision : $rollbackRevision"
Write-Host "baseline         : $($baseline -join ', ')"
Write-Host "execute          : $([bool]$Execute)"
Write-Host ''
Write-Host 'parametersJson:'
Write-Host $parametersJson
Write-Host ''

& pwsh -File (Join-Path $PSScriptRoot 'mint-golive-arm-approval.ps1') `
    -SigningKeyName $SigningKeyName `
    -RunbookId $runbookId `
    -ParametersJson $parametersJson
