#!/usr/bin/env pwsh
# ============================================================
# Parallel ACR Build & Push — KoreNet 14 failing images
# Args: -Parallelism (default 30 = all at once), -DryRun
# ============================================================
param(
    [int]$Parallelism = 30,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ACR         = 'korenetsacr'
$REGISTRY    = 'korenetsacr.azurecr.io'
$REPO_ROOT   = $PSScriptRoot | Split-Path -Parent
# ── Image → Build Context Map ────────────────────────────────
# Context = '.' means repo root (multi-project .NET COPY pattern)
# File    = path to Dockerfile relative to repo root
$images = @(
    @{ Image = 'azureaifoundry:7.7.7';                 Context = '.'; File = 'AzureAIFoundry.Module/Dockerfile' },
    @{ Image = 'credit-reconciler:7.7.7';              Context = 'KoreVault.CreditReconciliation'; File = $null },
    @{ Image = 'credit-settlement:7.7.7';              Context = '.'; File = 'KoreSettlement.Module/Dockerfile' },
    @{ Image = 'kma:7.7.7';                            Context = '.'; File = 'KMA.Module/Dockerfile' },
    @{ Image = 'korebridge:10.7.7';                    Context = '.'; File = 'KoreBridge.Module/Dockerfile' },
    @{ Image = 'korecard:7.7.7';                       Context = '.'; File = 'KoreCard.Module/Dockerfile' },
    @{ Image = 'korenation:7.7.7';                     Context = '.'; File = 'KoreNation.Module/Dockerfile' },
    @{ Image = 'korenet-api:7.7.15';                   Context = '.'; File = 'KoreNet.API/Dockerfile' },
    @{ Image = 'korenet/payment-reconciliation:7.7.7'; Context = '.'; File = 'PaymentReconciliation.Module/Dockerfile' },
    @{ Image = 'koreoracle:7.7.7';                     Context = '.'; File = 'charts/koreoracle-module/Dockerfile' },
    @{ Image = 'koreswiftnet:7.7.7';                   Context = '.'; File = 'KoreSwiftNet.Module/Dockerfile' },
    @{ Image = 'ledger-monitor:7.7.9';                 Context = '.'; File = 'Sentinel.LedgerFinality/Dockerfile' },
    @{ Image = 'lick-autofix:7.7.7';                   Context = 'Infrastructure/docker/lick-autofix'; File = $null },
    @{ Image = 'omniview:7.7.7';                       Context = 'OmniView'; File = 'OmniView/OmniView.KrptListener/Dockerfile' }
)

# ── Workloads to restart after push ──────────────────────────
$deployments = @(
    @{ Ns='korenet';         Kind='deployment'; Name='korenet-azureaifoundry' },
    @{ Ns='korenet';         Kind='deployment'; Name='kma' },
    @{ Ns='korenet';         Kind='deployment'; Name='korecard' },
    @{ Ns='korenet';         Kind='deployment'; Name='korenation' },
    @{ Ns='korenet';         Kind='deployment'; Name='korenet-koreoracle' },
    @{ Ns='korenet';         Kind='deployment'; Name='korenet-umbrella-omnifinal-mx' },
    @{ Ns='korenet';         Kind='deployment'; Name='koreswiftnet' },
    @{ Ns='korenet';         Kind='deployment'; Name='omniview' },
    @{ Ns='korenet-bridges'; Kind='deployment'; Name='bitcoin-bsc-bridge' },
    @{ Ns='korenet-bridges'; Kind='deployment'; Name='ethereum-bsc-bridge' },
    @{ Ns='korenet-bridges'; Kind='deployment'; Name='ethereum-tron-bridge' },
    @{ Ns='korenet-bridges'; Kind='deployment'; Name='tron-polygon-bridge' }
)
$cronjobs = @(
    @{ Ns='korenet'; Name='korenet-credit-reconciler' },
    @{ Ns='korenet'; Name='korenet-credit-settlement' },
    @{ Ns='korenet'; Name='korenet-ledger-monitor' },
    @{ Ns='korenet'; Name='korenet-lick-autofix' },
    @{ Ns='korenet'; Name='korenet-payment-reconciliation-reconciliation' }
)

# ── Helpers ──────────────────────────────────────────────────
function Write-Header($msg) {
    Write-Host "`n$('=' * 60)" -ForegroundColor Cyan
    Write-Host "  $msg" -ForegroundColor Cyan
    Write-Host "$('=' * 60)" -ForegroundColor Cyan
}
function Write-OK($msg)   { Write-Host "[OK]   $msg" -ForegroundColor Green }
function Write-FAIL($msg) { Write-Host "[FAIL] $msg" -ForegroundColor Red }
function Write-INFO($msg) { Write-Host "[INFO] $msg" -ForegroundColor Yellow }

# ── Phase 1: Azure CLI Auth Check ───────────────────────────
Write-Header "Phase 1 — Azure CLI Auth Check"
if ($DryRun) {
    Write-INFO "DRY RUN: skipping az account show"
} else {
    $account = az account show 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Not logged in to Azure CLI. Run: az login" }
    $sub = ($account | ConvertFrom-Json).name
    Write-OK "Authenticated — subscription: $sub"
    Write-OK "ACR: $REGISTRY (using az acr build — no local Docker required)"
}

# ── Phase 2: Parallel ACR Builds ────────────────────────────
Write-Header "Phase 2 — Parallel ACR Builds (parallelism=$Parallelism, images=$($images.Count))"

$queue   = [System.Collections.Generic.Queue[hashtable]]::new()
foreach ($entry in $images) { $queue.Enqueue($entry) }
$running = [System.Collections.Generic.List[hashtable]]::new()
$results = [System.Collections.Generic.List[hashtable]]::new()

while ($queue.Count -gt 0 -or $running.Count -gt 0) {
    # Fill up to parallelism limit
    while ($queue.Count -gt 0 -and $running.Count -lt $Parallelism) {
        $entry  = $queue.Dequeue()
        $imgTag = $entry.Image
        $ctxPath  = if ($entry.Context -eq '.') { $REPO_ROOT } else { Join-Path $REPO_ROOT $entry.Context }
        $filePath = if ($entry.File) { Join-Path $REPO_ROOT $entry.File } else { $null }

        Write-INFO "Queuing build: $imgTag from $($entry.Context)$(if($filePath){" -f $($entry.File)"})"

        if ($DryRun) {
            # Simulate job with immediate completion
            $job = Start-Job -ScriptBlock {
                param($img) Start-Sleep -Milliseconds (Get-Random -Min 200 -Max 600)
                return "DRY_RUN:$img"
            } -ArgumentList $imgTag
        } else {
            $job = Start-Job -ScriptBlock {
                param($acr, $img, $ctx, $file)
                $env:PYTHONUTF8       = '1'
                $env:PYTHONIOENCODING = 'utf-8'
                [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
                $OutputEncoding = [System.Text.Encoding]::UTF8
                $acrArgs = @('acr','build','--registry',$acr,'--image',$img,
                             '--build-arg','BUILDKIT_INLINE_CACHE=1',
                             '--no-logs',
                             '--platform','linux/amd64')
                if ($file) { $acrArgs += @('--file', $file) }
                $acrArgs += $ctx
                $result = & az @acrArgs 2>&1
                return [pscustomobject]@{
                    Image    = $img
                    ExitCode = $LASTEXITCODE
                    Output   = $result -join "`n"
                }
            } -ArgumentList $ACR, $imgTag, $ctxPath, $filePath
        }

        $running.Add(@{ Job=$job; Image=$imgTag; StartTime=[datetime]::UtcNow })
    }

    # Poll completed jobs
    $finished = $running | Where-Object { $_.Job.State -in 'Completed','Failed' }
    foreach ($item in @($finished)) {
        $running.Remove($item) | Out-Null
        $output = Receive-Job -Job $item.Job -ErrorAction SilentlyContinue
        Remove-Job -Job $item.Job -Force

        $elapsed = ([datetime]::UtcNow - $item.StartTime).TotalSeconds
        if ($DryRun -or ($output -and ($output.ExitCode -eq 0 -or $output -match 'DRY_RUN'))) {
            Write-OK "$($item.Image) (+$([Math]::Round($elapsed))s)"
            $results.Add(@{ Image=$item.Image; Success=$true })
        } else {
            Write-FAIL "$($item.Image) (+$([Math]::Round($elapsed))s)"
            if ($output.Output) { Write-Host $output.Output -ForegroundColor DarkRed }
            $results.Add(@{ Image=$item.Image; Success=$false })
        }
    }

    if ($running.Count -gt 0) { Start-Sleep -Milliseconds 2000 }
}

# ── Build Summary ────────────────────────────────────────────
$succeeded = @($results | Where-Object { $_.Success }).Count
$failed    = @($results | Where-Object { -not $_.Success }).Count
Write-Header "Build Summary: $succeeded succeeded, $failed failed"

if ($failed -gt 0) {
    Write-FAIL "The following images failed to build:"
    $results | Where-Object { -not $_.Success } | ForEach-Object { Write-FAIL "  - $($_.Image)" }
    if (-not $DryRun) {
        throw "Stopping — $failed image(s) failed to build. Fix errors above before rolling out."
    }
}

# ── Phase 3: Rollout Restart Deployments ────────────────────
Write-Header "Phase 3 — Rolling Restart Deployments ($($deployments.Count) workloads)"
foreach ($d in $deployments) {
    if ($DryRun) {
        Write-INFO "DRY RUN: kubectl rollout restart $($d.Kind)/$($d.Name) -n $($d.Ns)"
    } else {
        kubectl rollout restart "$($d.Kind)/$($d.Name)" -n $d.Ns
        if ($LASTEXITCODE -eq 0) { Write-OK "$($d.Kind)/$($d.Name) -n $($d.Ns)" }
        else { Write-FAIL "$($d.Kind)/$($d.Name) -n $($d.Ns)" }
    }
}

# ── Phase 4: Resume Suspended CronJobs ──────────────────────
Write-Header "Phase 4 — Unsuspend & Trigger CronJobs ($($cronjobs.Count) jobs)"
foreach ($c in $cronjobs) {
    if ($DryRun) {
        Write-INFO "DRY RUN: unsuspend + create job for $($c.Name)"
    } else {
        kubectl patch cronjob $c.Name -n $c.Ns --type=merge -p '{"spec":{"suspend":false}}'
        kubectl create job "$($c.Name)-manual-$(Get-Date -Format 'MMddHHmm')" `
            --from="cronjob/$($c.Name)" -n $c.Ns 2>&1 | Out-Null
        Write-OK "Triggered: $($c.Name) -n $($c.Ns)"
    }
}

# ── Phase 5: Wait for Rollouts ──────────────────────────────
Write-Header "Phase 5 — Waiting for Rollouts to Complete"
foreach ($d in $deployments) {
    if ($DryRun) {
        Write-INFO "DRY RUN: kubectl rollout status $($d.Kind)/$($d.Name)"
    } else {
        Write-INFO "Waiting: $($d.Kind)/$($d.Name) -n $($d.Ns) ..."
        kubectl rollout status "$($d.Kind)/$($d.Name)" -n $d.Ns --timeout=300s 2>&1
        if ($LASTEXITCODE -eq 0) { Write-OK "Ready: $($d.Kind)/$($d.Name)" }
        else { Write-FAIL "Timeout/error: $($d.Kind)/$($d.Name)" }
    }
}

# ── Phase 6: Pod Distribution Check ─────────────────────────
Write-Header "Phase 6 — Pod Distribution across Nodes"
if (-not $DryRun) {
    kubectl get pods -n korenet -o wide --no-headers |
        ForEach-Object { ($_ -split '\s+')[6] } |
        Group-Object |
        Sort-Object Name |
        ForEach-Object { Write-INFO "Node $($_.Name): $($_.Count) pods" }

    kubectl get pods -n korenet-bridges -o wide --no-headers |
        ForEach-Object { ($_ -split '\s+')[6] } |
        Group-Object |
        Sort-Object Name |
        ForEach-Object { Write-INFO "Bridges Node $($_.Name): $($_.Count) pods" }
}

Write-Header "All done"
