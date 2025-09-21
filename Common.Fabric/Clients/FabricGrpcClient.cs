using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Clients
{
    public class FabricGrpcClient : IFabricClient, IDisposable
    {
        private readonly ILogger<FabricGrpcClient> _logger;

        public FabricGrpcClient(ILogger<FabricGrpcClient> logger)
        {
            _logger = logger;
        }

        public async Task<bool> NotifyDeploymentAsync(string deploymentId, string status, long timestamp, string source)
        {
            _logger.LogInformation("NotifyDeploymentAsync called for deployment {DeploymentId} with status {Status}", deploymentId, status);
            await Task.Delay(1);
            return true;
        }

        public void Dispose()
        {
        }
    }
}
