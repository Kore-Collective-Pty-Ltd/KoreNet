namespace Quest.Module.Services;

public class QuestService : IQuestService
{
    private readonly ILogger<QuestService> _logger;

    public QuestService(ILogger<QuestService> logger)
    {
        _logger = logger;
    }

    public Task<QuestResponse> GetQuestAsync(string questId)
    {
        _logger.LogInformation("Getting quest {QuestId}", questId);
        return Task.FromResult(new QuestResponse
        {
            QuestId = questId,
            Name = "Sample Quest",
            Description = "Quest description",
            Status = "active",
            Type = "standard"
        });
    }

    public Task<QuestResponse> CreateQuestAsync(string name, string description, string type)
    {
        _logger.LogInformation("Creating quest {Name}", name);
        var questId = Guid.NewGuid().ToString();
        return Task.FromResult(new QuestResponse
        {
            QuestId = questId,
            Name = name,
            Description = description,
            Status = "created",
            Type = type
        });
    }

    public Task<QuestResponse> UpdateQuestAsync(string questId, string status)
    {
        _logger.LogInformation("Updating quest {QuestId} to status {Status}", questId, status);
        return Task.FromResult(new QuestResponse
        {
            QuestId = questId,
            Name = "Sample Quest",
            Description = "Quest description",
            Status = status,
            Type = "standard"
        });
    }
}
