[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$ConfirmationPhrase,

    [Parameter(Mandatory)]
    [ValidatePattern('^[0-9a-fA-F-]{36}$')]
    [string]$CorrelationId
)

$ErrorActionPreference = 'Stop'
$runbookId = 'RB-BANK-API-VECTOR-ZULU-STABILIZE-001'
$expectedConfirmation = "CONFIRM RUNBOOK EXECUTION: $runbookId"
$context = 'aks-korenet-banks-southafricanorth'
$namespace = 'korenet'
$deployment = 'korenet-api'
$spcName = 'korenet-api-kv'
$spcManifest = Join-Path $PSScriptRoot '..\deploy\k8s\banks-southafricanorth\korenet-api-kv-spc.yaml'
$envPortScript = Join-Path $PSScriptRoot 'port-bank-cluster-api-env.ps1'
$backupRoot = Join-Path ([System.IO.Path]::GetTempPath()) "$runbookId-$CorrelationId"
$deploymentBackup = Join-Path $backupRoot 'deployment.yaml'
$spcBackup = Join-Path $backupRoot 'secretproviderclass.yaml'

function Write-AuditEvent {
    param(
        [Parameter(Mandatory)][string]$EventType,
        [Parameter(Mandatory)][string]$Severity,
        [Parameter(Mandatory)][string]$Status,
        [string]$Detail = ''
    )

    [ordered]@{
        correlationId = $CorrelationId
        causationId = $runbookId
        timestampUtc = [DateTime]::UtcNow.ToString('o')
        eventType = $EventType
        severity = $Severity
        source = 'repair-bank-api-vector-zulu.ps1'
        status = $Status
        detail = $Detail
    } | ConvertTo-Json -Compress | Write-Output
}

function Invoke-Kubectl {
    param([Parameter(ValueFromRemainingArguments)][string[]]$Arguments)

    & kubectl --context $context @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "kubectl failed with exit code ${LASTEXITCODE}: $($Arguments -join ' ')"
    }
}

if ($ConfirmationPhrase -cne $expectedConfirmation) {
    Write-AuditEvent -EventType 'RUNBOOK_EXECUTION_REJECTED' -Severity 'HIGH' -Status 'REJECTED' `
        -Detail 'Confirmation phrase did not match.'
    throw "Confirmation required: $expectedConfirmation"
}

New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null

try {
    Write-AuditEvent -EventType 'BANK_API_VECTOR_ZULU_REPAIR_STARTED' -Severity 'MEDIUM' -Status 'STARTED'

    Invoke-Kubectl get deployment $deployment -n $namespace -o yaml |
        Set-Content -Path $deploymentBackup -Encoding utf8
    Invoke-Kubectl get secretproviderclass $spcName -n $namespace -o yaml |
        Set-Content -Path $spcBackup -Encoding utf8

    Invoke-Kubectl apply --dry-run=server -f $spcManifest --request-timeout=90s
    Invoke-Kubectl apply -f $spcManifest --request-timeout=90s

    # Remount the existing CSI volume so the newly mapped secret object is synchronized.
    Invoke-Kubectl rollout restart deployment/$deployment -n $namespace
    Invoke-Kubectl wait --for=create secret/korenet-api-vector-zulu-credentials `
        -n $namespace --timeout=180s

    $secretJson = & kubectl --context $context get secret korenet-api-vector-zulu-credentials `
        -n $namespace -o json --request-timeout=60s
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not read synchronized Vector Zulu Kubernetes secret metadata.'
    }
    $secretKeys = ($secretJson | ConvertFrom-Json -AsHashtable)['data'].Keys
    $requiredKeys = @('VECTOR_ZULU_JWT_SECRET', 'VECTOR_ZULU_LICK_KEY', 'AGENT_AUTH_KEY')
    $missingKeys = @($requiredKeys | Where-Object { $_ -notin $secretKeys })
    if ($missingKeys.Count) {
        throw "Vector Zulu secret is missing required keys: $($missingKeys -join ', ')"
    }

    & $envPortScript -BankContext $context -Namespace $namespace -Deployment $deployment -Confirm:$false
    if ($LASTEXITCODE -ne 0) {
        throw "Environment port failed with exit code $LASTEXITCODE."
    }

    Invoke-Kubectl rollout status deployment/$deployment -n $namespace --timeout=600s

    $readyPod = & kubectl --context $context get pods -n $namespace `
        -l app=korenet-api -o jsonpath='{range .items[?(@.status.containerStatuses[0].ready==true)]}{.metadata.name}{"\n"}{end}' `
        --request-timeout=60s | Select-Object -First 1
    if (-not $readyPod) {
        throw 'Rollout completed without a Ready korenet-api pod.'
    }

    $healthCode = & kubectl --context $context exec $readyPod -n $namespace -- `
        sh -c "curl -s -o /dev/null -w '%{http_code}' -m 10 localhost:8080/health"
    if ($LASTEXITCODE -ne 0 -or $healthCode -ne '200') {
        throw "Health verification failed with HTTP $healthCode."
    }

    Write-AuditEvent -EventType 'BANK_API_VECTOR_ZULU_REPAIR_COMPLETED' -Severity 'LOW' -Status 'SUCCEEDED' `
        -Detail "Ready pod $readyPod returned HTTP 200."
}
catch {
    Write-AuditEvent -EventType 'BANK_API_VECTOR_ZULU_REPAIR_FAILED' -Severity 'HIGH' -Status 'FAILED' `
        -Detail $_.Exception.Message

    if (Test-Path $spcBackup) {
        & kubectl --context $context apply -f $spcBackup --request-timeout=90s | Out-Null
    }
    if (Test-Path $deploymentBackup) {
        & kubectl --context $context apply -f $deploymentBackup --request-timeout=120s | Out-Null
    }
    throw
}
