<<<<<<< HEAD
using Common.Fabric.Compliance;
using Common.Fabric.Crypto;
using Common.Fabric.Payments;
using Common.Fabric.Consensus;
||||||| parent of 099f1439 (feat(ull): wire compliance/payments PQ stubs in DI; add KeyManagerStub implementing IKeyManager; register adapters)
=======
using Common.Fabric.Compliance;
using Common.Fabric.Crypto;
using Common.Fabric.Payments;
using Common.Fabric.ULL;
>>>>>>> 099f1439 (feat(ull): wire compliance/payments PQ stubs in DI; add KeyManagerStub implementing IKeyManager; register adapters)
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Security;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using ConfigManager = Common.Fabric.Configuration;

namespace Common.Fabric
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddCommonFabric(this IServiceCollection services, IConfiguration config)
        {
            services.AddScoped<IEncryptionService, EncryptionService>();
            services.AddScoped<IAuthenticationService, AuthenticationService>();
            services.AddScoped<ILICKKeyService, LICKKeyService>();

            services.AddScoped<Common.Fabric.Configuration.IConfigurationManager, Common.Fabric.Configuration.ConfigurationManager>();
            services.AddScoped<IRegulatoryComplianceService, RegulatoryComplianceService>();
            services.AddScoped<IStructuredLogger, StructuredLogger>();
            services.AddScoped<IMessageBus, MessageBus>();
            services.AddScoped<IAuditTrail, AuditTrail>();
            services.AddScoped<IKoreIdService, KoreIdService>();
            services.AddScoped<IKoreIdDisplayGenerator, KoreIdDisplayGenerator>();

            services.AddScoped<IPolicyEngineService, PolicyEngineService>();
            services.AddScoped<IReconciliationService, ReconciliationService>();
            services.AddScoped<IReportingService, ReportingService>();
            services.AddScoped<ICardZoneService, CardZoneService>();
            services.AddScoped<IEscrowEngineService, EscrowEngineService>();
            services.AddScoped<IConfigMapVaultService, ConfigMapVaultService>();
            services.AddScoped<IConfigMapUpdateService, ConfigMapUpdateService>();

<<<<<<< HEAD
<<<<<<< HEAD
            services.AddSingleton<IPQKeyProvider, KyberProviderStub>();
            services.AddSingleton<IKeyRotationPolicy, DefaultKeyRotationPolicy>();
            services.AddSingleton<IKeyManager, KeyManagerStub>();

            services.AddSingleton<IWatchlistService, WatchlistServiceStub>();
            services.AddSingleton<IRwaCalculator, RwaCalculatorStub>();
            services.AddSingleton<ITravelRuleEnvelopeService, TravelRuleEnvelopeServiceStub>();

            services.AddSingleton<ISwiftMapper, SwiftMapperStub>();
            services.AddSingleton<IIso20022Mapper, Iso20022MapperStub>();

            services.AddSingleton<IConsensusService, ConsensusServiceStub>();


||||||| parent of 099f1439 (feat(ull): wire compliance/payments PQ stubs in DI; add KeyManagerStub implementing IKeyManager; register adapters)
=======
            services.AddSingleton<IPQKeyProvider, KyberProviderStub>();
            services.AddSingleton<IKeyRotationPolicy, DefaultKeyRotationPolicy>();

            services.AddSingleton<IWatchlistService, WatchlistServiceStub>();
            services.AddSingleton<IRwaCalculator, RwaCalculatorStub>();
            services.AddSingleton<ITravelRuleEnvelopeService, TravelRuleEnvelopeServiceStub>();

            services.AddSingleton<ISwiftMapper, SwiftMapperStub>();
            services.AddSingleton<IIso20022Mapper, Iso20022MapperStub>();

>>>>>>> 099f1439 (feat(ull): wire compliance/payments PQ stubs in DI; add KeyManagerStub implementing IKeyManager; register adapters)
            return services;
        }
    }
}
