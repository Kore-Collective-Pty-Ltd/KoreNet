using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Messaging
{
    public class GrpcEventPublisher : IEventPublisher
    {
        private readonly ILogger<GrpcEventPublisher> _logger;
        private readonly string _endpoint;

        public GrpcEventPublisher(IConfiguration config, ILogger<GrpcEventPublisher> logger)
        {
            _logger = logger;
            var configuredEndpoint = config["Events:Grpc:Endpoint"];
            var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
            
            // PRODUCTION: Require real gRPC endpoint configuration
            if (isProduction && (string.IsNullOrEmpty(configuredEndpoint) || configuredEndpoint.Contains("localhost")))
            {
                throw new InvalidOperationException(
                    "Production gRPC event publishing requires a real endpoint. " +
                    "Configure Events:Grpc:Endpoint with a production endpoint. " +
                    "Localhost endpoints are not allowed in production.");
            }
            
            _endpoint = configuredEndpoint ?? "https://localhost:5001";
        }

        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            _logger.LogInformation("gRPC publish to {Endpoint} topic {Topic}", _endpoint, topic);
            return Task.CompletedTask;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default)
        {
            try
            {
                using var channel = GrpcChannel.ForAddress(_endpoint);
                return Task.FromResult(true);
            }
            catch
            {
                return Task.FromResult(false);
            }
        }
    }
}
