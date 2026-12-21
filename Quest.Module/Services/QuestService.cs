using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace Quest.Module.Services;

public class QuestService : IQuestService
{
    private readonly ILogger<QuestService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    private static string FabricDataEndpoint =>
        Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
        ?? "https://api.korenet.cloud/api/v1/fabric-data";

    public QuestService(ILogger<QuestService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    private async Task<JsonElement> PostAsync(string path, object payload, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{FabricDataEndpoint}{path}", payload, ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    private async Task<JsonElement> GetAsync(string path, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{FabricDataEndpoint}{path}", ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    public async Task<QuestResult> CreateQuestAsync(CreateQuestRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync("/quests", request, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult { Success = true };
    }

    public async Task<QuestResult> GetQuestAsync(string questId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/{questId}", ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestListResult> ListQuestsAsync(QuestFilterRequest filter, CancellationToken ct = default)
    {
        var body = await PostAsync("/quests/list", filter, ct);
        return body.Deserialize<QuestListResult>() ?? new QuestListResult();
    }

    public async Task<QuestResult> UpdateQuestAsync(string questId, UpdateQuestRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/update", request, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> DeleteQuestAsync(string questId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/delete", new { questId }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> StartQuestAsync(string questId, string userId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/start", new { userId }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> CompleteQuestAsync(string questId, string userId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/complete", new { userId }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> AbandonQuestAsync(string questId, string userId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/abandon", new { userId }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestProgressResult> GetQuestProgressAsync(string questId, string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/{questId}/progress/{userId}", ct);
        return body.Deserialize<QuestProgressResult>() ?? new QuestProgressResult();
    }

    public async Task<QuestProgressResult> UpdateQuestProgressAsync(string questId, string userId, UpdateProgressRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/progress/{userId}", request, ct);
        return body.Deserialize<QuestProgressResult>() ?? new QuestProgressResult();
    }

    public async Task<QuestRewardResult> ClaimQuestRewardAsync(string questId, string userId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/claim-reward", new { userId }, ct);
        return body.Deserialize<QuestRewardResult>() ?? new QuestRewardResult();
    }

    public async Task<QuestListResult> GetActiveQuestsAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/active/{userId}", ct);
        return body.Deserialize<QuestListResult>() ?? new QuestListResult();
    }

    public async Task<QuestListResult> GetCompletedQuestsAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/completed/{userId}", ct);
        return body.Deserialize<QuestListResult>() ?? new QuestListResult();
    }

    public async Task<QuestListResult> GetAvailableQuestsAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/available/{userId}", ct);
        return body.Deserialize<QuestListResult>() ?? new QuestListResult();
    }

    public async Task<QuestStatsResult> GetQuestStatsAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/stats/{userId}", ct);
        return body.Deserialize<QuestStatsResult>() ?? new QuestStatsResult();
    }

    public async Task<QuestResult> CreateMilestoneAsync(string questId, CreateMilestoneRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/milestones", request, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> CompleteMilestoneAsync(string questId, string milestoneId, string userId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/milestones/{milestoneId}/complete", new { userId }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestListResult> GetQuestMilestonesAsync(string questId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/{questId}/milestones", ct);
        return body.Deserialize<QuestListResult>() ?? new QuestListResult();
    }

    public async Task<QuestResult> CreateChallengeAsync(CreateChallengeRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync("/quests/challenges", request, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> JoinChallengeAsync(string challengeId, string userId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/challenges/{challengeId}/join", new { userId }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestLeaderboardResult> GetChallengeLeaderboardAsync(string challengeId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/challenges/{challengeId}/leaderboard", ct);
        return body.Deserialize<QuestLeaderboardResult>() ?? new QuestLeaderboardResult();
    }

    public async Task<QuestResult> SubmitChallengeEntryAsync(string challengeId, string userId, SubmitEntryRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/challenges/{challengeId}/submit", new { userId, request.Score, request.Data }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestRewardResult> GetRewardHistoryAsync(string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/rewards/{userId}", ct);
        return body.Deserialize<QuestRewardResult>() ?? new QuestRewardResult();
    }

    public async Task<QuestResult> CreateRewardAsync(CreateRewardRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync("/quests/rewards", request, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> GrantRewardAsync(string rewardId, string userId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/rewards/{rewardId}/grant", new { userId }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> CreateQuestTemplateAsync(CreateTemplateRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync("/quests/templates", request, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestListResult> ListQuestTemplatesAsync(CancellationToken ct = default)
    {
        var body = await GetAsync("/quests/templates", ct);
        return body.Deserialize<QuestListResult>() ?? new QuestListResult();
    }

    public async Task<QuestResult> InstantiateQuestFromTemplateAsync(string templateId, InstantiateRequest request, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/templates/{templateId}/instantiate", request, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> SetQuestPrerequisitesAsync(string questId, List<string> prerequisiteQuestIds, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/prerequisites", new { prerequisiteQuestIds }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> CheckQuestEligibilityAsync(string questId, string userId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/{questId}/eligibility/{userId}", ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestResult> AddQuestTagsAsync(string questId, List<string> tags, CancellationToken ct = default)
    {
        var body = await PostAsync($"/quests/{questId}/tags", new { tags }, ct);
        return body.Deserialize<QuestResult>() ?? new QuestResult();
    }

    public async Task<QuestListResult> SearchQuestsByTagAsync(string tag, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/search/tag/{tag}", ct);
        return body.Deserialize<QuestListResult>() ?? new QuestListResult();
    }

    public async Task<QuestAnalyticsResult> GetQuestAnalyticsAsync(string questId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quests/{questId}/analytics", ct);
        return body.Deserialize<QuestAnalyticsResult>() ?? new QuestAnalyticsResult();
    }

    public async Task<QuestAnalyticsResult> GetSystemAnalyticsAsync(CancellationToken ct = default)
    {
        var body = await GetAsync("/quests/analytics/system", ct);
        return body.Deserialize<QuestAnalyticsResult>() ?? new QuestAnalyticsResult();
    }
}
