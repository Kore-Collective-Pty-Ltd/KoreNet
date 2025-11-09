namespace Quest.Module.Services;

public interface IQuestService
{
    Task<QuestResponse> GetQuestAsync(string questId);
    Task<QuestResponse> CreateQuestAsync(string name, string description, string type);
    Task<QuestResponse> UpdateQuestAsync(string questId, string status);
}

public class QuestResponse
{
    public string QuestId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
}
