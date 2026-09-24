<#
.SYNOPSIS
    Verify the KoreNet Universal Communication Fabric V777.

.DESCRIPTION
    Read-only verification of the V777 fabric. NEVER mutates any resource.

      -Mode Spec  (default) : validates config/fleet/communication-fabric.v777.yaml
                              against the V777 invariants via
                              Scripts/v777/validate_fabric_spec.py (no-silos,
                              redundancy, no-orphans, QoS, governance gate).
      -Mode Live            : additionally performs READ-ONLY checks against the
                              live cluster + eventing surfaces (az / kubectl get).
                              Missing tooling degrades to a warning, never a hard
                              failure of the spec verdict.
      -Mode All             : Spec then Live.

    Exit code 0 = all checked invariants pass; non-zero = at least one failure.
    Safe to run in CI and on-call. Emits structured, correlation-tagged lines.

.EXAMPLE
    pwsh Scripts/v777/verify-fabric.ps1 -Mode Spec

.EXAMPLE
    pwsh Scripts/v777/verify-fabric.ps1 -Mode Live
#>
[CmdletBinding()]
param(
    [ValidateSet('Spec', 'Live', 'All')]
    [string]$Mode = 'Spec',

    [string]$CorrelationId = [guid]::NewGuid().ToString()
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# --- Resolve repo root (Scripts/v777 -> ../../) --------------------------------
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..' '..')).Path
$SpecPath = Join-Path $RepoRoot 'config/fleet/communication-fabric.v777.yaml'
$Validator = Join-Path $PSScriptRoot 'validate_fabric_spec.py'

$script:Failures = 0

function Write-Line {
    param([string]$Level, [string]$Message)
    $ts = (Get-Date).ToUniversalTime().ToString('o')
    Write-Host ("{0} [{1}] cid={2} {3}" -f $ts, $Level, $CorrelationId, $Message)
}

function Resolve-Python {
    foreach ($candidate in @('python', 'python3', 'py')) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
    }
    return $null
}

function Invoke-SpecCheck {
    Write-Line 'INFO' "Spec check: $SpecPath"
    if (-not (Test-Path $SpecPath)) {
        Write-Line 'FAIL' "spec file not found: $SpecPath"
        $script:Failures++
        return
    }
    $py = Resolve-Python
    if (-not $py) {
        Write-Line 'FAIL' 'python not found on PATH; cannot run spec validation'
        $script:Failures++
        return
    }
    & $py $Validator --spec $SpecPath
    if ($LASTEXITCODE -ne 0) {
        Write-Line 'FAIL' "spec validation failed (exit $LASTEXITCODE)"
        $script:Failures++
    }
    else {
        Write-Line 'PASS' 'spec invariants satisfied'
    }
}

function Test-Tool {
    param([string]$Name)
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Invoke-LiveCheck {
    Write-Line 'INFO' 'Live check: read-only cluster + eventing verification'

    # --- Service Bus topics (secondary tier) ----------------------------------
    if (Test-Tool 'az') {
        $topics = @(
            'korenet-payment-errors', 'korenet-settlement-errors',
            'korenet-compliance-errors', 'korenet-infrastructure-errors',
            'korenet-vault-errors', 'korenet-graph-events',
            'korenet-github-events', 'sentinel-events'
        )
        try {
            $existing = az servicebus topic list `
                --namespace-name 'korenet-servicebus' `
                --resource-group 'korenetprod' `
                --query '[].name' -o tsv 2>$null
            if ($LASTEXITCODE -eq 0 -and $existing) {
                $set = @($existing -split "\r?\n")
                foreach ($t in $topics) {
                    if ($set -contains $t) {
                        Write-Line 'PASS' "service bus topic present: $t"
                    }
                    else {
                        Write-Line 'FAIL' "service bus topic MISSING: $t"
                        $script:Failures++
                    }
                }
            }
            else {
                Write-Line 'WARN' 'could not list Service Bus topics (auth/permission); skipping'
            }
        }
        catch {
            Write-Line 'WARN' "Service Bus check skipped: $($_.Exception.Message)"
        }
    }
    else {
        Write-Line 'WARN' 'az CLI not available; skipping eventing checks'
    }

    # --- Teams<->topic bridge deployment (read-only) ---------------------------
    if (Test-Tool 'kubectl') {
        try {
            $bridge = kubectl get deploy teams-integration-bridge -n default `
                -o jsonpath='{.status.readyReplicas}' 2>$null
            if ($LASTEXITCODE -eq 0 -and [int]($bridge | ForEach-Object { $_ }) -ge 1) {
                Write-Line 'PASS' "teams-integration-bridge ready replicas: $bridge"
            }
            else {
                Write-Line 'WARN' 'teams-integration-bridge not ready or not deployed (deploy via deploy-fabric.ps1)'
            }
        }
        catch {
            Write-Line 'WARN' "bridge check skipped: $($_.Exception.Message)"
        }
    }
    else {
        Write-Line 'WARN' 'kubectl not available; skipping cluster checks'
    }
}

# --- Main ----------------------------------------------------------------------
Write-Line 'INFO' "V777 verify starting (mode=$Mode)"
switch ($Mode) {
    'Spec' { Invoke-SpecCheck }
    'Live' { Invoke-SpecCheck; Invoke-LiveCheck }
    'All' { Invoke-SpecCheck; Invoke-LiveCheck }
}

if ($script:Failures -gt 0) {
    Write-Line 'FAIL' "V777 verify FAILED with $($script:Failures) failure(s)"
    exit 1
}
Write-Line 'PASS' 'V777 verify PASSED'
exit 0
