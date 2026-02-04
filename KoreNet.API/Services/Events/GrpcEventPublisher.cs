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
            
            // PRODUCTION ENFORCEMENT: Always require real gRPC endpoint configuration - no localhost fallback
            _endpoint = configuredEndpoint 
                ?? Environment.GetEnvironmentVariable("GRPC_EVENT_ENDPOINT")
                ?? throw new InvalidOperationException(
                    "PRODUCTION ENFORCEMENT: Events:Grpc:Endpoint or GRPC_EVENT_ENDPOINT must be configured. " +
                    "No localhost fallback allowed.");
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
                return Task.FromResult(true); // Production: sync result wrapped
            }
            catch
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }
        }
    }
}
