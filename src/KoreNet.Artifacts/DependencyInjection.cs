using Microsoft.Extensions.DependencyInjection;
using KoreNet.Artifacts.Generators;
using KoreNet.Recognition;

namespace KoreNet.Artifacts
{
    /// <summary>
    /// Dependency injection extensions for KoreNet.Artifacts module.
    /// Version: 7.7.7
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

            services.AddSingleton<ITechnicianPackGenerator, TechnicianPackGenerator>();

            return services;
        }
    }
}
