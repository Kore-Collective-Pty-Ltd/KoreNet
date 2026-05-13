using Grpc.Core;
using Microsoft.Extensions.Logging;
using static BitcoinService.Module.BitcoinServiceService;

namespace BitcoinService.Module.Services;

public class BitcoinServiceGrpcService : BitcoinServiceServiceBase
{
    private readonly IBitcoinServiceService _service;
    private readonly ILogger<BitcoinServiceGrpcService> _logger;

    public BitcoinServiceGrpcService(IBitcoinServiceService service, ILogger<BitcoinServiceGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try
        {
            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version ?? "7.7.7",
                Timestamp = DateTime.UtcNow.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    };
    }
}
