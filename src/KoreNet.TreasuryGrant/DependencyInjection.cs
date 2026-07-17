using Microsoft.Extensions.DependencyInjection;
using KoreNet.TreasuryGrant.Engines;

namespace KoreNet.TreasuryGrant
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddKoreNetTreasuryGrant(this IServiceCollection services)
        {
            services.AddSingleton<IDevelopmentGrantEngine, DevelopmentGrantEngine>();
            services.AddSingleton<IAllocationSegmentationEngine, AllocationSegmentationEngine>();
            services.AddSingleton<ICostOfCapitalEngine, CostOfCapitalEngine>();

            return services;
        }
    }
}
