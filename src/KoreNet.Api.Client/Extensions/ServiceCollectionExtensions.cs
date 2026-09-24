using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;
using KoreNet.Configuration;
using KoreNet.Services;
using KoreNet.HealthChecks;
using KoreNet.Api.Client.Abstractions;
using KoreNet.Api.Client.Configuration;
using KoreNet.Api.Client.Services;
using KoreNet.Api.Client.Whitelist;
using KoreNet.Api.Client.Providers;

namespace KoreNet.Extensions
{
    public static class ServiceCollectionExtensions
    {
        /// <summary>
        /// Adds KoreNet API services to the dependency injection container
        /// </summary>
        public static IServiceCollection AddKoreNetApi(
            this IServiceCollection services, 
            IConfiguration configuration)
        {
            // Configure KoreNet API settings
            services.Configure<KoreNetApiConfiguration>(
                configuration.GetSection("KoreNetProduction"));

            // Register HTTP client with certificate authentication
            services.AddHttpClient<IKoreNetApiClient, KoreNetApiClient>((serviceProvider, client) =>
            {
                var config = serviceProvider.GetRequiredService<IOptions<KoreNetApiConfiguration>>().Value;
                
                // Set default headers
                client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-Client/1.0");
                client.DefaultRequestHeaders.Add("Accept", "application/json");
                
                // Configure timeout
                client.Timeout = TimeSpan.FromSeconds(config.Timeout.DefaultTimeoutSeconds);
            })
            .ConfigurePrimaryHttpMessageHandler(serviceProvider =>
            {
                var config = serviceProvider.GetRequiredService<IOptions<KoreNetApiConfiguration>>().Value;
                var handler = new HttpClientHandler();
                
                if (config.Authentication.Type == "ClientCertificate")
                {
                    // Certificate will be added by the KoreNetApiClient
                    handler.ClientCertificateOptions = ClientCertificateOption.Manual;
                }
                
                return handler;
            });

            // Register health check services
            services.AddHealthChecks()
                .AddCheck<KoreNetHealthCheck>("korenet-apis");

            return services;
        }

        /// <summary>
        /// Registers the sovereign LICK USDT extraction client, whitelist, and default provider stubs.
        /// </summary>
        public static IServiceCollection AddLickExtractionClient(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.Configure<LickExtractionClientOptions>(
                configuration.GetSection(LickExtractionClientOptions.SectionName));

            services.Configure<LickExtractionProviderOptions>(
                configuration.GetSection(LickExtractionProviderOptions.SectionName));

            services.AddSingleton<IWhitelistService, ConfiguredWhitelistService>();
            services.AddSingleton<IJwtProvider, EnvironmentVariableJwtProvider>();
            services.AddSingleton<ILickEnvelopeProvider, SovereignLickEnvelopeProvider>();

            services.AddHttpClient<ILickExtractionClient, LickExtractionClient>((sp, client) =>
            {
                var options = sp.GetRequiredService<IOptions<LickExtractionClientOptions>>().Value;
                client.Timeout = TimeSpan.FromSeconds(options.RequestTimeoutSeconds);
                client.DefaultRequestHeaders.Accept.ParseAdd("application/json");
            });

            return services;
        }

        /// <summary>
        /// Adds KoreNet API services with custom configuration
        /// </summary>
        public static IServiceCollection AddKoreNetApi(
            this IServiceCollection services,
            Action<KoreNetApiConfiguration> configureOptions)
        {
            services.Configure(configureOptions);
            
            services.AddHttpClient<IKoreNetApiClient, KoreNetApiClient>();
            services.AddHealthChecks().AddCheck<KoreNetHealthCheck>("korenet-apis");
            
            return services;
        }
    }
}

namespace KoreNet.HealthChecks
{
    public class KoreNetHealthCheck : IHealthCheck
    {
        private readonly IKoreNetApiClient _apiClient;
        private readonly KoreNetApiConfiguration _config;
        private readonly ILogger<KoreNetHealthCheck> _logger;

        public KoreNetHealthCheck(
            IKoreNetApiClient apiClient,
            IOptions<KoreNetApiConfiguration> config,
            ILogger<KoreNetHealthCheck> logger)
        {
            _apiClient = apiClient;
            _config = config.Value;
            _logger = logger;
        }

        public async Task<HealthCheckResult> CheckHealthAsync(
            HealthCheckContext context, 
            CancellationToken cancellationToken = default)
        {
            var healthData = new Dictionary<string, object>();
            var services = new[] { "keymanagement", "authentication", "identity", "lickverification", "openbanking" };
            
            var healthyServices = 0;
            var totalServices = services.Length;

            foreach (var service in services)
            {
                try
                {
                    var isHealthy = await _apiClient.HealthCheckAsync(service, cancellationToken);
                    healthData[service] = isHealthy ? "Healthy" : "Unhealthy";
                    
                    if (isHealthy)
                        healthyServices++;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Health check failed for {Service}", service);
                    healthData[service] = $"Error: {ex.Message}";
                }
            }

            healthData["healthy_services"] = healthyServices;
            healthData["total_services"] = totalServices;
            healthData["health_percentage"] = (double)healthyServices / totalServices * 100;

            if (healthyServices == totalServices)
            {
                return HealthCheckResult.Healthy(
                    "All KoreNet APIs are healthy", 
                    healthData);
            }
            else if (healthyServices > 0)
            {
                return HealthCheckResult.Degraded(
                    $"{healthyServices}/{totalServices} KoreNet APIs are healthy", 
                    data: healthData);
            }
            else
            {
                return HealthCheckResult.Unhealthy(
                    "All KoreNet APIs are unhealthy", 
                    data: healthData);
            }
        }
    }
}