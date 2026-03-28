using Microsoft.Extensions.DependencyInjection;
using KoreNet.Recognition.Engines;

namespace KoreNet.Recognition
{
    /// <summary>
    /// Dependency injection extensions for KoreNet.Recognition module.
    /// Version: 7777.7.7
    /// </summary>
    public static class DependencyInjection
    {
        /// <summary>
        /// Adds KoreNet Recognition Engine services to the service collection.
        /// </summary>
        public static IServiceCollection AddKoreNetRecognition(this IServiceCollection services)
        {
            services.AddSingleton<ILedgerMappingEngine, LedgerMappingEngine>();
            services.AddSingleton<IOpsPostingInstructionGenerator, OpsPostingInstructionGenerator>();
            services.AddSingleton<IMtEquivalentNarrativeGenerator, MtEquivalentNarrativeGenerator>();

            return services;
        }
    }
}
