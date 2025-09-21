using System;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Common.Fabric.Clients;
using KoreNet.Fabric;

namespace Common.Fabric.Clients
{
    public class FabricGrpcClient : IFabricClient, IDisposable
    {
        private readonly KoreFabric.KoreFabricClient _client;
        private readonly GrpcChannel _channel;

        public FabricGrpcClient(string address)
        {
            _channel = GrpcChannel.ForAddress(address);
            _client = new KoreFabric.KoreFabricClient(_channel);
        }

        public async Task<bool> NotifyDeploymentAsync(string deploymentId, string status, long timestamp, string source)
        {
            var req = new DeploymentNotificationRequest
            {
                DeploymentId = deploymentId,
                Status = status,
                Timestamp = timestamp,
                Source = source
            };

            var res = await _client.NotifyDeploymentAsync(req);
            return res.Success;
        }

        public void Dispose()
        {
            _channel?.Dispose();
        }
    }
}
