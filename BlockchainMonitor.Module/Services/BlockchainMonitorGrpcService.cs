using Grpc.Core;
using BlockchainMonitor.Module;

namespace BlockchainMonitor.Module.Services;

public class BlockchainMonitorGrpcService : global::BlockchainMonitor.Module.BlockchainMonitorService.BlockchainMonitorServiceBase
{
    private readonly IBlockchainMonitorService _service;

    public BlockchainMonitorGrpcService(IBlockchainMonitorService service)
    {
        _service = service;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var health = await _service.GetHealthAsync();
        return new HealthResponse
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Timestamp = health.Timestamp.ToString("O")
        };
    }
}
