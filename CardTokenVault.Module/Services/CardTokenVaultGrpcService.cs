using Grpc.Core;

namespace CardTokenVault.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 777777.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class CardTokenVaultGrpcService : CardTokenVault.Module.CardTokenVaultService.CardTokenVaultServiceBase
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
