<#
.SYNOPSIS
    KoreNet ACR Parallel Build - Vault/Admin/Payment/Blockchain scope
    Tag: 77.7.41 | Concurrency: 20 | Max retries: 4
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$tag      = "77.7.41"
$reg      = "korenetsacr"
$maxJobs  = 20
$maxRetry = 4
$root     = $PSScriptRoot

# ── Module catalogue ──────────────────────────────────────────────────────────
# Each entry: img = ACR image name, f = Dockerfile path relative to $root
$modules = @(
    # ── Vault / Bond ──────────────────────────────────────────────────────────
    @{ img = "korenet/korevault";                f = "KoreVault.Module/Dockerfile" },
    @{ img = "korenet/korevaultdao";             f = "KoreVaultDAO.Module/Dockerfile" },
    @{ img = "korenet/korevault-credit";         f = "KoreVault.CreditReconciliation/Dockerfile" },
    @{ img = "korenet/korevault-master";         f = "KoreVault.Master/Dockerfile" },
    @{ img = "korenet/cardtokenvault";           f = "CardTokenVault.Module/Dockerfile" },
    @{ img = "korenet/treasury";                 f = "Treasury.Module/Dockerfile" },

    # ── Admin / Audit / Passport / Regulatory ────────────────────────────────
    @{ img = "korenet/koreaudit";                f = "KoreAudit.Module/Dockerfile" },
    @{ img = "korenet/korepassport";             f = "KorePassport.Module/Dockerfile" },
    @{ img = "korenet/regulatory-gateway";       f = "RegulatoryGateway.Module/Dockerfile" },
    @{ img = "korenet/kore-compliance";          f = "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Host/Dockerfile" },
    @{ img = "korenet/kore-approvals";           f = "src/modules/KoreNet.Approvals/KoreNet.Approvals.Host/Dockerfile" },
    @{ img = "korenet/toggle-management";        f = "ToggleManagement.Module/Dockerfile" },
    @{ img = "korenet/koreops";                  f = "KoreOps.Module/Dockerfile" },

    # ── Payment / Transfer / LICK ─────────────────────────────────────────────
    @{ img = "korenet/korepay";                  f = "KorePay.Module/Dockerfile" },
    @{ img = "korenet/lick";                     f = "LICK.Module/Dockerfile" },
    @{ img = "korenet/licksovereign";            f = "LICKSovereign.Module/Dockerfile" },
    @{ img = "korenet/payblockx";                f = "PayBlockX.Module/Dockerfile" },
    @{ img = "korenet/paylocksx";                f = "PayLocksX.Module/Dockerfile" },
    @{ img = "korenet/kore-settlement";          f = "KoreSettlement.Module/Dockerfile" },
    @{ img = "korenet/kore-payments-sa";         f = "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Host/Dockerfile" },
    @{ img = "korenet/payment-reconciliation";   f = "PaymentReconciliation.Module/Dockerfile" },
    @{ img = "korenet/payment-diagnostics";      f = "PaymentDiagnostics.Module/Dockerfile" },

    # ── Settlement / ULL / SWIFT / RTGS ──────────────────────────────────────
    @{ img = "korenet/ull";                      f = "ULL.Module/Dockerfile" },
    @{ img = "korenet/swift-gateway";            f = "SwiftGateway.Module/Dockerfile" },
    @{ img = "korenet/koreswiftnet";             f = "KoreSwiftNet.Module/Dockerfile" },
    @{ img = "korenet/rtgs-connector";           f = "RTGSConnector.Module/Dockerfile" },
    @{ img = "korenet/atomic-settlement";        f = "AtomicSettlement.Module/Dockerfile" },

    # ── Blockchain / Chain ────────────────────────────────────────────────────
    @{ img = "korenet/korechain-validators";     f = "KoreChain.Validators/Dockerfile" },
    @{ img = "korenet/smart-contracts";          f = "SmartContracts.Module/Dockerfile" },
    @{ img = "korenet/atomic-swap";              f = "AtomicSwap.Module/Dockerfile" },
    @{ img = "korenet/stablecoin";               f = "Stablecoin.Module/Dockerfile" },
    @{ img = "korenet/korebridge";               f = "KoreBridge.Module/Dockerfile" },
    @{ img = "korenet/universal-bridges";        f = "UniversalBridges.Service/Dockerfile" },
    @{ img = "korenet/blockchain-monitor";       f = "BlockchainMonitor.Module/Dockerfile" },
    @{ img = "korenet/bitcoin-service";          f = "BitcoinService.Module/Dockerfile" },
    @{ img = "korenet/flash-mint";               f = "FlashMint.Module/Dockerfile" },
    @{ img = "korenet/kore-consensus";           f = "KoreConsensus.Rootmetric/Dockerfile" },

    # ── Python dashboards (enhanced with observability) ───────────────────────
    @{ img = "korenet/vault-dashboard";          f = "services/vault-dashboard/Dockerfile" },
    @{ img = "korenet/treasury-dashboard";       f = "services/treasury-dashboard/Dockerfile" },
    @{ img = "korenet/admin-portal";             f = "services/admin-portal/Dockerfile" },
    @{ img = "korenet/compliance-dashboard";     f = "services/compliance-dashboard/Dockerfile" },
    @{ img = "korenet/governance-dashboard";     f = "services/governance-dashboard/Dockerfile" },
    @{ img = "korenet/superadmin-dashboard";     f = "services/superadmin-dashboard/Dockerfile" },
    @{ img = "korenet/lick-dashboard";           f = "services/lick-dashboard/Dockerfile" },
    @{ img = "korenet/settlements-dashboard";    f = "services/settlements-dashboard/Dockerfile" },
    @{ img = "korenet/swift-dashboard";          f = "services/swift-dashboard/Dockerfile" }
)

