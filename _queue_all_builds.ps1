$allMods = @(
  @{img="inspectorgadget";               f="InspectorGadget.Module/Dockerfile"},
  @{img="integrations";                  f="Integrations.Module/Dockerfile"},
  @{img="international-receptors";       f="InternationalReceptors.Module/Dockerfile"},
  @{img="jpm";                           f="JPM.Module/Dockerfile"},
  @{img="jpm-primeval-source";           f="JPMPrimevalSource.Module/Dockerfile"},
  @{img="kcsa";                          f="KCSA.Module/Dockerfile"},
  @{img="koreai-integration";            f="KoreAI.Integration.Module/Dockerfile"},
  @{img="koreaudit";                     f="KoreAudit.Module/Dockerfile"},
  @{img="korebridge";                    f="KoreBridge.Module/Dockerfile"},
  @{img="korecard";                      f="KoreCard.Module/Dockerfile"},
  @{img="korecardgateway";               f="KoreCardGateway.Module/Dockerfile"},
  @{img="korecardorchestrator";          f="KoreCardOrchestrator.Module/Dockerfile"},
  @{img="koredoctor";                    f="KoreDoctor.Module/Dockerfile"},
  @{img="koreexchange";                  f="KoreExchange.Module/Dockerfile"},
  @{img="koreglobal";                    f="KoreGlobal.Module/Dockerfile"},
  @{img="koreguard";                     f="KoreGuard.Module/Dockerfile"},
  @{img="koreid";                        f="KoreID.Module/Dockerfile"},
  @{img="koreiso20022";                  f="KoreISO20022.Module/Dockerfile"},
  @{img="koreledger";                    f="KoreLedger.Module/Dockerfile"},
  @{img="koremesh";                      f="KoreMesh.Module/Dockerfile"},
  @{img="korenation";                    f="KoreNation.Module/Dockerfile"},
  @{img="korenet-accounts-orchestrator"; f="KoreNet.AccountsOrchestrator.Module/Dockerfile"},
  @{img="korenet-jpm-genesis";           f="KoreNet.JPM.Genesis.Module/Dockerfile"},
  @{img="korenet-sa-payment-visibility"; f="KoreNet.SAPaymentVisibility.Module/Dockerfile"},
  @{img="korenext";                      f="KoreNext.Module/Dockerfile"},
  @{img="korenow";                       f="KoreNow.Module/Dockerfile"},
  @{img="koreops";                       f="KoreOps.Module/Dockerfile"},
  @{img="koreoracle";                    f="KoreOracle.Module/Dockerfile"},
  @{img="koreorch";                      f="KoreOrch.Module/Dockerfile"},
  @{img="korepassport";                  f="KorePassport.Module/Dockerfile"},
  @{img="korepay";                       f="KorePay.Module/Dockerfile"},
  @{img="korepulse";                     f="KorePulse.Module/Dockerfile"},
  @{img="korequantum";                   f="KoreQuantum.Module/Dockerfile"},
  @{img="korerecognition";               f="KoreRecognition.Module/Dockerfile"},
  @{img="korerouter";                    f="KoreRouter.Module/Dockerfile"},
  @{img="kores2siban";                   f="KoreS2SIBAN.Module/Dockerfile"},
  @{img="koresafe";                      f="KoreSafe.Module/Dockerfile"},
  @{img="koresentinel";                  f="KoreSentinel.Module/Dockerfile"},
  @{img="korenet/settlement-authority";  f="KoreSettlement.Module/Dockerfile"},
  @{img="koresshdelivery";               f="KoreSshDelivery.Module/Dockerfile"},
  @{img="koreswiftnet";                  f="KoreSwiftNet.Module/Dockerfile"},
  @{img="koretunnel";                    f="KoreTunnel.Module/Dockerfile"},
  @{img="korevalues";                    f="KoreValues.Module/Dockerfile"},
  @{img="korevault";                     f="KoreVault.Module/Dockerfile"},
  @{img="korevaultdao";                  f="KoreVaultDAO.Module/Dockerfile"},
  @{img="korevirtualcardmanager";        f="KoreVirtualCardManager.Module/Dockerfile"},
  @{img="kors-golive";                   f="KORS.GoLive.Module/Dockerfile"},
  @{img="lick-module";                   f="LICK.Module/Dockerfile"},
  @{img="licksovereign";                 f="LICKSovereign.Module/Dockerfile"},
  @{img="liquiditycard";                 f="LiquidityCard.Module/Dockerfile"},
  @{img="microsoftfabric-integration";   f="MicrosoftFabric.Integration.Module/Dockerfile"},
  @{img="monitoring";                    f="Monitoring.Module/Dockerfile"},
  @{img="msteams-notification";          f="MSTeamsNotification.Module/Dockerfile"},
  @{img="nvidiaaifoundry-integration";   f="NvidiaAIFoundry.Integration.Module/Dockerfile"},
  @{img="omniview";                      f="OmniView.Module/Dockerfile"},
  @{img="one-korenet";                   f="One.KoreNet.Module/Dockerfile"},
  @{img="onofframp";                     f="OnOffRamp.Module/Dockerfile"},
  @{img="paymentreconciliation";         f="PaymentReconciliation.Module/Dockerfile"},
  @{img="quantum-handshake";             f="QuantumHandshake.Module/Dockerfile"},
  @{img="quest";                         f="Quest.Module/Dockerfile"},
  @{img="regulatory-gateway";            f="RegulatoryGateway.Module/Dockerfile"},
  @{img="rtgs-connector";                f="RTGSConnector.Module/Dockerfile"},
  @{img="sentinel-forceclear-service";   f="Sentinel.ForceClear.Service/Dockerfile"},
  @{img="korenet/sentinel";              f="Sentinel.Module/Dockerfile"},
  @{img="sentinel-persona";              f="Sentinel.Persona.Module/Dockerfile"},
  @{img="sentinel-live-monitor";         f="SentinelLiveMonitor.Module/Dockerfile"},
  @{img="signalr-integration";           f="SignalR.Integration.Module/Dockerfile"},
  @{img="smart-contracts";               f="SmartContracts.Module/Dockerfile"},
  @{img="sniffsniff";                    f="SniffSniff.Module/Dockerfile"},
  @{img="stablecoin";                    f="Stablecoin.Module/Dockerfile"},
  @{img="swift-gateway";                 f="SwiftGateway.Module/Dockerfile"},
  @{img="korenet/teams-integration";     f="Teams.Integration.Module/Dockerfile"},
  @{img="tokenization";                  f="Tokenization.Module/Dockerfile"},
  @{img="korenet/treasury";              f="Treasury.Module/Dockerfile"},
  @{img="ual";                           f="UAL.Module/Dockerfile"},
  @{img="ucc";                           f="UCC.Module/Dockerfile"},
  @{img="ufg";                           f="UFG.Module/Dockerfile"},
  @{img="ull";                           f="ULL.Module/Dockerfile"},
  @{img="uma";                           f="UMA.Module/Dockerfile"},
  @{img="universal-bridges";             f="UniversalBridges.Service/Dockerfile"},
  @{img="validation";                    f="Validation.Module/Dockerfile"},
  @{img="verify";                        f="Verify.Service/Dockerfile"},
  @{img="watchdog";                      f="Watchdog.Module/Dockerfile"},
  @{img="korenet/cardportal";            f="CardManagementPortal.Module/Dockerfile"},
  @{img="korenet/kma";                   f="KMA.Module/Dockerfile"},
  @{img="deadmanswitch";                 f="DeadManSwitch.Module/Dockerfile"},
  @{img="deploymentorchestrator";        f="DeploymentOrchestrator.Module/Dockerfile"},
  @{img="education";                     f="Education.Module/Dockerfile"},
  @{img="eternaldragon";                 f="EternalDragon.Module/Dockerfile"},
  @{img="eternalgateway";                f="EternalGateway.Module/Dockerfile"},
  @{img="exchangeliquidity";             f="ExchangeLiquidity.Module/Dockerfile"},
  @{img="fastpass";                      f="FastPass.Module/Dockerfile"},
  @{img="flashmint";                     f="FlashMint.Module/Dockerfile"},
  @{img="benjii-allocation";             f="GeneralBenjii.Allocation.Module/Dockerfile"},
  @{img="benjii-commandcenter";          f="GeneralBenjii.CommandCenter.Module/Dockerfile"},
  @{img="genesisblock07";                f="GenesisBlock07.Module/Dockerfile"},
  @{img="gru";                           f="GRU.Module/Dockerfile"},
  @{img="healthcare";                    f="Healthcare.Module/Dockerfile"},
  @{img="ifich";                         f="IFICH.Module/Dockerfile"},
  @{img="kesf";                          f="KESF.Module/Dockerfile"}
)

$ok = @()
$fail = @()
$n = $allMods.Count
$i = 0

foreach ($m in $allMods) {
  $i++
  Write-Host "[$i/$n] Queuing $($m.img) ..."
  $out = az acr build --registry korenetsacr `
    --image "$($m.img):77.7.38" `
    --image "$($m.img):latest" `
    --file $m.f . --no-wait 2>&1
  $match = $out | Select-String "Queued a build with ID: (\S+)"
  if ($match) {
    $rid = $match.Matches[0].Groups[1].Value
    $ok += $rid
    Write-Host "  OK $rid"
  } else {
    $fail += $m.img
    Write-Host "  FAIL: $(($out | Select-Object -Last 1))"
  }
}

Write-Host ""
Write-Host "=== DONE: $($ok.Count) queued, $($fail.Count) failed ==="
if ($fail.Count -gt 0) { Write-Host "FAILED modules: $($fail -join ', ')" }
