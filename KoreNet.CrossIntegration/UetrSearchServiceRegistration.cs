using KoreNet.Messaging.Abstractions;

namespace KoreNet.CrossIntegration;

/// <summary>
/// Cross-integration DI registration for all UETR search services
/// Every service is wired to EventBus, Graph API, Transaction Store, and cross-service integration
/// </summary>
public static class UetrSearchServiceRegistration
{
    public static IServiceCollection AddAllUetrSearchServices(this IServiceCollection services)
    {
        // KorePulse UETR Search
        services.AddScoped<KorePulse.Module.Services.IKorePulseUetrSearchService, KorePulse.Module.Services.KorePulseUetrSearchService>();

        // KoreValues UETR Search
        services.AddScoped<KoreValues.Module.Services.IKoreValuesUetrSearchService, KoreValues.Module.Services.KoreValuesUetrSearchService>();

        // KoreID UETR Search
        services.AddScoped<KoreID.Module.Services.IKoreIDUetrSearchService, KoreID.Module.Services.KoreIDUetrSearchService>();

        // KoreRouter UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IKoreRouterUetrSearchService, KoreRouter.Module.Services.KoreRouterUetrSearchService>();

        // KoreNow UETR Search
        services.AddScoped<KoreNow.Module.Services.IKoreNowUetrSearchService, KoreNow.Module.Services.KoreNowUetrSearchService>();

        // KoreOrchestrator UETR Search — registered under both the module-local and the
        // shared KoreNet.Messaging abstraction so every consumer's optional
        // IKoreOrchestratorUetrSearchService resolves the local impl in-process.
        services.AddScoped<KoreOrchestrator.Module.Services.KoreOrchestratorUetrSearchService>();
        services.AddScoped<KoreOrchestrator.Module.Services.IKoreOrchestratorUetrSearchService>(sp => sp.GetRequiredService<KoreOrchestrator.Module.Services.KoreOrchestratorUetrSearchService>());
        services.AddScoped<KoreNet.Messaging.Abstractions.IKoreOrchestratorUetrSearchService>(sp => sp.GetRequiredService<KoreOrchestrator.Module.Services.KoreOrchestratorUetrSearchService>());

        // KorePay UETR Search
        services.AddScoped<KorePay.Module.Services.IKorePayUetrSearchService, KorePay.Module.Services.KorePayUetrSearchService>();

        // KoreVault UETR Search
        services.AddScoped<KoreVault.Module.Services.IKoreVaultUetrSearchService, KoreVault.Module.Services.KoreVaultUetrSearchService>();

        // KoreBridge UETR Search
        services.AddScoped<KoreBridge.Module.Services.IKoreBridgeUetrSearchService, KoreBridge.Module.Services.KoreBridgeUetrSearchService>();

        // KoreCard UETR Search
        services.AddScoped<KoreCard.Module.Services.IKoreCardUetrSearchService, KoreCard.Module.Services.KoreCardUetrSearchService>();

        // KoreExchange UETR Search
        services.AddScoped<KoreExchange.Module.Services.IKoreExchangeUetrSearchService, KoreExchange.Module.Services.KoreExchangeUetrSearchService>();

        // KoreSettlement UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IKoreSettlementUetrSearchService, KoreSettlement.Module.Services.KoreSettlementUetrSearchService>();

        // KoreLedger UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IKoreLedgerUetrSearchService, KoreLedger.Module.Services.KoreLedgerUetrSearchService>();

        // KoreMesh UETR Search
        services.AddScoped<KoreMesh.Module.Services.IKoreMeshUetrSearchService, KoreMesh.Module.Services.KoreMeshUetrSearchService>();

        // Sentinel UETR Search
        services.AddScoped<Sentinel.Module.Services.ISentinelUetrSearchService, Sentinel.Module.Services.SentinelUetrSearchService>();

        // Watchdog UETR Search
        services.AddScoped<Watchdog.Module.Services.IWatchdogUetrSearchService, Watchdog.Module.Services.WatchdogUetrSearchService>();

        // KoreISO UETR Search
        services.AddScoped<KoreISO20022.Module.Services.IKoreISOUetrSearchService, KoreISO20022.Module.Services.KoreISOUetrSearchService>();

        // Treasury UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.ITreasuryUetrSearchService, Treasury.Module.Services.TreasuryUetrSearchService>();

        // KORS UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IKORSUetrSearchService, KORS.GoLive.Module.Services.KORSUetrSearchService>();

        // KoreNation UETR Search
        services.AddScoped<KoreNation.Module.Services.IKoreNationUetrSearchService, KoreNation.Module.Services.KoreNationUetrSearchService>();

        // KoreTunnel UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IKoreTunnelUetrSearchService, KoreTunnel.Module.Services.KoreTunnelUetrSearchService>();

        // KoreGlobal UETR Search
        services.AddScoped<KoreGlobal.Module.Services.IKoreGlobalUetrSearchService, KoreGlobal.Module.Services.KoreGlobalUetrSearchService>();

        // KoreAudit UETR Search
        services.AddScoped<KoreAudit.Module.Services.IKoreAuditUetrSearchService, KoreAudit.Module.Services.KoreAuditUetrSearchService>();

        // KoreQuantum UETR Search
        services.AddScoped<KoreQuantum.Module.Services.IKoreQuantumUetrSearchService, KoreQuantum.Module.Services.KoreQuantumUetrSearchService>();

        // KoreSafe UETR Search
        services.AddScoped<KoreSafe.Module.Services.IKoreSafeUetrSearchService, KoreSafe.Module.Services.KoreSafeUetrSearchService>();

        // GlobalMesh UETR Search
        services.AddScoped<GlobalMesh.Module.Services.IGlobalMeshUetrSearchService, GlobalMesh.Module.Services.GlobalMeshUetrSearchService>();

        // LICK UETR Search
        services.AddScoped<LICK.Module.Services.ILICKUetrSearchService, LICK.Module.Services.LICKUetrSearchService>();

        // PaymentReconciliation UETR Search
        services.AddScoped<PaymentReconciliation.Module.Services.IPaymentReconciliationUetrSearchService, PaymentReconciliation.Module.Services.PaymentReconciliationUetrSearchService>();

        // PaymentFinality UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IPaymentFinalityUetrSearchService, PaymentFinality.Module.Services.PaymentFinalityUetrSearchService>();

        // RailSync UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IRailSyncUetrSearchService, RailSync.Module.Services.RailSyncUetrSearchService>();

        // KorePassport UETR Search
        services.AddScoped<KorePassport.Module.Services.IKorePassportUetrSearchService, KorePassport.Module.Services.KorePassportUetrSearchService>();

        // KoreGuard UETR Search
        services.AddScoped<KoreGuard.Module.Services.IKoreGuardUetrSearchService, KoreGuard.Module.Services.KoreGuardUetrSearchService>();

        // Escrow UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IEscrowUetrSearchService, Escrow.Module.Services.EscrowUetrSearchService>();

        // ULL UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IULLUetrSearchService, ULL.Module.Services.ULLUetrSearchService>();

        // KoreSwiftNet UETR Search
        services.AddScoped<KoreSwiftNet.Module.Services.IKoreSwiftNetUetrSearchService, KoreSwiftNet.Module.Services.KoreSwiftNetUetrSearchService>();

        // SmartContracts UETR Search
        services.AddScoped<SmartContracts.Module.Services.ISmartContractsUetrSearchService, SmartContracts.Module.Services.SmartContractsUetrSearchService>();

        // Stablecoin UETR Search
        services.AddScoped<KoreNet.Messaging.Abstractions.IStablecoinUetrSearchService, Stablecoin.Module.Services.StablecoinUetrSearchService>();

        // OmniView UETR Search
        services.AddScoped<OmniView.Module.Services.IOmniViewUetrSearchService, OmniView.Module.Services.OmniViewUetrSearchService>();

        // KoreOrch UETR Search
        services.AddScoped<KoreOrch.Module.Services.IKoreOrchUetrSearchService, KoreOrch.Module.Services.KoreOrchUetrSearchService>();

        // FX UETR Search
        services.AddScoped<FX.Module.Services.IFXUetrSearchService, FX.Module.Services.FXUetrSearchService>();

        // OnOffRamp UETR Search
        services.AddScoped<OnOffRamp.Module.Services.IOnOffRampUetrSearchService, OnOffRamp.Module.Services.OnOffRampUetrSearchService>();

        // GSSC UETR Search
        services.AddScoped<GSSC.Module.Services.IGSSCUetrSearchService, GSSC.Module.Services.GSSCUetrSearchService>();

        // PayBlockX UETR Search
        services.AddScoped<PayBlockX.Module.Services.IPayBlockXUetrSearchService, PayBlockX.Module.Services.PayBlockXUetrSearchService>();

        // PayLocksX UETR Search
        services.AddScoped<PayLocksX.Module.Services.IPayLocksXUetrSearchService, PayLocksX.Module.Services.PayLocksXUetrSearchService>();

        // Sahara UETR Search
        services.AddScoped<Sahara.Module.Services.ISaharaUetrSearchService, Sahara.Module.Services.SaharaUetrSearchService>();

        // KorePayX UETR Search
        services.AddScoped<KorePayX.Module.Services.IKorePayXUetrSearchService, KorePayX.Module.Services.KorePayXUetrSearchService>();

        // KoreTradeX UETR Search
        services.AddScoped<KoreTradeX.Module.Services.IKoreTradeXUetrSearchService, KoreTradeX.Module.Services.KoreTradeXUetrSearchService>();

        // KoreDex UETR Search
        services.AddScoped<KoreDex.Module.Services.IKoreDexUetrSearchService, KoreDex.Module.Services.KoreDexUetrSearchService>();

        // KoreNext UETR Search
        services.AddScoped<KoreNext.Module.Services.IKoreNextUetrSearchService, KoreNext.Module.Services.KoreNextUetrSearchService>();

        // KoreTreasury UETR Search
        services.AddScoped<KoreTreasury.Module.Services.IKoreTreasuryUetrSearchService, KoreTreasury.Module.Services.KoreTreasuryUetrSearchService>();

        // KoreOps UETR Search
        services.AddScoped<KoreOps.Module.Services.IKoreOpsUetrSearchService, KoreOps.Module.Services.KoreOpsUetrSearchService>();

        // KoreChainSearch UETR Search
        services.AddScoped<KoreChain.Module.Services.IKoreChainSearchUetrSearchService, KoreChain.Module.Services.KoreChainSearchUetrSearchService>();

        // GBCC UETR Search
        services.AddScoped<GBCC.Module.Services.IGBCCUetrSearchService, GBCC.Module.Services.GBCCUetrSearchService>();

        // SatelliteMesh UETR Search
        services.AddScoped<SatelliteMesh.Module.Services.ISatelliteMeshUetrSearchService, SatelliteMesh.Module.Services.SatelliteMeshUetrSearchService>();

        // KoreReconcile UETR Search
        services.AddScoped<KoreReconcile.Module.Services.IKoreReconcileUetrSearchService, KoreReconcile.Module.Services.KoreReconcileUetrSearchService>();

        // KoreRecognition UETR Search
        services.AddScoped<KoreRecognition.Module.Services.IKoreRecognitionUetrSearchService, KoreRecognition.Module.Services.KoreRecognitionUetrSearchService>();

        // KESF UETR Search
        services.AddScoped<KESF.Module.Services.IKESFUetrSearchService, KESF.Module.Services.KESFUetrSearchService>();

        return services;
    }
}
