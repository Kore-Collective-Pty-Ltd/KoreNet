#requires -Version 7
[CmdletBinding()]
param([switch] $Sign)

$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$receiptPath = Join-Path $repo 'Receipts/health/20261025-pcf-preservation-executor-rebase-55355a74.json'
$receipt = Get-Content -LiteralPath $receiptPath -Raw | ConvertFrom-Json -AsHashtable -DateKind String
$request = $receipt.preparedRollout
$runbookId = 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03'
$expectedTarget = 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:7075ecf2dc31f7d5ba48892706a04abb19dc015aebcf856f5b02c44f690e9db0'
$expectedBase = 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:06d38e6372cf01a6e0c54b9bc55cbb488cde9baf1916f92eeb22abbc2be26efe'
$expectedUid = 'c2705960-18cc-400a-bf96-2c920b5c08dc'
$expectedHash = '4871db74bbc684dfd49ff79d77ebdd65b6f372c8620e9c84277d59d0fb3d2c38'
if ($request.runbookId -ne $runbookId -or $request.parameters.image -ne $expectedTarget -or $receipt.baseline.image -ne $expectedBase -or $receipt.baseline.uid -ne $expectedUid) {
    throw 'PCF preservation request differs from the reviewed target or baseline.'
}
if ($request.parameters.namespace -ne 'korenet-copilot' -or $request.parameters.deployment -ne 'mcp-runbook-executor' -or $request.parameters.container -ne 'mcp-runbook-executor' -or $request.parameters.dryRun -ne $false) {
    throw 'PCF preservation request changes the fixed executor target.'
}
$parametersJson = $request.parameters | ConvertTo-Json -Depth 15 -Compress
$env:PCF_PRESERVATION_APPROVAL_PARAMETERS = $parametersJson
try {
    $actualHash = node -e 'const crypto=require("node:crypto");function canonical(value){if(Array.isArray(value))return "["+value.map(canonical).join(",")+"]";if(value&&typeof value==="object")return "{"+Object.keys(value).sort().map(key=>JSON.stringify(key)+":"+canonical(value[key])).join(",")+"}";return JSON.stringify(value);}process.stdout.write(crypto.createHash("sha256").update(canonical(JSON.parse(process.env.PCF_PRESERVATION_APPROVAL_PARAMETERS))).digest("hex"));'
    if ($LASTEXITCODE -ne 0 -or $actualHash.Trim() -ne $expectedHash) { throw 'Canonical PCF preservation parameter hash mismatch.' }
} finally {
    [Environment]::SetEnvironmentVariable('PCF_PRESERVATION_APPROVAL_PARAMETERS', $null, 'Process')
}
$raw = kubectl --context akskoreneet -n korenet-copilot get deployment mcp-runbook-executor --request-timeout=25s -o json
if ($LASTEXITCODE -ne 0) { throw 'Cannot verify current executor baseline.' }
$deployment = $raw | ConvertFrom-Json
$container = @($deployment.spec.template.spec.containers | Where-Object name -eq 'mcp-runbook-executor')
if ($container.Count -ne 1 -or $container[0].image -ne $expectedBase -or $deployment.metadata.uid -ne $expectedUid -or $deployment.metadata.generation -ne 1429) {
    throw 'Executor image, UID or generation changed; rebase and review before signing.'
}
if ($deployment.metadata.generation -ne $deployment.status.observedGeneration -or $deployment.spec.replicas -ne 6 -or $deployment.status.replicas -ne 6 -or $deployment.status.readyReplicas -ne 6 -or $deployment.status.updatedReplicas -ne 6 -or $deployment.status.availableReplicas -ne 6) {
    throw 'Executor is not fully converged at the reviewed six-replica baseline.'
}
$volume = @($deployment.spec.template.spec.volumes | Where-Object name -eq 'sovereign-evidence')
if ($volume.Count -ne 1 -or $volume[0].persistentVolumeClaim.claimName -ne 'runbook-executor-evidence') {
    throw 'Executor evidence-volume baseline changed.'
}
if (-not $Sign) {
    [ordered]@{ status = 'VALIDATED_NOT_SIGNED'; runbookId = $runbookId; correlationId = $receipt.correlationId; image = $expectedTarget; parametersSha256 = $expectedHash; productionModified = $false; operatorOnlySigningMode = $true } | ConvertTo-Json
    return
}
$rawPath = Join-Path $env:TEMP ('pcf-preservation-executor-approval-' + [guid]::NewGuid().ToString('N') + '.raw.txt')
& (Join-Path $PSScriptRoot 'mint-golive-arm-approval.ps1') -SigningKeyName 'rb-approval-bryan-maiden' -VaultName 'koreconfigsa' -RunbookId $runbookId -AuthorityId 'bryan-maiden' -ParametersJson $parametersJson -CorrelationId ([guid]$receipt.correlationId) -LifetimeSeconds 240 *> $rawPath
if ($LASTEXITCODE -ne 0) { throw ('Operator minter failed; inspect locally: ' + $rawPath) }
$text = Get-Content -LiteralPath $rawPath -Raw
$envelope = [regex]::Match($text, '(?s)\{\s*"version"\s*:\s*1,.*?"signature"\s*:\s*"[^"]+"\s*\}')
if (-not $envelope.Success -or -not [regex]::IsMatch($envelope.Value, '"parametersSha256"\s*:\s*"' + $expectedHash + '"')) {
    throw ('No matching signed approval returned; inspect locally: ' + $rawPath)
}
$envelopePath = [IO.Path]::ChangeExtension($rawPath, 'json')
$envelope.Value | Set-Content -LiteralPath $envelopePath -Encoding utf8
[ordered]@{ status = 'SIGNED_NOT_EXECUTED'; runbookId = $runbookId; correlationId = $receipt.correlationId; approvalEnvelopePath = $envelopePath; parametersSha256 = $expectedHash; productionModified = $false } | ConvertTo-Json