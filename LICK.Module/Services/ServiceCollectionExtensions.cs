using Common.Fabric.Configuration;
using LICK.Module.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace LICK.Module.Services
{
    public static class ServiceCollectionExtensions
    {
        public static IServiceCollection AddUllServices(this IServiceCollection services, IConfiguration configuration)
        {
            services.Configure<ULLSettings>(configuration.GetSection("ULL"));
            services.AddSingleton<IConsensusGammaProvider, DefaultConsensusGammaProvider>();
            services.AddSingleton<IQuantumComplianceSigmaProvider, DefaultQuantumComplianceSigmaProvider>();
            services.AddSingleton<IULLLiquidityEngine, ULLLiquidityEngine>();
            services.AddSingleton<IULLAggregationOperators, ULLAggregationOperators>();
            services.AddSingleton<IGyroRebalancer, GyroRebalancer>();
            return services;
        }
    }
}
