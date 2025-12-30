using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class QuestIntegrationService : FabricIntegrationBase, IQuestIntegrationService
{
    public QuestIntegrationService(
        IConfiguration configuration,
        ILogger<QuestIntegrationService> logger)
        : base(
            "Quest",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<QuestResponse> InitiateQuestAsync(QuestRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Quest: Initiating quest for KoreId={KoreId}, Type={QuestType}", 
            request.KoreId, request.QuestType);

        await PublishEventAsync("QUEST_INITIATED", request, ct);

        var response = new QuestResponse
        {
            QuestId = $"QUEST-{Guid.NewGuid():N}",
            Status = "INITIATED",
            Progress = 0.0m,
            Results = new Dictionary<string, object>
            {
                ["quest_type"] = request.QuestType,
                ["initiated_at"] = DateTime.UtcNow,
                ["estimated_completion"] = DateTime.UtcNow.AddHours(1)
            }
        };

        await PublishEventAsync("QUEST_INITIATED_CONFIRMED", response, ct);

        return response;
    }

    public async Task<QuestResponse> CompleteQuestAsync(QuestRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Quest: Completing quest for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("QUEST_COMPLETION_REQUESTED", request, ct);

        var response = new QuestResponse
        {
            QuestId = request.CorrelationId,
            Status = "COMPLETED",
            Progress = 100.0m,
            Results = new Dictionary<string, object>
            {
                ["completed_at"] = DateTime.UtcNow,
                ["success"] = true,
                ["rewards_distributed"] = true
            }
        };

        await PublishEventAsync("QUEST_COMPLETED", response, ct);

        return response;
    }

    public async Task<QuestResponse> GetQuestStatusAsync(QuestRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Quest: Getting status for quest {CorrelationId}", request.CorrelationId);

        var response = new QuestResponse
        {
            QuestId = request.CorrelationId,
            Status = "IN_PROGRESS",
            Progress = 65.5m,
            Results = new Dictionary<string, object>
            {
                ["current_stage"] = "VALIDATION",
                ["stages_completed"] = 3,
                ["total_stages"] = 5
            }
        };

        return response;
    }
}
