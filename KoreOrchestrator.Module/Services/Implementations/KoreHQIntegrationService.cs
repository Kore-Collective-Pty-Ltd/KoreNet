using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreHQIntegrationService : FabricIntegrationBase, IKoreHQIntegrationService
{
    public KoreHQIntegrationService(
        IConfiguration configuration,
        ILogger<KoreHQIntegrationService> logger)
        : base(
            "KoreHQ",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<KoreHQResponse> ExecuteKoreHQCommandAsync(KoreHQRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreHQ: Executing command {CommandType} for KoreId={KoreId}", 
            request.CommandType, request.KoreId);

        await PublishEventAsync("KOREHQ_COMMAND_REQUESTED", request, ct);

        var response = new KoreHQResponse
        {
            CommandId = $"KOREHQ-{Guid.NewGuid():N}",
            Status = "EXECUTED",
            Success = true,
            Results = new Dictionary<string, object>
            {
                ["command_type"] = request.CommandType,
                ["executed_at"] = DateTime.UtcNow
            }
        };

        await PublishEventAsync("KOREHQ_COMMAND_EXECUTED", response, ct);

        return response;
    }

    public async Task<KoreHQResponse> GetKoreHQStatusAsync(KoreHQRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreHQ: Getting status for KoreId={KoreId}", request.KoreId);

        var response = new KoreHQResponse
        {
            CommandId = request.CorrelationId,
            Status = "OPERATIONAL",
            Success = true,
            Results = new Dictionary<string, object>
            {
                ["system_health"] = "HEALTHY",
                ["active_commands"] = 5,
                ["queued_commands"] = 2
            }
        };

        return response;
    }
}
