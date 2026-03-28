using Microsoft.Extensions.DependencyInjection;
using KoreNet.Artifacts.Generators;
using KoreNet.Recognition;
using KoreNet.Sovereign;
using KoreNet.Territorial;
using KoreNet.TreasuryGrant;

namespace KoreNet.Artifacts
{
    /// <summary>
    /// Dependency injection extensions for KoreNet.Artifacts module.
    /// Version: 7777.7.7
    /// </summary>
    public static class DependencyInjection
    {
        /// <summary>
        /// Adds KoreNet Artifacts services to the service collection.
        /// Includes KoreNet.Recognition dependencies.
        /// </summary>
        public static IServiceCollection AddKoreNetArtifacts(this IServiceCollection services)
        {
            services.AddKoreNetRecognition();
            services.AddKoreNetSovereign();
            services.AddKoreNetTerritorial();
            services.AddKoreNetTreasuryGrant();

            services.AddSingleton<ITechnicianPackGenerator, TechnicianPackGenerator>();

            return services;
        }
    }
}
