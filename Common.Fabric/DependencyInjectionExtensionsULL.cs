using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric
{
    public static class DependencyInjectionExtensionsULL
    {
        public static IServiceCollection AddULLPrereqs(this IServiceCollection services, IConfiguration configuration)
        {
            services.AddCommonFabric(configuration);
            return services;
        }
    }

}
