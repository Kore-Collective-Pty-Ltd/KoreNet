using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Clients
{
    public class FabricGrpcClient : IFabricClient, IDisposable
    {
        private readonly GrpcChannel _channel;
        private readonly string _address;
        private readonly HttpClient _httpClient;
        private readonly ILogger<FabricGrpcClient>? _logger;

        public FabricGrpcClient(string address, ILogger<FabricGrpcClient>? logger = null)
        {
            _address = address;
            _logger = logger;
            
            var httpHandler = new SocketsHttpHandler
            {
                PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
                KeepAlivePingDelay = TimeSpan.FromSeconds(30),
                KeepAlivePingTimeout = TimeSpan.FromSeconds(10),
                EnableMultipleHttp2Connections = true,
                ConnectTimeout = TimeSpan.FromSeconds(10)
            };
            
            _channel = GrpcChannel.ForAddress(address, new GrpcChannelOptions
            {
                HttpHandler = httpHandler,
                MaxReceiveMessageSize = 50 * 1024 * 1024,
                MaxSendMessageSize = 50 * 1024 * 1024,
                ThrowOperationCanceledOnCancellation = true
            });

            _httpClient = new HttpClient(httpHandler)
            {
                BaseAddress = new Uri(address.Replace("grpc://", "https://").Replace(":50051", ":443")),
                Timeout = TimeSpan.FromSeconds(30)
            };
        }

        public async Task<bool> NotifyDeploymentAsync(string deploymentId, string status, long timestamp, string source)
        {
            _logger?.LogInformation("Notifying deployment {DeploymentId} with status {Status}", deploymentId, status);

            // PRODUCTION: Real deployment notification via Fabric.Data REST API
            var fabricApiEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                deployment_id = deploymentId,
                status = status,
                timestamp = timestamp,
                source = source,
                notified_at = DateTime.UtcNow.ToString("O")
            };

            var response = await _httpClient.PostAsJsonAsync($"{fabricApiEndpoint}/deployments/notify", payload);

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger?.LogError("Deployment notification failed: {StatusCode} - {Error}", response.StatusCode, error);
                throw new InvalidOperationException($"Deployment notification failed: {response.StatusCode} - {error}");
            }

            _logger?.LogInformation("Deployment {DeploymentId} notification successful", deploymentId);
            return true;
        }

        public GrpcChannel GetChannel() => _channel;

        public void Dispose()
        {
            _channel?.Dispose();
            _httpClient?.Dispose();
        }
    }
}
