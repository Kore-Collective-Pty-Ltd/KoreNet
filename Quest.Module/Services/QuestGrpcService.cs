using Grpc.Core;

namespace Quest.Module.Services;

public class QuestGrpcService : global::Quest.Module.QuestService.QuestServiceBase
{
    private readonly IQuestService _questService;
    private readonly ILogger<QuestGrpcService> _logger;

    public QuestGrpcService(IQuestService questService, ILogger<QuestGrpcService> logger)
    {
        _questService = questService;
        _logger = logger;
    }

    public override async Task<global::Quest.Module.QuestResponse> GetQuest(
        global::Quest.Module.QuestRequest request,
        ServerCallContext context)
    {
        _logger.LogInformation("gRPC GetQuest called for {QuestId}", request.QuestId);
        var result = await _questService.GetQuestAsync(request.QuestId);
        
        return new global::Quest.Module.QuestResponse
        {
            QuestId = result.QuestId,
            Name = result.Name,
            Description = result.Description,
            Status = result.Status,
            Type = result.Type
        };
    }

    public override async Task<global::Quest.Module.QuestResponse> CreateQuest(
        global::Quest.Module.CreateQuestRequest request,
        ServerCallContext context)
    {
        _logger.LogInformation("gRPC CreateQuest called for {Name}", request.Name);
        var result = await _questService.CreateQuestAsync(request.Name, request.Description, request.Type);
        
        return new global::Quest.Module.QuestResponse
        {
            QuestId = result.QuestId,
            Name = result.Name,
            Description = result.Description,
            Status = result.Status,
            Type = result.Type
        };
    }

    public override async Task<global::Quest.Module.QuestResponse> UpdateQuest(
        global::Quest.Module.UpdateQuestRequest request,
        ServerCallContext context)
    {
        _logger.LogInformation("gRPC UpdateQuest called for {QuestId}", request.QuestId);
        var result = await _questService.UpdateQuestAsync(request.QuestId, request.Status);
        
        return new global::Quest.Module.QuestResponse
        {
            QuestId = result.QuestId,
            Name = result.Name,
            Description = result.Description,
            Status = result.Status,
            Type = result.Type
        };
    }
}
