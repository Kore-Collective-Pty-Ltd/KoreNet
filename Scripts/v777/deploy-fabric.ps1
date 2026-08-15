<#
.SYNOPSIS
    Gated deployment driver for the KoreNet Universal Communication Fabric V777.

.DESCRIPTION
    FAIL-CLOSED deployment driver. This script never mutates cluster or Azure
    state unless ALL of the following hold:

      1. -WhatIf is NOT set (WhatIf only previews).
      2. The V777 spec passes verification (verify-fabric.ps1 -Mode Spec).
      3. The PNR preflight reports state 'Armed' AND kill-switch NOT armed.
      4. The operator supplies the EXACT confirmation phrase:
             CONFIRM RUNBOOK EXECUTION: <RunbookId>

    If any precondition fails, the script REFUSES, emits a structured
    RUNBOOK_EXECUTION_REJECTED audit line (routed to korenet-infrastructure-errors
    by the caller/CI), and exits non-zero. No silent execution is possible.

    This driver does not itself hold state-change authority; for production it
    hands the verified, confirmed action to the runbook-executor. Direct apply is
    permitted only outside production or with an explicit -IUnderstandDirectApply.

.PARAMETER Component
    Which V777 component to deploy: 'bridge' (Teams<->topic Helm release) or
    'eventing' (Bicep redundancy tiers).

.PARAMETER RunbookId
    Registered runbook id, e.g. RB-V777-BRIDGE-DEPLOY-001.

.PARAMETER ConfirmationPhrase
    Must equal exactly:  CONFIRM RUNBOOK EXECUTION: <RunbookId>

.PARAMETER WhatIf
    Preview only. Runs verification + preflight + prints the plan; mutates nothing.

.EXAMPLE
    pwsh Scripts/v777/deploy-fabric.ps1 -Component bridge -RunbookId RB-V777-BRIDGE-DEPLOY-001 -WhatIf

.EXAMPLE
    pwsh Scripts/v777/deploy-fabric.ps1 -Component eventing -RunbookId RB-V777-EVENTING-PROVISION-001 `
        -ConfirmationPhrase 'CONFIRM RUNBOOK EXECUTION: RB-V777-EVENTING-PROVISION-001' `
        -LogAnalyticsWorkspaceId '/subscriptions/.../workspaces/koreobs'
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('bridge', 'eventing')]
    [string]$Component,

    [Parameter(Mandatory)]
    [string]$RunbookId,

    [string]$ConfirmationPhrase,

    [switch]$WhatIf,

    [switch]$IUnderstandDirectApply,

    [string]$ResourceGroup = 'korenetprod',

    [string]$LogAnalyticsWorkspaceId,

    [string]$PnrPreflightUrl = $env:PNR_PREFLIGHT_URL,

    [string]$CorrelationId = [guid]::NewGuid().ToString()
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..' '..')).Path

function Write-Line {
    param([string]$Level, [string]$Message)
    $ts = (Get-Date).ToUniversalTime().ToString('o')
    Write-Host ("{0} [{1}] cid={2} runbook={3} {4}" -f $ts, $Level, $CorrelationId, $RunbookId, $Message)
}

function Deny {
    param([string]$Reason)
    # Structured RUNBOOK_EXECUTION_REJECTED audit record (fail-closed).
    $evt = [ordered]@{
        eventType     = 'RUNBOOK_EXECUTION_REJECTED'
        correlationId = $CorrelationId
        runbookId     = $RunbookId
        component     = $Component
        severity      = 'HIGH'
        topic         = 'korenet-infrastructure-errors'
        timestampUtc  = (Get-Date).ToUniversalTime().ToString('o')
        reason        = $Reason
    } | ConvertTo-Json -Compress
    Write-Line 'REJECT' $Reason
    Write-Host "AUDIT $evt"
    exit 2
}

# --- Precondition 2: spec verification ----------------------------------------
Write-Line 'INFO' "V777 deploy driver starting (component=$Component, whatif=$($WhatIf.IsPresent))"
$verify = Join-Path $PSScriptRoot 'verify-fabric.ps1'
& pwsh -NoProfile -File $verify -Mode Spec -CorrelationId $CorrelationId
if ($LASTEXITCODE -ne 0) {
    Deny "spec verification failed (verify-fabric.ps1 exit $LASTEXITCODE)"
}

