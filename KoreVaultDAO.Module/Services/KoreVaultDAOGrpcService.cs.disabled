using Grpc.Core;

namespace KoreVaultDAO.Module.Services;

public class KoreVaultDAOGrpcService : KoreVaultDAOService.KoreVaultDAOServiceBase
{
    private readonly IKoreVaultDAOService _service;

    public KoreVaultDAOGrpcService(IKoreVaultDAOService service)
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
