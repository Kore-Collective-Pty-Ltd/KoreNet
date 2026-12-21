<#
.SYNOPSIS
    Retry ACR builds for all uncertain images at tag 77.7.41.
    Chunk size = 4  (avoids ConnectionResetError from flooding ACR).
    Max retries per image = 5 with exponential backoff.
    Skips the 6 images confirmed OK in the previous run.
#>

$registry = "korenetsacr"
$tag      = "77.7.41"
$ctx      = "c:\Code\KoreNet\KoreNet"
$chunkSz  = 4
$maxRetry = 5

# 6 confirmed OK from previous run - SKIP to save time
# korenet/korevault, korenet/treasury, korenet/koreaudit,
# korenet/lick, korenet/licksovereign, korenet/kore-settlement

$images = @(
    # Chunk-1 failures (14)
    @{ Image = "korenet/korevaultdao";         Dockerfile = "KoreVault.DAO/Dockerfile" }
    @{ Image = "korenet/korevault-credit";     Dockerfile = "KoreVault.CreditReconciliation/Dockerfile" }
    @{ Image = "korenet/korevault-master";     Dockerfile = "KoreVault.Master/Dockerfile" }
    @{ Image = "korenet/cardtokenvault";       Dockerfile = "CardTokenVault.Module/Dockerfile" }
    @{ Image = "korenet/korepassport";         Dockerfile = "KorePassport.Module/Dockerfile" }
    @{ Image = "korenet/regulatory-gateway";   Dockerfile = "RegulatoryGateway.Module/Dockerfile" }
    @{ Image = "korenet/kore-compliance";      Dockerfile = "KoreCompliance.Module/Dockerfile" }
    @{ Image = "korenet/kore-approvals";       Dockerfile = "KoreApprovals.Module/Dockerfile" }
    @{ Image = "korenet/toggle-management";    Dockerfile = "ToggleManagement.Module/Dockerfile" }
    @{ Image = "korenet/koreops";              Dockerfile = "KoreOps.Module/Dockerfile" }
    @{ Image = "korenet/korepay";              Dockerfile = "KorePay.Module/Dockerfile" }
    @{ Image = "korenet/payblockx";            Dockerfile = "PayBlockX.Module/Dockerfile" }
    @{ Image = "korenet/paylocksx";            Dockerfile = "PayLocksX.Module/Dockerfile" }
    @{ Image = "korenet/kore-payments-sa";     Dockerfile = "KorePayments.SA/Dockerfile" }
    # Chunk-2 (unknown status — 20)
    @{ Image = "korenet/payment-reconciliation"; Dockerfile = "services/payment-reconciliation/Dockerfile" }
    @{ Image = "korenet/payment-diagnostics";    Dockerfile = "services/payment-diagnostics/Dockerfile" }
    @{ Image = "korenet/ull";                    Dockerfile = "ULL.Module/Dockerfile" }
    @{ Image = "korenet/swift-gateway";          Dockerfile = "SwiftGateway.Module/Dockerfile" }
    @{ Image = "korenet/koreswiftnet";           Dockerfile = "KoreSwiftNet.Module/Dockerfile" }
    @{ Image = "korenet/rtgs-connector";         Dockerfile = "RTGSConnector.Module/Dockerfile" }
    @{ Image = "korenet/atomic-settlement";      Dockerfile = "AtomicSettlement.Module/Dockerfile" }
    @{ Image = "korenet/korechain-validators";   Dockerfile = "KoreChain.Validators/Dockerfile" }
    @{ Image = "korenet/smart-contracts";        Dockerfile = "SmartContracts.Module/Dockerfile" }
    @{ Image = "korenet/atomic-swap";            Dockerfile = "AtomicSwap.Module/Dockerfile" }
    @{ Image = "korenet/stablecoin";             Dockerfile = "Stablecoin.Module/Dockerfile" }
    @{ Image = "korenet/korebridge";             Dockerfile = "KoreBridge.Module/Dockerfile" }
    @{ Image = "korenet/universal-bridges";      Dockerfile = "UniversalBridges.Module/Dockerfile" }
    @{ Image = "korenet/blockchain-monitor";     Dockerfile = "BlockchainMonitor.Module/Dockerfile" }
    @{ Image = "korenet/bitcoin-service";        Dockerfile = "BitcoinService.Module/Dockerfile" }
    @{ Image = "korenet/flash-mint";             Dockerfile = "FlashMint.Module/Dockerfile" }
    @{ Image = "korenet/kore-consensus";         Dockerfile = "KoreConsensus.Module/Dockerfile" }
    @{ Image = "korenet/vault-dashboard";        Dockerfile = "services/vault-dashboard/Dockerfile" }
    @{ Image = "korenet/treasury-dashboard";     Dockerfile = "services/treasury-dashboard/Dockerfile" }
    @{ Image = "korenet/admin-portal";           Dockerfile = "services/admin-portal/Dockerfile" }
    # Chunk-3 (unknown status — 6)
    @{ Image = "korenet/compliance-dashboard";   Dockerfile = "services/compliance-dashboard/Dockerfile" }
    @{ Image = "korenet/governance-dashboard";   Dockerfile = "services/governance-dashboard/Dockerfile" }
    @{ Image = "korenet/superadmin-dashboard";   Dockerfile = "services/superadmin-dashboard/Dockerfile" }
    @{ Image = "korenet/lick-dashboard";         Dockerfile = "services/lick-dashboard/Dockerfile" }
    @{ Image = "korenet/settlements-dashboard";  Dockerfile = "services/settlements-dashboard/Dockerfile" }
    @{ Image = "korenet/swift-dashboard";        Dockerfile = "services/swift-dashboard/Dockerfile" }
)

