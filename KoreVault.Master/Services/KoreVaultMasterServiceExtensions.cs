using Microsoft.Extensions.DependencyInjection;
using KoreVault.Master.Services;

namespace KoreVault.Master.Extensions
{
    public static class KoreVaultMasterServiceExtensions
    {
        public static IServiceCollection AddKoreVaultMasterServices(this IServiceCollection services)
        {
            services.AddScoped<IKoreVaultMasterService, KoreVaultMasterService>();
            services.AddScoped<ISwiftMT103ProcessingService, SwiftMT103ProcessingService>();
            services.AddScoped<IQuantumKeyRotationService, QuantumKeyRotationService>();
            services.AddScoped<ICrossVaultArbitrageService, CrossVaultArbitrageService>();

            return services;
        }
    }
}
