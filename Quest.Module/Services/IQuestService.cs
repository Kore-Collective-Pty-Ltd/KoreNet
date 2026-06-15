namespace Quest.Module.Services;

public interface IQuestService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Quest Management
    Task<Quest> CreateQuestAsync(CreateQuestRequest request);
    Task<Quest> GetQuestAsync(string questId);
    Task<IEnumerable<Quest>> ListQuestsAsync(QuestQuery query);
    Task<bool> UpdateQuestAsync(string questId, QuestUpdate update);
    Task<bool> DeleteQuestAsync(string questId);
    Task<bool> PublishQuestAsync(string questId);
    Task<bool> ArchiveQuestAsync(string questId);
    
    // Quest Participation
    Task<QuestParticipation> JoinQuestAsync(string questId, string userId);
    Task<QuestParticipation> GetParticipationAsync(string questId, string userId);
    Task<IEnumerable<QuestParticipation>> GetQuestParticipantsAsync(string questId, ParticipationQuery query);
    Task<IEnumerable<QuestParticipation>> GetUserQuestsAsync(string userId, ParticipationQuery query);
    Task<bool> LeaveQuestAsync(string questId, string userId);
    
    // Objectives & Progress
    Task<Objective> AddObjectiveAsync(string questId, AddObjectiveRequest request);
    Task<Objective> GetObjectiveAsync(string questId, string objectiveId);
    Task<IEnumerable<Objective>> GetObjectivesAsync(string questId);
    Task<bool> UpdateObjectiveAsync(string questId, string objectiveId, ObjectiveUpdate update);
    Task<bool> DeleteObjectiveAsync(string questId, string objectiveId);
    Task<ObjectiveProgress> UpdateProgressAsync(string questId, string userId, UpdateProgressRequest request);
    Task<IEnumerable<ObjectiveProgress>> GetUserProgressAsync(string questId, string userId);
    
    // Rewards
    Task<Reward> AddRewardAsync(string questId, AddRewardRequest request);
    Task<IEnumerable<Reward>> GetRewardsAsync(string questId);
    Task<bool> UpdateRewardAsync(string questId, string rewardId, RewardUpdate update);
    Task<bool> DeleteRewardAsync(string questId, string rewardId);
    Task<RewardClaim> ClaimRewardAsync(string questId, string userId, string rewardId);
    Task<IEnumerable<RewardClaim>> GetUserRewardsAsync(string userId);
    
    // Leaderboard
    Task<Leaderboard> GetLeaderboardAsync(string questId, LeaderboardQuery query);
    Task<LeaderboardEntry> GetUserRankAsync(string questId, string userId);
    Task<IEnumerable<LeaderboardEntry>> GetTopParticipantsAsync(string questId, int limit = 10);
    
    // Achievements
    Task<Achievement> CreateAchievementAsync(CreateAchievementRequest request);
    Task<Achievement> GetAchievementAsync(string achievementId);
    Task<IEnumerable<Achievement>> ListAchievementsAsync(AchievementQuery query);
    Task<bool> AwardAchievementAsync(string userId, string achievementId);
    Task<IEnumerable<UserAchievement>> GetUserAchievementsAsync(string userId);
    
    // Analytics
    Task<QuestAnalytics> GetQuestAnalyticsAsync(string questId, DateTime from, DateTime to);
    Task<UserQuestStats> GetUserStatsAsync(string userId);
}

// Quest Types
public record CreateQuestRequest(string Title, string Description, QuestType Type, DateTime? StartDate = null, DateTime? EndDate = null, QuestConfig? Config = null);
public record Quest(string QuestId, string Title, string Description, QuestType Type, QuestState State, DateTime? StartDate, DateTime? EndDate, QuestConfig Config, int ParticipantCount, DateTime CreatedAt);
public record QuestQuery(QuestType? Type = null, QuestState? State = null, string? TitleContains = null, int Limit = 100);
public record QuestUpdate(string? Title = null, string? Description = null, DateTime? StartDate = null, DateTime? EndDate = null, QuestConfig? Config = null);
public record QuestConfig(int MaxParticipants, bool RequiresApproval, bool AllowLateJoin, Dictionary<string, object>? CustomSettings = null);
public enum QuestType { Challenge, Campaign, Competition, Tutorial, Daily, Weekly }
public enum QuestState { Draft, Active, Completed, Archived }

