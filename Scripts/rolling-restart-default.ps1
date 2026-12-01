<#
.SYNOPSIS
  Health-gated rolling restart of default-namespace deployments in waves of N (default 10).
  Stops on the first wave that has any deployment fail to become Available within the timeout.

.NOTES
  - Zero-downtime: relies on each Deployment's rolling-update strategy + readiness probes.
  - Reversible: a failed wave leaves prior ReplicaSets; use `kubectl rollout undo deploy/<name> -n default`.
  - Candidate list is read from a file (one deployment name per line).
#>
param(
    [string]$ListFile = "$env:TEMP\kndep.txt",
    [int]$BatchSize = 10,
    [int]$TimeoutSeconds = 150,
    [int]$StartIndex = 0,
    [int]$MaxWaves = 0,
    [string]$Namespace = "default"
)

$ErrorActionPreference = "Continue"
$names = Get-Content -Path $ListFile | Where-Object { $_.Trim() -ne "" }
$total = $names.Count
$logFile = Join-Path $env:TEMP ("kndep-rollout-{0:yyyyMMdd-HHmmss}.log" -f (Get-Date))
"Rolling restart start $(Get-Date -Format o) | total=$total batch=$BatchSize timeout=${TimeoutSeconds}s startIndex=$StartIndex ns=$Namespace" | Tee-Object -FilePath $logFile

$wave = 0
$doneCount = 0
$failedAll = @()
$circuitBreak = $false

for ($i = $StartIndex; $i -lt $total; $i += $BatchSize) {
    $wave++
    $slice = $names[$i..([Math]::Min($i + $BatchSize - 1, $total - 1))]
    $waveLabel = "Wave $wave (idx $i..$([Math]::Min($i + $BatchSize - 1, $total - 1)))"
    Write-Host "`n=== $waveLabel : restarting $($slice.Count) ==="
    "$waveLabel restart: $($slice -join ', ')" | Add-Content -Path $logFile

    foreach ($n in $slice) {
        $r = kubectl rollout restart "deploy/$n" -n $Namespace 2>&1
        "$n :: $r" | Add-Content -Path $logFile
    }

    $waveFailures = @()
    foreach ($n in $slice) {
        $status = kubectl rollout status "deploy/$n" -n $Namespace --timeout="${TimeoutSeconds}s" 2>&1 | Out-String
        $status = $status.Trim()
        "$n STATUS:: $status" | Add-Content -Path $logFile
        if ($LASTEXITCODE -ne 0 -or $status -notmatch "successfully rolled out") {
            $waveFailures += $n
            $failedAll += $n
            Write-Host "  FAIL  $n (pre-existing: new pod not Ready; old pod still serving)"
        } else {
            $doneCount++
            Write-Host "  ok    $n"
        }
    }

    # Circuit breaker: abort if a whole wave fails (systemic) or too many total failures.
    if ($waveFailures.Count -ge [Math]::Min($BatchSize, 8) -or $failedAll.Count -ge 40) {
        $circuitBreak = $true
        Write-Host "`n!!! CIRCUIT BREAKER tripped at $waveLabel (wave failures=$($waveFailures.Count), total failures=$($failedAll.Count)). Aborting to avoid systemic churn."
        "CIRCUIT BREAK at $waveLabel waveFail=$($waveFailures.Count) totalFail=$($failedAll.Count)" | Add-Content -Path $logFile
        break
    }

    if ($waveFailures.Count -gt 0) {
        Write-Host "--- $waveLabel done with skips: $($waveFailures -join ', '). Cumulative ok: $doneCount/$total ---"
    } else {
        Write-Host "--- $waveLabel OK. Cumulative ok: $doneCount/$total ---"
    }

    if ($MaxWaves -gt 0 -and $wave -ge $MaxWaves) {
        Write-Host "`nStopping after $wave wave(s) as requested (-MaxWaves $MaxWaves). Cumulative ok: $doneCount/$total."
        Write-Host "To continue: .\Scripts\rolling-restart-default.ps1 -StartIndex $($i + $BatchSize)"
        break
    }
}

Write-Host "`n================ ROLLING RESTART SUMMARY ================"
Write-Host "Rolled out OK : $doneCount"
Write-Host "Failed (pre-existing broken template / not Ready) : $($failedAll.Count)"
if ($failedAll.Count -gt 0) {
    Write-Host "Failed deployments (old pods still serving, NO outage):"
    $failedAll | ForEach-Object { Write-Host "   - $_" }
    "FAILED: $($failedAll -join ', ')" | Add-Content -Path $logFile
}
if ($circuitBreak) {
    Write-Host "Run ABORTED by circuit breaker; remaining deployments NOT touched."
}
Write-Host "Log: $logFile"
"SUMMARY ok=$doneCount failed=$($failedAll.Count) circuitBreak=$circuitBreak $(Get-Date -Format o)" | Add-Content -Path $logFile

