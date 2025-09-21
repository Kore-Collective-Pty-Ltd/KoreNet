using System.Threading.Tasks;

namespace Common.Fabric.Clients
{
    public interface IFabricClient
    {
        Task<bool> NotifyDeploymentAsync(string deploymentId, string status, long timestamp, string source);
    }
}
