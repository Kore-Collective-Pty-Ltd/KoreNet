using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
namespace KoreNet.Data
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddKoreNetData(this IServiceCollection services, IConfiguration cfg)
        {
            services.AddGrpcClient<Fabric.Data.Protos.FabricData.FabricDataClient>(o =>
                o.Address = new Uri(cfg["FabricData:Endpoint"]));

            services.AddScoped<IVaultHandler, VaultHandler>();
            services.AddScoped<IIdentityHandler, IdentityHandler>();
            services.AddScoped<IValuesHandler, ValuesHandler>();
            services.AddScoped<ISequenceHandler, SequenceHandler>();
            return services;
        }
    }
}
