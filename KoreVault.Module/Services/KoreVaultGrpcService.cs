using Grpc.Core;
using KoreVault.Module;

namespace KoreVault.Module.Services;

public class KoreVaultGrpcService : KoreVaultService.KoreVaultServiceBase
{
    private readonly IKoreVaultService _service;

    public KoreVaultGrpcService(IKoreVaultService service)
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
