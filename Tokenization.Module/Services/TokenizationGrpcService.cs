using Grpc.Core;

namespace Tokenization.Module.Services;

public class TokenizationGrpcService : global::Tokenization.Module.TokenizationService.TokenizationServiceBase
{
    private readonly ITokenizationService _service;

    public TokenizationGrpcService(ITokenizationService service)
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
