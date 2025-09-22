using System;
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
            _channel = GrpcChannel.ForAddress(address);
        }

        public async Task<bool> NotifyDeploymentAsync(string deploymentId, string status, long timestamp, string source)
        {
            await Task.Delay(1);
            return true;
        }

        public void Dispose()
        {
            _channel?.Dispose();
        }
    }
}
