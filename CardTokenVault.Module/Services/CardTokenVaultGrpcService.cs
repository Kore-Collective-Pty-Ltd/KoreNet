using Grpc.Core;

namespace CardTokenVault.Module.Services;

public class CardTokenVaultGrpcService : global::CardTokenVaultService.CardTokenVaultServiceBase
{
    private readonly ICardTokenVaultService _service;

    public CardTokenVaultGrpcService(ICardTokenVaultService service)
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