# --- Precondition 3: PNR preflight (fail-closed) ------------------------------
function Test-PnrPreflight {
    if ([string]::IsNullOrWhiteSpace($PnrPreflightUrl)) {
        if ($env:PNR_PREFLIGHT_DISABLED -eq 'true') {
            Write-Line 'WARN' 'PNR preflight explicitly disabled (PNR_PREFLIGHT_DISABLED=true)'
            return $true
        }
        Deny 'PNR_PREFLIGHT_URL unset and PNR_PREFLIGHT_DISABLED != true (fail-closed)'
    }
    try {
        $status = Invoke-RestMethod -Method Get -Uri "$PnrPreflightUrl/api/v1/pnr/go-live/status" -TimeoutSec 15
    }
    catch {
        Deny "PNR preflight unreachable: $($_.Exception.Message)"
    }
    if ($status.state -ne 'Armed') {
        Deny "PNR preflight state is '$($status.state)' (require 'Armed')"
    }
    if ($status.killSwitchArmed -eq $true) {
        Deny 'PNR kill-switch is ARMED (refusing)'
    }
    Write-Line 'PASS' 'PNR preflight: Armed, kill-switch off'
    return $true
}

# --- Build the plan -----------------------------------------------------------
$planLines = @()
switch ($Component) {
    'bridge' {
        $values = Join-Path $RepoRoot 'infra/v777/values.v777.yaml'
        $planLines += "helm upgrade --install teams-integration-bridge <chart> -n default -f $values"
    }
    'eventing' {
        if ([string]::IsNullOrWhiteSpace($LogAnalyticsWorkspaceId)) {
            Deny 'eventing deploy requires -LogAnalyticsWorkspaceId (diagnostics target)'
        }
        $bicep = Join-Path $RepoRoot 'infra/v777/comms-fabric.bicep'
        $planLines += "az deployment group create -g $ResourceGroup -f $bicep -p logAnalyticsWorkspaceId=$LogAnalyticsWorkspaceId"
    }
}
Write-Line 'INFO' 'Planned action:'
$planLines | ForEach-Object { Write-Line 'PLAN' $_ }

# --- WhatIf short-circuit + preflight preview ---------------------------------
if ($WhatIf) {
    Test-PnrPreflight | Out-Null
    if ($Component -eq 'eventing' -and (Get-Command az -ErrorAction SilentlyContinue) -and $LogAnalyticsWorkspaceId) {
        Write-Line 'INFO' 'az what-if preview:'
        az deployment group what-if -g $ResourceGroup `
            -f (Join-Path $RepoRoot 'infra/v777/comms-fabric.bicep') `
            -p logAnalyticsWorkspaceId=$LogAnalyticsWorkspaceId 2>&1 | ForEach-Object { Write-Line 'WHATIF' $_ }
    }
    Write-Line 'INFO' 'WhatIf complete — no mutation performed.'
    exit 0
}

# --- Precondition 4: exact confirmation phrase --------------------------------
$expected = "CONFIRM RUNBOOK EXECUTION: $RunbookId"
if ($ConfirmationPhrase -cne $expected) {
    Deny "confirmation phrase mismatch (expected exactly: '$expected')"
}
Write-Line 'PASS' 'confirmation phrase matched'

# --- PNR preflight (enforced on real apply) -----------------------------------
Test-PnrPreflight | Out-Null

# --- Direct-apply guard -------------------------------------------------------
$isProd = ($env:KORENET_PRODUCTION -eq 'true') -or ($env:ASPNETCORE_ENVIRONMENT -eq 'production')
if ($isProd -and -not $IUnderstandDirectApply) {
    Write-Line 'INFO' 'Production: handing verified+confirmed action to runbook-executor (no direct apply).'
    Write-Line 'INFO' "Invoke runbooks_execute(runbookId='$RunbookId', confirmationPhrase='<phrase>', correlationId='$CorrelationId')."
    Write-Line 'PASS' 'V777 deploy authorised for runbook-executor. Driver did not mutate directly.'
    exit 0
}

# --- Direct apply (non-prod, or explicit override) ----------------------------
Write-Line 'WARN' 'Performing DIRECT apply (non-production or explicit override).'
try {
    switch ($Component) {
        'eventing' {
            az deployment group create -g $ResourceGroup `
                -f (Join-Path $RepoRoot 'infra/v777/comms-fabric.bicep') `
                -p logAnalyticsWorkspaceId=$LogAnalyticsWorkspaceId
            if ($LASTEXITCODE -ne 0) { throw "az deployment failed (exit $LASTEXITCODE)" }
        }
        'bridge' {
            throw 'bridge chart path must be supplied by the operator; direct helm apply not auto-run.'
        }
    }
}
catch {
    Deny "apply failed: $($_.Exception.Message)"
}
Write-Line 'PASS' 'V777 deploy applied successfully.'
exit 0
