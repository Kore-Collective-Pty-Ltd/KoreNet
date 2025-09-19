using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using KoreNet.Data.Handlers;
using System;
using static Fabric.Data.Protos.FabricData;
using Grpc.Net.Client;
using System.Net.Http;


namespace KoreNet.Data
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddKoreNetData(this IServiceCollection services, IConfiguration cfg)
        {
            // TODO: Review this registration — prefer centralized Fabric client factory and secure channel options.
            //       Ensure mTLS or JWT is used for internal gRPC; avoid creating ad-hoc HttpClientHandlers across services.
            services.AddSingleton<FabricDataClient>(sp =>
            {
                var fabricEndpoint = cfg["FabricData:Endpoint"] ?? "https://fabric.korenet.cloud";
                var httpHandler = new HttpClientHandler();
                var channel = GrpcChannel.ForAddress(fabricEndpoint, new GrpcChannelOptions
                {
                    HttpHandler = httpHandler,
                    HttpVersion = System.Net.HttpVersion.Version20,
                    ThrowOperationCanceledOnCancellation = true
                });
                return new FabricDataClient(channel);
            });

            services.AddScoped<Handlers.IVaultHandler, Handlers.VaultHandler>();
            services.AddScoped<IValuesHandler, ValuesHandler>();
            services.AddScoped<ISequenceHandler, SequenceHandler>();
            return services;
        }
    }
}
