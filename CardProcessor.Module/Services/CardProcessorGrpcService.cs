using Grpc.Core;

namespace CardProcessor.Module.Services;

public class CardProcessorGrpcService : global::CardProcessorService.CardProcessorServiceBase
{
    private readonly ICardProcessorService _service;

    public CardProcessorGrpcService(ICardProcessorService service)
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
