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

    public Task<QuestResponse> InitiateQuestAsync(QuestRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: InitiateQuestAsync requires real Quest service integration");
        throw new InvalidOperationException($"Quest initiation requires real Quest service integration. No Guid.NewGuid() quest ID generation or hardcoded progress allowed in production. KoreId: {request.KoreId}");
    }

    public Task<QuestResponse> CompleteQuestAsync(QuestRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: CompleteQuestAsync requires real Quest service integration");
        throw new InvalidOperationException($"Quest completion requires real Quest service integration. No hardcoded completion status allowed in production. KoreId: {request.KoreId}");
    }

    public Task<QuestResponse> GetQuestStatusAsync(QuestRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: GetQuestStatusAsync requires real Quest service integration");
        throw new InvalidOperationException($"Quest status retrieval requires real Quest service integration. No hardcoded progress or status allowed in production. CorrelationId: {request.CorrelationId}");
    }
}
