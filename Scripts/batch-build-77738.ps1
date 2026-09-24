# Batch build script — 119 modules at 77.7.38 + latest
# Run from repo root: .\scripts\batch-build-77738.ps1
Set-Location (Split-Path $PSScriptRoot)

$modules = @(
    # --- 107-module batch (minus recently-succeeded: jpm, korecard, koredoctor, koreguard, koreledger,
    #     korepay, korebridge, korevalues, swift-gateway, korepassport, kesf, korenet/treasury,
    #     quantum-handshake, fastpass, paymentreconciliation, sentinel-persona, ifich) ---
    @{img="inspectorgadget";                df="InspectorGadget.Module/Dockerfile"},
    @{img="integrations";                   df="Integrations.Module/Dockerfile"},
    @{img="international-receptors";        df="InternationalReceptors.Module/Dockerfile"},
    @{img="jpm-primeval-source";            df="JPMPrimevalSource.Module/Dockerfile"},
    @{img="kcsa";                           df="KCSA.Module/Dockerfile"},
    @{img="koreai-integration";             df="KoreAI.Integration.Module/Dockerfile"},
    @{img="koreaudit";                      df="KoreAudit.Module/Dockerfile"},
    @{img="korecardgateway";                df="KoreCardGateway.Module/Dockerfile"},
    @{img="korecardorchestrator";           df="KoreCardOrchestrator.Module/Dockerfile"},
    @{img="koreexchange";                   df="KoreExchange.Module/Dockerfile"},
    @{img="koreglobal";                     df="KoreGlobal.Module/Dockerfile"},
    @{img="koreid";                         df="KoreID.Module/Dockerfile"},
    @{img="koreiso20022";                   df="KoreISO20022.Module/Dockerfile"},
    @{img="koremesh";                       df="KoreMesh.Module/Dockerfile"},
    @{img="korenation";                     df="KoreNation.Module/Dockerfile"},
    @{img="korenet-accounts-orchestrator";  df="KoreNet.AccountsOrchestrator.Module/Dockerfile"},
    @{img="korenet-jpm-genesis";            df="KoreNet.JPM.Genesis.Module/Dockerfile"},
    @{img="korenet-sa-payment-visibility";  df="KoreNet.SAPaymentVisibility.Module/Dockerfile"},
    @{img="korenext";                       df="KoreNext.Module/Dockerfile"},
    @{img="korenow";                        df="KoreNow.Module/Dockerfile"},
    @{img="koreops";                        df="KoreOps.Module/Dockerfile"},
    @{img="koreoracle";                     df="KoreOracle.Module/Dockerfile"},
    @{img="koreorch";                       df="KoreOrch.Module/Dockerfile"},
    @{img="korepulse";                      df="KorePulse.Module/Dockerfile"},
    @{img="korequantum";                    df="KoreQuantum.Module/Dockerfile"},
    @{img="korerecognition";                df="KoreRecognition.Module/Dockerfile"},
    @{img="korerouter";                     df="KoreRouter.Module/Dockerfile"},
    @{img="kores2siban";                    df="KoreS2SIBAN.Module/Dockerfile"},
    @{img="koresafe";                       df="KoreSafe.Module/Dockerfile"},
    @{img="koresentinel";                   df="KoreSentinel.Module/Dockerfile"},
    @{img="korenet/settlement-authority";   df="KoreSettlement.Module/Dockerfile"},
    @{img="koresshdelivery";                df="KoreSshDelivery.Module/Dockerfile"},
    @{img="koreswiftnet";                   df="KoreSwiftNet.Module/Dockerfile"},
    @{img="koretunnel";                     df="KoreTunnel.Module/Dockerfile"},
    @{img="korevault";                      df="KoreVault.Module/Dockerfile"},
    @{img="korevaultdao";                   df="KoreVaultDAO.Module/Dockerfile"},
    @{img="korevirtualcardmanager";         df="KoreVirtualCardManager.Module/Dockerfile"},
    @{img="kors-golive";                    df="KORS.GoLive.Module/Dockerfile"},
    @{img="lick-module";                    df="LICK.Module/Dockerfile"},
    @{img="licksovereign";                  df="LICKSovereign.Module/Dockerfile"},
    @{img="liquiditycard";                  df="LiquidityCard.Module/Dockerfile"},
    @{img="microsoftfabric-integration";    df="MicrosoftFabric.Integration.Module/Dockerfile"},
    @{img="monitoring";                     df="Monitoring.Module/Dockerfile"},
    @{img="msteams-notification";           df="MSTeamsNotification.Module/Dockerfile"},
    @{img="nvidiaaifoundry-integration";    df="NvidiaAIFoundry.Integration.Module/Dockerfile"},
    @{img="omniview";                       df="OmniView.Module/Dockerfile"},
    @{img="one-korenet";                    df="One.KoreNet.Module/Dockerfile"},
    @{img="onofframp";                      df="OnOffRamp.Module/Dockerfile"},
    @{img="quest";                          df="Quest.Module/Dockerfile"},
    @{img="regulatory-gateway";             df="RegulatoryGateway.Module/Dockerfile"},
    @{img="rtgs-connector";                 df="RTGSConnector.Module/Dockerfile"},
    @{img="sentinel-forceclear-service";    df="Sentinel.ForceClear.Service/Dockerfile"},
    @{img="korenet/sentinel";               df="Sentinel.Module/Dockerfile"},
    @{img="sentinel-live-monitor";          df="SentinelLiveMonitor.Module/Dockerfile"},
    @{img="sentinel-web-app";               df="SentinelWebApp/Dockerfile"},
    @{img="signalr-integration";            df="SignalR.Integration.Module/Dockerfile"},
    @{img="smart-contracts";                df="SmartContracts.Module/Dockerfile"},
    @{img="sniffsniff";                     df="SniffSniff.Module/Dockerfile"},
    @{img="stablecoin";                     df="Stablecoin.Module/Dockerfile"},
    @{img="korenet/teams-integration";      df="Teams.Integration.Module/Dockerfile"},
    @{img="tokenization";                   df="Tokenization.Module/Dockerfile"},
    @{img="ual";                            df="UAL.Module/Dockerfile"},
    @{img="ucc";                            df="UCC.Module/Dockerfile"},
    @{img="ufg";                            df="UFG.Module/Dockerfile"},
    @{img="ull";                            df="ULL.Module/Dockerfile"},
    @{img="uma";                            df="UMA.Module/Dockerfile"},
    @{img="universal-bridges";              df="UniversalBridges.Service/Dockerfile"},
    @{img="validation";                     df="Validation.Module/Dockerfile"},
    @{img="verify";                         df="Verify.Service/Dockerfile"},
    @{img="watchdog";                       df="Watchdog.Module/Dockerfile"},
    @{img="korenet/cardportal";             df="CardManagementPortal.Module/Dockerfile"},
    @{img="korenet/kma";                    df="KMA.Module/Dockerfile"},
    @{img="deadmanswitch";                  df="DeadManSwitch.Module/Dockerfile"},
    @{img="deploymentorchestrator";         df="DeploymentOrchestrator.Module/Dockerfile"},
    @{img="education";                      df="Education.Module/Dockerfile"},
    @{img="eternaldragon";                  df="EternalDragon.Module/Dockerfile"},
    @{img="eternalgateway";                 df="EternalGateway.Module/Dockerfile"},
    @{img="exchangeliquidity";              df="ExchangeLiquidity.Module/Dockerfile"},
    @{img="flashmint";                      df="FlashMint.Module/Dockerfile"},
    @{img="benjii-allocation";              df="GeneralBenjii.Allocation.Module/Dockerfile"},
    @{img="benjii-commandcenter";           df="GeneralBenjii.CommandCenter.Module/Dockerfile"},
    @{img="genesisblock07";                 df="GenesisBlock07.Module/Dockerfile"},
    @{img="gru";                            df="GRU.Module/Dockerfile"},
    @{img="healthcare";                     df="Healthcare.Module/Dockerfile"},
    @{img="extensions";                     df="Extensions.Module/Dockerfile"},
    @{img="korenet/gbcc";                   df="GBCC.PerBankAutomation.Module/Dockerfile"},
    @{img="genesis-reconcile";              df="Genesis.Reconcile.Service/Dockerfile"},
    @{img="globalmesh";                     df="GlobalMesh.Module/Dockerfile"},
    @{img="hummingbird";                    df="Hummingbird.Module/Dockerfile"},
    @{img="rails-module";                   df="RailSync.Module/Dockerfile"},

    # --- 6-worker batch (minus already-succeeded: ecostress-lab, sentinel-web-api, korenet-nation-genesis) ---
    @{img="escrow-webhook";                 df="services/escrow-webhook/Dockerfile"},
    @{img="forensic-pack";                  df="src/KoreNet.ForensicPack/Dockerfile"},
    @{img="korecrm";                        df="KoreCRM.Module/Dockerfile"},

    # --- Additional modules not yet queued ---
    @{img="koretradex";                     df="KoreTradeX.Module/Dockerfile"},
    @{img="koreveritas";                    df="KoreVeritas.Module/Dockerfile"},
    @{img="laura";                          df="LAURA.Module/Dockerfile"},
    @{img="mlg-anomaly-hunt";               df="MLG.AnomalyHunt.Module/Dockerfile"},
    @{img="moneysupply";                    df="MoneySupply.Module/Dockerfile"},
    @{img="payblockx";                      df="PayBlockX.Module/Dockerfile"},
    @{img="paylocksx";                      df="PayLocksX.Module/Dockerfile"},
    @{img="paymentdiagnostics";             df="PaymentDiagnostics.Module/Dockerfile"},
    @{img="rails";                          df="Rails.Module/Dockerfile"},
    @{img="satellite-mesh";                 df="SatelliteMesh.Module/Dockerfile"},
    @{img="sovereignglobal";                df="SovereignGlobal.Module/Dockerfile"},
    @{img="financial-data-providers";       df="FinancialDataProviders.Module/Dockerfile"},
    @{img="gbcc-transaction-flow";          df="GBCC.TransactionFlow/Dockerfile"},

    # --- src/modules hosts ---
    @{img="korenet-approvals";              df="src/modules/KoreNet.Approvals/KoreNet.Approvals.Host/Dockerfile"},
    @{img="korenet-bankserv-sa";            df="src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Host/Dockerfile"},
    @{img="korenet-cases";                  df="src/modules/KoreNet.Cases/KoreNet.Cases.Host/Dockerfile"},
    @{img="korenet-channel-sa";             df="src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Host/Dockerfile"},
    @{img="korenet-clearing-sa";            df="src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Host/Dockerfile"},
    @{img="korenet-compliance-sa";          df="src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Host/Dockerfile"},
    @{img="korenet-glcontrol-sa";           df="src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Host/Dockerfile"},
    @{img="korenet-payments-sa";            df="src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Host/Dockerfile"},
    @{img="korenet-treasury-sa";            df="src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Host/Dockerfile"},
    @{img="korenet-visibility-engine-sa";   df="src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Host/Dockerfile"},

    # --- nostro-operations services ---
    @{img="fx-monitor";                     df="nostro-operations/nostro-services/fx-monitor/Dockerfile"},
    @{img="nostro-reconcile";               df="nostro-operations/nostro-services/nostro-reconcile/Dockerfile"},
    @{img="stuck-retry";                    df="nostro-operations/nostro-services/stuck-retry/Dockerfile"}
)

