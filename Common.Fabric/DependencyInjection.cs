using Common.Fabric.Payments;

using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Security;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Common.Fabric.Compliance;
using Common.Fabric.ULL;
using Common.Fabric.Banking;
using Common.Fabric.Validators;
using Common.Fabric.CBDC;
using ConfigManager = Common.Fabric.Configuration;

namespace Common.Fabric
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddCommonFabric(this IServiceCollection services, IConfiguration config)
        {
            services.AddScoped<IEncryptionService, EncryptionService>();
            services.AddScoped<ILickKeyService, LickKeyService>();
            services.AddScoped<ILickSigner, LickSigner>();

            services.AddScoped<Common.Fabric.Configuration.IConfigurationManager, Common.Fabric.Configuration.ConfigurationManager>();
            services.AddScoped<ICISVerificationService, CISVerificationService>();
            services.AddScoped<IRegulatoryComplianceService, RegulatoryComplianceService>();
            services.AddScoped<IULLComplianceBroadcastService, ULLComplianceBroadcastService>();
            services.AddScoped<IStructuredLogger, StructuredLogger>();
            services.AddScoped<IMessageBus, MessageBus>();
            services.AddScoped<IAuditTrail, AuditTrail>();
            services.AddScoped<IKoreIdService, KoreIdService>();
            services.AddScoped<IKoreIdDisplayGenerator, KoreIdDisplayGenerator>();
            services.AddScoped<IVaultBroadcastService, VaultBroadcastService>();

            services.AddScoped<IPolicyEngineService, PolicyEngineService>();
            services.AddScoped<IReconciliationService, ReconciliationService>();
            services.AddScoped<IReportingService, ReportingService>();
            services.AddScoped<ICardZoneService, CardZoneService>();
            services.AddScoped<IEscrowEngineService, EscrowEngineService>();
            services.AddScoped<IConfigMapVaultService, ConfigMapVaultService>();
            services.AddScoped<IConfigMapUpdateService, ConfigMapUpdateService>();
            services.AddScoped<ITransactionDisplayService, TransactionDisplayService>();

            services.AddScoped<IUniversalLickService, UniversalLickService>();
            
            services.AddScoped<IGlobalBankingIntegrationService, GlobalBankingIntegrationService>();
            services.AddScoped<IRegulatoryComplianceEngine, RegulatoryComplianceEngine>();
            services.AddScoped<IAzureGlobalValidatorNetwork, AzureGlobalValidatorNetwork>();
            services.AddScoped<ICBDCIntegrationService, CBDCIntegrationService>();
            
            services.AddScoped<IUniversalLiquidityLedgerService, UniversalLiquidityLedgerService>();
            services.AddScoped<IUniversalSettlementService, UniversalSettlementService>();
            services.AddScoped<IUniversalVisibilityService, UniversalVisibilityService>();
            services.AddScoped<IUniversalPaymentGatewayService, UniversalPaymentGatewayService>();
            services.AddScoped<IUniversalPaymentReconcilerService, UniversalPaymentReconcilerService>();
            services.AddScoped<IEscrowSmartContractService, EscrowSmartContractService>();
            services.AddScoped<IGlobalPaymentEscrowOrchestrator, GlobalPaymentEscrowOrchestrator>();
            services.AddScoped<IComprehensiveSettlementOrchestrator, ComprehensiveSettlementOrchestrator>();
            services.AddScoped<IKIPReportPackPDFService, KIPReportPackPDFService>();

            services.AddScoped<IIso20022MessageMapper, Iso20022MessageMapper>();
            services.AddScoped<IUtxoAccountReconciliationService, UtxoAccountReconciliationService>();
            services.AddScoped<IDualLayerValidatorService, DualLayerValidatorService>();
            services.AddScoped<IUnifiedAuditTrailService, UnifiedAuditTrailService>();
            
            services.AddScoped<UniversalAIOrchestrationService>();
            
            services.AddScoped<ISentinelPersonaService, SentinelPersonaService>();
            services.AddScoped<ISniffSniffService, SniffSniffService>();
            services.AddScoped<IHummingbirdService, HummingbirdService>();
            services.AddScoped<IKoreAIService, KoreAIService>();
            services.AddScoped<IDevinAIService, DevinAIService>();
            services.AddScoped<IMicrosoftFabricService, MicrosoftFabricService>();
            services.AddScoped<IAzureEventGridService, AzureEventGridService>();
            services.AddScoped<ISignalRService, SignalRService>();
            services.AddScoped<INvidiaAIFoundryService, NvidiaAIFoundryService>();
            
            services.AddScoped<IOmniversalIntegrationService, OmniversalIntegrationService>();
            
            services.AddScoped<IPaystackService, PaystackService>();
            services.AddHttpClient("Paystack");

            // services.AddScoped<LickAuthenticationService>();

            return services;
        }
    }
}
