using System;
using System.Net.Http;
using System.Threading.Tasks;
using Grpc.Net.Client;

namespace Common.Fabric.Clients
{
    public class FabricGrpcClient : IFabricClient, IDisposable
    {
        private readonly GrpcChannel _channel;
        private readonly string _address;

        public FabricGrpcClient(string address)
        {
            _address = address;
            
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
        }

        public async Task<bool> NotifyDeploymentAsync(string deploymentId, string status, long timestamp, string source)
        {
            await Task.CompletedTask;
            // PRODUCTION: Deployment notification requires real gRPC service call to Fabric.Data
            throw new InvalidOperationException(
                $"Deployment notification for '{deploymentId}' requires real gRPC service call to Fabric.Data. " +
                "No simulated true results allowed in production.");
        }

        public void Dispose()
        {
            _channel?.Dispose();
        }
    }
}