$total = $modules.Count
Write-Host "Total modules to build: $total" -ForegroundColor Cyan

$workerCount = 15
$chunkSize = [math]::Ceiling($total / $workerCount)
$repoRoot = (Get-Location).Path

# Split into chunks
$chunks = @()
for ($i = 0; $i -lt $total; $i += $chunkSize) {
    $end = [math]::Min($i + $chunkSize - 1, $total - 1)
    $chunks += ,($modules[$i..$end])
}

Write-Host "Starting $($chunks.Count) workers (chunk size ~$chunkSize)..." -ForegroundColor Cyan

$jobs = @()
foreach ($chunk in $chunks) {
    $json = $chunk | ConvertTo-Json -Compress -Depth 3
    $jobs += Start-Job -ScriptBlock {
        param($json, $repoRoot)
        Set-Location $repoRoot
        $items = $json | ConvertFrom-Json
        foreach ($item in $items) {
            $img = $item.img
            $df  = $item.df
            $maxAttempts = 3
            $attempt = 0
            $ok = $false
            do {
                $attempt++
                $out = az acr build `
                    --registry korenetsacr `
                    --image "${img}:77.7.38" `
                    --image "${img}:latest" `
                    --file $df `
                    --no-wait . 2>&1
                if ($LASTEXITCODE -eq 0) {
                    Write-Output "QUEUED: $img"
                    $ok = $true
                } else {
                    Write-Output "RETRY $attempt/$maxAttempts for $img : $($out | Select-String 'ERROR|error' | Select-Object -First 1)"
                    if ($attempt -lt $maxAttempts) { Start-Sleep -Seconds 20 }
                }
            } while (-not $ok -and $attempt -lt $maxAttempts)
            if (-not $ok) { Write-Output "FAILED_SUBMIT: $img" }
        }
    } -ArgumentList $json, $repoRoot
}

Write-Host "All $($jobs.Count) workers started. Waiting for submissions to complete..." -ForegroundColor Yellow
$results = $jobs | Wait-Job | Receive-Job
$jobs | Remove-Job

$queued  = ($results | Where-Object { $_ -match '^QUEUED:' }).Count
$failed  = ($results | Where-Object { $_ -match '^FAILED_SUBMIT:' }).Count

Write-Host "`n=== SUBMISSION SUMMARY ===" -ForegroundColor Cyan
Write-Host "Queued:  $queued / $total" -ForegroundColor Green
Write-Host "Failed:  $failed" -ForegroundColor $(if ($failed -gt 0) { 'Red' } else { 'Green' })

if ($failed -gt 0) {
    Write-Host "`nFailed submissions:" -ForegroundColor Red
    $results | Where-Object { $_ -match '^FAILED_SUBMIT:' }
}

Write-Host "`nAll submissions complete. Monitor builds with:" -ForegroundColor Cyan
Write-Host "  az acr task list-runs --registry korenetsacr --top 200 --query `"[].{id:runId,status:status}`" -o table"
