#requires -Version 7
[CmdletBinding()]
param([switch]$Sign)

$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
$parametersPath = Join-Path $repo 'Receipts/health/20261022-eib-enabled-executor-c376e473.parameters.json'
$runbookId = 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03'
$correlationId = 'c376e473-68d6-41f2-8442-8fd57bc6ad32'
$expectedHash = 'd7709d4b621d0d3bf72b88bc867ffc7021b17711b23d64303908b05edeae929c'
$expectedBaseline = 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:c302f356d786651c6bce939e42a873f86a25ac4982b0c8cc6aa78406fda87448'
$expectedUid = 'c2705960-18cc-400a-bf96-2c920b5c08dc'
$target = 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:1c7f4764d72df42721a530a833afb72d39d63bd41d687ede0e5dd8ec818be13a'
$validate = @'
const fs=require('node:fs'),crypto=require('node:crypto');
const parameters=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
function stable(value){return Array.isArray(value)?value.map(stable):value&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(key=>[key,stable(value[key])])):value;}
process.stdout.write(crypto.createHash('sha256').update(JSON.stringify(stable(parameters))).digest('hex'));
'@
$actualHash = ($validate | node - $parametersPath | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $actualHash -cne $expectedHash) {
    throw 'EIB rollout parameters changed; signing is blocked until the request is reviewed again.'
}
$parametersJson = Get-Content -Raw -LiteralPath $parametersPath
if (-not $Sign) {
    [ordered]@{ status='VALIDATED_NOT_SIGNED'; runbookId=$runbookId;
        correlationId=$correlationId; parametersSha256=$actualHash; image=$target;
        submitted=$false; executed=$false } | ConvertTo-Json -Compress
    return
}

$raw = kubectl --context akskoreneet --request-timeout=20s -n korenet-copilot get deployment mcp-runbook-executor -o json
if ($LASTEXITCODE -ne 0) { throw 'Current executor baseline could not be read; nothing was signed.' }
$deployment = $raw | ConvertFrom-Json
$container = @($deployment.spec.template.spec.containers | Where-Object name -eq 'mcp-runbook-executor')
$desired = $deployment.spec.replicas
if ($deployment.metadata.uid -cne $expectedUid -or $container.Count -ne 1 -or
    $container[0].image -cne $expectedBaseline -or $desired -lt 1 -or
    $deployment.status.observedGeneration -ne $deployment.metadata.generation -or
    $deployment.status.readyReplicas -ne $desired -or
    $deployment.status.updatedReplicas -ne $desired -or
    $deployment.status.availableReplicas -ne $desired) {
    throw 'Executor baseline changed or is not fully healthy; nothing was signed. Reconcile before continuing.'
}

$parts = @(& (Join-Path $PSScriptRoot 'mint-golive-arm-approval.ps1') `
    -SigningKeyName 'rb-approval-bryan-maiden' -RunbookId $runbookId `
    -CorrelationId $correlationId -ParametersJson $parametersJson -LifetimeSeconds 300)
if ($parts.Count -ne 2) { throw 'Unexpected signer output; no request was submitted. Preserve signer output for review.' }
$rawEnvelope = [string]$parts[0]
$document = [System.Text.Json.JsonDocument]::Parse($rawEnvelope)
try {
    $envelope = $document.RootElement
    $expires = $envelope.GetProperty('expiresAt').GetString()
    if ($envelope.GetProperty('runbookId').GetString() -cne $runbookId -or
        $envelope.GetProperty('correlationId').GetString() -cne $correlationId -or
        $envelope.GetProperty('parametersSha256').GetString() -cne $expectedHash -or
        [DateTimeOffset]::Parse($expires) -le [DateTimeOffset]::UtcNow) {
        throw 'Signer binding or lifetime mismatch; no request was submitted.'
    }
    $path = Join-Path ([IO.Path]::GetTempPath()) ('eib-executor-c376e473-approval-'+[guid]::NewGuid().ToString('N')+'.json')
    [IO.File]::WriteAllText($path, $rawEnvelope, [Text.UTF8Encoding]::new($false))
    [ordered]@{ status='SIGNED_NOT_SUBMITTED'; approvalPath=$path; expiresAt=$expires;
        correlationId=$correlationId; parametersSha256=$expectedHash;
        submitted=$false; executed=$false } | ConvertTo-Json -Compress
} finally { $document.Dispose() }