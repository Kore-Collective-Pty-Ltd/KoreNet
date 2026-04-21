namespace ToggleManagement.Module.Services;

public interface IToggleManagementService
{
    Task<ToggleResult> CreateToggleAsync(CreateToggleRequest request, CancellationToken ct = default);
    Task<ToggleResult> UpdateToggleAsync(string toggleId, UpdateToggleRequest request, CancellationToken ct = default);
    Task<ToggleResult> EnableToggleAsync(string toggleId, string environment, string lickSignature, CancellationToken ct = default);
    Task<ToggleResult> DisableToggleAsync(string toggleId, string environment, string lickSignature, CancellationToken ct = default);
    Task<ToggleEntity?> GetToggleAsync(string toggleId, CancellationToken ct = default);
    Task<List<ToggleEntity>> QueryTogglesAsync(ToggleQuery query, CancellationToken ct = default);
    Task<ToggleEvaluationResult> EvaluateToggleAsync(string toggleId, EvaluationContext context, CancellationToken ct = default);
    Task<RolloutResult> ConfigureRolloutAsync(string toggleId, RolloutConfig config, CancellationToken ct = default);
    Task<KillSwitchResult> ActivateKillSwitchAsync(string toggleId, string reason, string lickSignature, CancellationToken ct = default);
    Task<AuditResult> GetToggleAuditAsync(string toggleId, CancellationToken ct = default);
    Task<ToggleSyncResult> SyncTogglesAsync(string sourceEnv, string targetEnv, string lickSignature, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record CreateToggleRequest(string Name, string Type, string Description, string Environment, Dictionary<string, object>? Config, Dictionary<string, object>? TargetingRules, string LickSignature);
public record UpdateToggleRequest(string? Name, string? Description, string? Type, Dictionary<string, object>? Config, Dictionary<string, object>? TargetingRules);
public record ToggleQuery(string? Environment, string? Type, string? Status, int Limit = 100);
public record ToggleResult(bool Success, string ToggleId, string Status, string? LickSignature, DateTime Timestamp, string? Error);
public record ToggleEntity(string ToggleId, string Name, string Type, string Description, string Environment, string Status, Dictionary<string, object>? Config, DateTime CreatedAt, Dictionary<string, object>? TargetingRules);
public record ToggleEvaluationResult(bool Success, string ToggleId, bool Enabled, string Variant, string? Reason);
public record EvaluationContext(string UserId, string Environment, string Region, Dictionary<string, string>? Attributes);
public record RolloutResult(bool Success, string ToggleId, int Percentage, string Strategy, DateTime Timestamp, string? Error);
public record RolloutConfig(int Percentage, string Strategy, List<string>? TargetGroups, DateTime? StartDate, DateTime? EndDate);
public record KillSwitchResult(bool Success, string ToggleId, string Status, DateTime ActivatedAt, string? Error);
public record AuditResult(bool Success, string ToggleId, List<Dictionary<string, object>> AuditEntries, string? Error);
public record ToggleSyncResult(bool Success, string SourceEnv, string TargetEnv, int SyncedCount, DateTime Timestamp, string? Error);