// Participation Types
public record QuestParticipation(string QuestId, string UserId, ParticipationState State, decimal Progress, int CompletedObjectives, int TotalObjectives, DateTime JoinedAt, DateTime? CompletedAt);
public record ParticipationQuery(ParticipationState? State = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public enum ParticipationState { Active, Completed, Abandoned, Disqualified }

// Objective Types
public record AddObjectiveRequest(string Title, string Description, ObjectiveType Type, int TargetValue, int Order = 0, Dictionary<string, object>? Criteria = null);
public record Objective(string ObjectiveId, string QuestId, string Title, string Description, ObjectiveType Type, int TargetValue, int Order, Dictionary<string, object>? Criteria);
public record ObjectiveUpdate(string? Title = null, string? Description = null, int? TargetValue = null, int? Order = null);
public record UpdateProgressRequest(string ObjectiveId, int Value, Dictionary<string, object>? Metadata = null);
public record ObjectiveProgress(string ObjectiveId, string UserId, int CurrentValue, int TargetValue, bool IsCompleted, DateTime LastUpdated);
public enum ObjectiveType { Counter, Boolean, Milestone, Collection, TimeBased }

// Reward Types
public record AddRewardRequest(string Name, string Description, RewardType Type, decimal Value, string? Currency = null, int? Quantity = null);
public record Reward(string RewardId, string QuestId, string Name, string Description, RewardType Type, decimal Value, string? Currency, int? Quantity, int ClaimedCount);
public record RewardUpdate(string? Name = null, string? Description = null, decimal? Value = null, int? Quantity = null);
public record RewardClaim(string ClaimId, string RewardId, string UserId, DateTime ClaimedAt, ClaimState State);
public enum RewardType { Points, Token, Badge, NFT, Discount, Custom }
public enum ClaimState { Pending, Claimed, Expired, Revoked }

// Leaderboard Types
public record Leaderboard(string QuestId, IEnumerable<LeaderboardEntry> Entries, int TotalParticipants, DateTime LastUpdated);
public record LeaderboardEntry(int Rank, string UserId, string UserName, decimal Score, int CompletedObjectives, DateTime LastActivity);
public record LeaderboardQuery(int Offset = 0, int Limit = 100, LeaderboardSortBy SortBy = LeaderboardSortBy.Score);
public enum LeaderboardSortBy { Score, CompletedObjectives, JoinDate }

// Achievement Types
public record CreateAchievementRequest(string Name, string Description, string Icon, AchievementTier Tier, AchievementCriteria Criteria);
public record Achievement(string AchievementId, string Name, string Description, string Icon, AchievementTier Tier, AchievementCriteria Criteria, int AwardedCount, DateTime CreatedAt);
public record AchievementQuery(AchievementTier? Tier = null, int Limit = 100);
public record AchievementCriteria(string Type, int TargetValue, Dictionary<string, object>? Conditions = null);
public record UserAchievement(string AchievementId, string UserId, string AchievementName, AchievementTier Tier, DateTime AwardedAt);
public enum AchievementTier { Bronze, Silver, Gold, Platinum, Diamond }

// Analytics Types
public record QuestAnalytics(string QuestId, int TotalParticipants, int ActiveParticipants, int CompletedParticipants, decimal AverageProgress, decimal CompletionRate, IEnumerable<DailyStats> DailyStats, DateTime From, DateTime To);
public record DailyStats(DateTime Date, int NewParticipants, int Completions, decimal AverageProgress);
public record UserQuestStats(string UserId, int TotalQuestsJoined, int QuestsCompleted, int AchievementsEarned, decimal TotalRewardsEarned, DateTime MemberSince);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveQuests, int TotalParticipants);
