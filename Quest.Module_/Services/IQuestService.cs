namespace Quest.Module.Services;

/// <summary>
/// KoreNet Quest service — gamification quests, milestones, challenges, rewards and analytics.
/// Backed by the Fabric Data API; shapes mirror the wire contract consumed by the gRPC adapter.
/// </summary>
public interface IQuestService
{
    // Quest lifecycle
    Task<QuestResult> CreateQuestAsync(CreateQuestRequest request, CancellationToken ct = default);
    Task<QuestResult> GetQuestAsync(string questId, CancellationToken ct = default);
    Task<QuestListResult> ListQuestsAsync(QuestFilterRequest filter, CancellationToken ct = default);
    Task<QuestResult> UpdateQuestAsync(string questId, UpdateQuestRequest request, CancellationToken ct = default);
    Task<QuestResult> DeleteQuestAsync(string questId, CancellationToken ct = default);
    Task<QuestResult> StartQuestAsync(string questId, string userId, CancellationToken ct = default);
    Task<QuestResult> CompleteQuestAsync(string questId, string userId, CancellationToken ct = default);
    Task<QuestResult> AbandonQuestAsync(string questId, string userId, CancellationToken ct = default);

    // Progress
    Task<QuestProgressResult> GetQuestProgressAsync(string questId, string userId, CancellationToken ct = default);
    Task<QuestProgressResult> UpdateQuestProgressAsync(string questId, string userId, UpdateProgressRequest request, CancellationToken ct = default);

    // Rewards
    Task<QuestRewardResult> ClaimQuestRewardAsync(string questId, string userId, CancellationToken ct = default);
    Task<QuestRewardResult> GetRewardHistoryAsync(string userId, CancellationToken ct = default);
    Task<QuestResult> CreateRewardAsync(CreateRewardRequest request, CancellationToken ct = default);
    Task<QuestResult> GrantRewardAsync(string rewardId, string userId, CancellationToken ct = default);

    // Lists by user
    Task<QuestListResult> GetActiveQuestsAsync(string userId, CancellationToken ct = default);
    Task<QuestListResult> GetCompletedQuestsAsync(string userId, CancellationToken ct = default);
    Task<QuestListResult> GetAvailableQuestsAsync(string userId, CancellationToken ct = default);
    Task<QuestStatsResult> GetQuestStatsAsync(string userId, CancellationToken ct = default);

    // Milestones
    Task<QuestResult> CreateMilestoneAsync(string questId, CreateMilestoneRequest request, CancellationToken ct = default);
    Task<QuestResult> CompleteMilestoneAsync(string questId, string milestoneId, string userId, CancellationToken ct = default);
    Task<QuestListResult> GetQuestMilestonesAsync(string questId, CancellationToken ct = default);

    // Challenges
    Task<QuestResult> CreateChallengeAsync(CreateChallengeRequest request, CancellationToken ct = default);
    Task<QuestResult> JoinChallengeAsync(string challengeId, string userId, CancellationToken ct = default);
    Task<QuestLeaderboardResult> GetChallengeLeaderboardAsync(string challengeId, CancellationToken ct = default);
    Task<QuestResult> SubmitChallengeEntryAsync(string challengeId, string userId, SubmitEntryRequest request, CancellationToken ct = default);

    // Templates
    Task<QuestResult> CreateQuestTemplateAsync(CreateTemplateRequest request, CancellationToken ct = default);
    Task<QuestListResult> ListQuestTemplatesAsync(CancellationToken ct = default);
    Task<QuestResult> InstantiateQuestFromTemplateAsync(string templateId, InstantiateRequest request, CancellationToken ct = default);

    // Prerequisites, eligibility & tags
    Task<QuestResult> SetQuestPrerequisitesAsync(string questId, List<string> prerequisiteQuestIds, CancellationToken ct = default);
    Task<QuestResult> CheckQuestEligibilityAsync(string questId, string userId, CancellationToken ct = default);
    Task<QuestResult> AddQuestTagsAsync(string questId, List<string> tags, CancellationToken ct = default);
    Task<QuestListResult> SearchQuestsByTagAsync(string tag, CancellationToken ct = default);

    // Analytics
    Task<QuestAnalyticsResult> GetQuestAnalyticsAsync(string questId, CancellationToken ct = default);
    Task<QuestAnalyticsResult> GetSystemAnalyticsAsync(CancellationToken ct = default);
}

// ── Result types (deserialized from the Fabric Data API or built in-process) ──
public class QuestResult
{
    public bool Success { get; set; }
    public string? QuestId { get; set; }
    public string? Name { get; set; }
    public string? Description { get; set; }
    public string? Status { get; set; }
    public string? Type { get; set; }
    public string? ErrorMessage { get; set; }
}

public class QuestListResult
{
    public bool Success { get; set; }
    public List<QuestResult> Quests { get; set; } = new();
    public int Count { get; set; }
    public string? ErrorMessage { get; set; }
}

public class QuestProgressResult
{
    public bool Success { get; set; }
    public string? QuestId { get; set; }
    public string? UserId { get; set; }
    public double Progress { get; set; }
    public string? Status { get; set; }
    public string? ErrorMessage { get; set; }
}

public class QuestRewardResult
{
    public bool Success { get; set; }
    public string? RewardId { get; set; }
    public string? UserId { get; set; }
    public List<Dictionary<string, object>> Rewards { get; set; } = new();
    public string? ErrorMessage { get; set; }
}

public class QuestStatsResult
{
    public bool Success { get; set; }
    public string? UserId { get; set; }
    public int QuestsCompleted { get; set; }
    public int QuestsActive { get; set; }
    public Dictionary<string, object> Stats { get; set; } = new();
    public string? ErrorMessage { get; set; }
}

public class QuestLeaderboardResult
{
    public bool Success { get; set; }
    public string? ChallengeId { get; set; }
    public List<Dictionary<string, object>> Entries { get; set; } = new();
    public string? ErrorMessage { get; set; }
}

public class QuestAnalyticsResult
{
    public bool Success { get; set; }
    public string? QuestId { get; set; }
    public Dictionary<string, object> Metrics { get; set; } = new();
    public string? ErrorMessage { get; set; }
}

// ── Request types (serialized to the Fabric Data API) ──
public record CreateQuestRequest(string Name, string Description, string Type);
public record UpdateQuestRequest(string? Status = null, string? Name = null, string? Description = null);
public record QuestFilterRequest(string? Status = null, string? Type = null, int Limit = 100);
public record UpdateProgressRequest(double Progress, string? Status = null, Dictionary<string, object>? Metadata = null);
public record CreateMilestoneRequest(string Name, string Description, int Order = 0);
public record CreateChallengeRequest(string Name, string Description, DateTime? EndDate = null);
public record SubmitEntryRequest(double Score, Dictionary<string, object>? Data = null);
public record CreateRewardRequest(string Name, string Type, double Value, string? Currency = null);
public record CreateTemplateRequest(string Name, string Description, Dictionary<string, object>? Definition = null);
public record InstantiateRequest(string? Name = null, Dictionary<string, object>? Parameters = null);
