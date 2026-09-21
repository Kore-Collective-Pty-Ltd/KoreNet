<#
.SYNOPSIS
    Mint an approval envelope for RB-GLOBALPIPELINES-ROLLOUT-001.

.DESCRIPTION
    Wraps Scripts/mint-golive-arm-approval.ps1 so the parameters that get SIGNED
    are the same object that gets EXECUTED. The executor rejects the envelope if
    parametersSha256 does not match the parameters it receives, so any drift
    between minting and execution is a wasted 240s envelope.

    Defaults are the verified values from build run 34004709445 (source
    28ce5c02c6762d64424bc3f07e2be0b24a09c405), which is the first build that
    contains the run()-loop persistence fix.

    DRY RUN by default. Pass -Execute to mint an envelope that actually rolls out.

.EXAMPLE
    pwsh -File Scripts/New-GlobalPipelinesRolloutApproval.ps1
    pwsh -File Scripts/New-GlobalPipelinesRolloutApproval.ps1 -Execute
#>
[CmdletBinding()]
param(
    [string] $Image = 'korenetsacr.azurecr.io/korenet/globalpipelines@sha256:bee6380c3634a9823329257b9116b5051862aef0b40aec3da9c683e0e69658f8',
    # Hash of the manifest AS STAGED INTO THE EXECUTOR IMAGE, not as on main: the
    # build stager rewrites the image line to GLOBALPIPELINES_IMAGE_PLACEHOLDER.
    # Read it from the running pod:
    #   kubectl -n korenet-copilot exec <pod> -- sha256sum /app/deploy/k8s/globalpipelines/deployment.yaml
    [string] $ManifestSha256 = 'b6f3839980569826eb7a3b4582bb61c290846aa2b47a7b7725d1f6a190f08528',
    [string] $SigningKeyName = 'rb-approval-bryan-maiden',
    [string] $VaultName      = 'koreconfigsa',
    [string] $AuthorityId    = 'bryan-maiden',
    [switch] $Execute
)

$ErrorActionPreference = 'Stop'

$runbookId = 'RB-GLOBALPIPELINES-ROLLOUT-001'

if ($Image -notmatch '^korenetsacr\.azurecr\.io/korenet/globalpipelines@sha256:[a-f0-9]{64}$') {
    throw "Image must be an immutable ACR digest reference, got: $Image"
}
if ($ManifestSha256 -notmatch '^[a-f0-9]{64}$') {
    throw "ManifestSha256 must be 64 lowercase hex characters, got: $ManifestSha256"
}

# Ordered so the emitted JSON reads predictably; the mint script canonicalises
# by sorted key regardless.
$parameters = [ordered]@{
    executionIntentObject = [ordered]@{
        runbookId          = $runbookId
        requestedAction    = 'ROLL_OUT_GLOBALPIPELINES_SHADOW_SERVICE'
        movesMoney         = $false
        financialExecution = $false
        verificationOnly   = $false
    }
    image          = $Image
    manifestSha256 = $ManifestSha256
}
if ($Execute) { $parameters['execute'] = $true }

$parametersJson = $parameters | ConvertTo-Json -Depth 10 -Compress

$mint = Join-Path $PSScriptRoot 'mint-golive-arm-approval.ps1'
if (-not (Test-Path $mint)) { throw "Mint script not found: $mint" }

Write-Host ''
Write-Host "runbookId : $runbookId"
Write-Host ("mode      : " + $(if ($Execute) { 'EXECUTE (rolls out)' } else { 'DRY RUN' }))
Write-Host "image     : $Image"
Write-Host "manifest  : $ManifestSha256"
Write-Host ''
Write-Host '--- parameters (pass these verbatim to runbooks_execute) ---'
Write-Host $parametersJson
Write-Host ''
Write-Host '--- approval envelope ---'

& $mint `
    -SigningKeyName $SigningKeyName `
    -VaultName      $VaultName `
    -RunbookId      $runbookId `
    -AuthorityId    $AuthorityId `
    -ParametersJson $parametersJson

Write-Host ''
Write-Host "confirmation phrase: CONFIRM RUNBOOK EXECUTION: $runbookId"
Write-Host 'Envelope lifetime is 240s - hand it over promptly.'
