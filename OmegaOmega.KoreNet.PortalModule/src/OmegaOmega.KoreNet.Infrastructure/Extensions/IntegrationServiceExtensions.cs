using System;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using OmegaOmega.KoreNet.Infrastructure.Services.Integration;
using OmegaOmega.KoreNet.Infrastructure.Hubs;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Extensions
{
    public static class IntegrationServiceExtensions
    {
        public static IServiceCollection AddKoreNetIntegration(this IServiceCollection services, IConfiguration configuration)
        {
            services.Configure<KoreNetOptions>(configuration.GetSection("KoreNet"));
            
            var apiBaseUrl = configuration.GetValue<string>("KoreNet:ApiBaseUrl") 
                ?? Environment.GetEnvironmentVariable("KORENET_API_URL") 
                ?? "https://api.korenet.cloud/api/v1";

            services.AddHttpClient<IKoreNetApiClient, KoreNetApiClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<IUniversalVisibilityClient, UniversalVisibilityClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<IEscrowSmartContractClient, EscrowSmartContractClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<IKoreOrchestratorClient, KoreOrchestratorClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(60);
            });

            services.AddHttpClient<IGlobalMeshClient, GlobalMeshClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<IKorePulseClient, KorePulseClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<IKoreGuardClient, KoreGuardClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<IULLClient, ULLClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<ICryptoHostClient, CryptoHostClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(60);
            });

            services.AddHttpClient<IKoreIDClient, KoreIDClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<IAIPersonasClient, AIPersonasClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(120);
            });

            services.AddHttpClient<ICronjobsClient, CronjobsClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient<IKoreOpsClient, KoreOpsClient>(client =>
            {
                client.BaseAddress = new Uri(apiBaseUrl);
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddSingleton<IKoreNetHubService, KoreNetHubService>();

            return services;
        }

        public static IServiceCollection AddKoreNetSignalR(this IServiceCollection services)
        {
            services.AddSignalR(options =>
            {
                options.EnableDetailedErrors = true;
                options.MaximumReceiveMessageSize = 102400;
                options.StreamBufferCapacity = 10;
                options.KeepAliveInterval = TimeSpan.FromSeconds(15);
                options.ClientTimeoutInterval = TimeSpan.FromSeconds(30);
            });

            return services;
        }
    }
}
