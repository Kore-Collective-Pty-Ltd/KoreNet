using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using KoreNet.Data.Handlers;
using System;
using Fabric.Data.Protos;
using KoreNet.API.Handlers;

namespace KoreNet.Data
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddKoreNetData(this IServiceCollection services, IConfiguration cfg)
        {
            services.AddGrpcClient<FabricData.FabricDataClient>(o => o.Address = new Uri(cfg["FabricData:Endpoint"]));

            services.AddScoped<Handlers.IVaultHandler, Handlers.VaultHandler>();
            services.AddScoped<IIdentityHandler, IdentityHandler>();
            services.AddScoped<IValuesHandler, ValuesHandler>();
            services.AddScoped<ISequenceHandler, SequenceHandler>();
            return services;
        }
    }
}
