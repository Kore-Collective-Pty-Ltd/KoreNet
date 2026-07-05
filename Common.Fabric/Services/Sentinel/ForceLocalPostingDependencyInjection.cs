using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric.Services.Sentinel
{
    /// <summary>
    /// Dependency injection extensions for FORCE_LOCAL_POSTING_EXECUTION Sentinel action.
    /// </summary>
    public static class ForceLocalPostingDependencyInjection
    {
        /// <summary>
        /// Adds FORCE_LOCAL_POSTING_EXECUTION services to the service collection.
        /// </summary>
        public static IServiceCollection AddForceLocalPostingServices(this IServiceCollection services)
        {
            services.AddScoped<IForceLocalPostingService, ForceLocalPostingService>();
            return services;
        }
    }
}