$ok   = [System.Collections.Generic.List[string]]::new()
$fail = [System.Collections.Generic.List[string]]::new()

function Build-Image {
    param($img, $df, $attempt)
    $cmd = "az acr build --registry $registry " +
           "--image `"$img`:$tag`" --image `"$img`:latest`" " +
           "--file `"$ctx\$df`" `"$ctx`""
    Write-Host "  [A$attempt] $img" -ForegroundColor DarkCyan
    $out = & cmd /c $cmd 2>&1
    return $LASTEXITCODE -eq 0
}

# Process in chunks
for ($c = 0; $c -lt $images.Count; $c += $chunkSz) {
    $chunk = $images[$c..([Math]::Min($c + $chunkSz - 1, $images.Count - 1))]
    Write-Host "`n=== Chunk $([int]($c/$chunkSz)+1) / $([int][Math]::Ceiling($images.Count/$chunkSz)) ===" -ForegroundColor Magenta

    $jobs = @{}
    foreach ($item in $chunk) {
        $i = $item.Image; $d = $item.Dockerfile
        $jobs[$i] = Start-Job -ScriptBlock {
            param($registry,$tag,$ctx,$img,$df,$maxRetry)
            function Try-Build {
                param($attempt)
                $cmd = "az acr build --registry $registry " +
                       "--image `"$img`:$tag`" --image `"$img`:latest`" " +
                       "--file `"$ctx\$df`" `"$ctx`""
                & cmd /c $cmd 2>&1 | Out-Null
                return $LASTEXITCODE -eq 0
            }
            for ($a = 1; $a -le $maxRetry; $a++) {
                if (Try-Build $a) { return "OK:$img" }
                if ($a -lt $maxRetry) { Start-Sleep -Seconds ([Math]::Pow(2,$a)) }
            }
            return "FAIL:$img"
        } -ArgumentList $registry,$tag,$ctx,$i,$d,$maxRetry
    }

    foreach ($item in $chunk) {
        $i = $item.Image
        Write-Host "  Waiting: $i ..." -ForegroundColor Gray
        $result = Receive-Job -Job $jobs[$i] -Wait -AutoRemoveJob
        if ($result -like "OK:*") {
            Write-Host "  OK  : $i" -ForegroundColor Green
            $ok.Add($i)
        } else {
            Write-Host "  FAIL: $i" -ForegroundColor Red
            $fail.Add($i)
        }
    }
}

Write-Host ""
Write-Host "====================================================" -ForegroundColor Cyan
Write-Host "  BUILD COMPLETE  |  OK: $($ok.Count)  |  FAIL: $($fail.Count)" -ForegroundColor Cyan
Write-Host "====================================================" -ForegroundColor Cyan

if ($fail.Count -gt 0) {
    Write-Host ""
    Write-Host "Failed images:" -ForegroundColor Yellow
    $fail | ForEach-Object { Write-Host "  - $_" -ForegroundColor Yellow }
}

if ($ok.Count -gt 0) {
    Write-Host ""
    Write-Host "Succeeded:" -ForegroundColor Green
    $ok | ForEach-Object { Write-Host "  + $_" -ForegroundColor Green }
}
