using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace Tokenization.Module.Services;

public class TokenizationGrpcService : global::Tokenization.Module.TokenizationService.TokenizationServiceBase
{
    private readonly ITokenizationService _service;
    private readonly ILogger<TokenizationGrpcService> _logger;

    public TokenizationGrpcService(ITokenizationService service, ILogger<TokenizationGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }
}