# ── Filter to only modules with an existing Dockerfile ───────────────────────
$buildable = $modules | Where-Object {
    $dockerfilePath = Join-Path $root $_.f
    if (Test-Path $dockerfilePath) { $true }
    else {
        Write-Warning "SKIP (no Dockerfile): $($_.img) -- $($_.f)"
        $false
    }
}

Write-Host "`n=============================" -ForegroundColor Cyan
Write-Host " KoreNet ACR Build  v$tag" -ForegroundColor Cyan
Write-Host "=============================" -ForegroundColor Cyan
Write-Host " Registry  : $reg.azurecr.io"
Write-Host " Buildable : $($buildable.Count) / $($modules.Count)"
Write-Host " Max jobs  : $maxJobs"
Write-Host " Max retry : $maxRetry"
Write-Host ""

# ── State tracking ────────────────────────────────────────────────────────────
$results   = [System.Collections.Concurrent.ConcurrentBag[hashtable]]::new()
$semaphore = [System.Threading.SemaphoreSlim]::new($maxJobs, $maxJobs)

# ── Build function (single image, with retries) ───────────────────────────────
function Invoke-AcrBuild {
    param(
        [string]$Image,
        [string]$DockerfilePath,
        [string]$Tag,
        [string]$Registry,
        [int]$MaxRetry
    )

    $dockerfileDir  = Split-Path $DockerfilePath -Parent
    $dockerfileName = Split-Path $DockerfilePath -Leaf
    $attempt        = 0
    $success        = $false
    $lastError      = ""

    while ($attempt -lt $MaxRetry -and -not $success) {
        $attempt++
        try {
            $output = az acr build `
                --registry $Registry `
                --image "${Image}:${Tag}" `
                --image "${Image}:latest" `
                --file $DockerfilePath `
                --no-wait `
                $PSScriptRoot `
                2>&1

            if ($LASTEXITCODE -eq 0) {
                $success = $true
            } else {
                $lastError = $output | Out-String
                if ($attempt -lt $MaxRetry) {
                    Start-Sleep -Seconds (5 * $attempt)
                }
            }
        } catch {
            $lastError = $_.Exception.Message
            if ($attempt -lt $MaxRetry) {
                Start-Sleep -Seconds (5 * $attempt)
            }
        }
    }

    return @{
        Image    = $Image
        Success  = $success
        Attempts = $attempt
        Error    = if ($success) { "" } else { $lastError }
    }
}

# ── Parallel build dispatch ───────────────────────────────────────────────────
$jobs = @()

foreach ($m in $buildable) {
    $semaphore.Wait()

    $img = $m.img
    $df  = Join-Path $root $m.f

    $job = Start-Job -ScriptBlock {
        param($Image, $DockerfilePath, $Tag, $Registry, $MaxRetry, $Root)

        $attempt    = 0
        $success    = $false
        $lastError  = ""

        while ($attempt -lt $MaxRetry -and -not $success) {
            $attempt++
            try {
                $out = & az acr build `
                    --registry $Registry `
                    --image "${Image}:${Tag}" `
                    --image "${Image}:latest" `
                    --file $DockerfilePath `
                    --no-wait `
                    $Root `
                    2>&1 | Out-String

                if ($LASTEXITCODE -eq 0) {
                    $success = $true
                } else {
                    $lastError = $out
                    if ($attempt -lt $MaxRetry) { Start-Sleep -Seconds (5 * $attempt) }
                }
            } catch {
                $lastError = $_.Exception.Message
                if ($attempt -lt $MaxRetry) { Start-Sleep -Seconds (5 * $attempt) }
            }
        }

        [PSCustomObject]@{
            Image    = $Image
            Success  = $success
            Attempts = $attempt
            Error    = if ($success) { "" } else { $lastError }
        }
    } -ArgumentList $img, $df, $tag, $reg, $maxRetry, $root

    $jobs += [PSCustomObject]@{ Job = $job; Image = $img; Semaphore = $semaphore }
    Write-Host "QUEUED  $img" -ForegroundColor DarkCyan
}

# ── Wait and release semaphore ────────────────────────────────────────────────
Write-Host "`nWaiting for all builds to complete..." -ForegroundColor Yellow

$succeeded = @()
$failed    = @()

foreach ($entry in $jobs) {
    $result = Receive-Job -Job $entry.Job -Wait -AutoRemoveJob
    $entry.Semaphore.Release() | Out-Null

    if ($result.Success) {
        $succeeded += $result.Image
        Write-Host "  OK  ($($result.Attempts)x) $($result.Image)" -ForegroundColor Green
    } else {
        $failed += $result.Image
        Write-Warning "  FAIL($($result.Attempts)x) $($result.Image): $($result.Error | Select-String '.' | Select-Object -First 1)"
    }
}

# ── Summary ───────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "=============================" -ForegroundColor Cyan
Write-Host " BUILD SUMMARY  v$tag" -ForegroundColor Cyan
Write-Host "=============================" -ForegroundColor Cyan
Write-Host " Total    : $($buildable.Count)"
Write-Host " Passed   : $($succeeded.Count)" -ForegroundColor Green
Write-Host " Failed   : $($failed.Count)" -ForegroundColor $(if ($failed.Count -gt 0) { "Red" } else { "Green" })

if ($failed.Count -gt 0) {
    Write-Host ""
    Write-Host "Failed builds:" -ForegroundColor Red
    $failed | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}

Write-Host ""
Write-Host "All builds submitted successfully." -ForegroundColor Green
exit 0
