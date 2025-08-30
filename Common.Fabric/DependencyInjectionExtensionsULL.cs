using Common.Fabric.Compliance;
using Common.Fabric.Crypto;
using Common.Fabric.Payments;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric
{
    public static class DependencyInjectionExtensionsULL
    {
        public static IServiceCollection AddULLPrereqs(this IServiceCollection services, IConfiguration configuration)
        {
            services.AddSingleton<IPQKeyProvider, KyberProviderStub>();
            services.AddSingleton<IKeyRotationPolicy, DefaultKeyRotationPolicy>();
            services.AddSingleton<IKeyManager, KeyManagerStub>();

            services.AddSingleton<IWatchlistService, WatchlistServiceStub>();
            services.AddSingleton<IRwaCalculator, RwaCalculatorStub>();
            services.AddSingleton<ITravelRuleEnvelopeService, TravelRuleEnvelopeServiceStub>();

            services.AddSingleton<ISwiftMapper, SwiftMapperStub>();
            services.AddSingleton<IIso20022Mapper, Iso20022MapperStub>();

            return services;
        }
    }
}
