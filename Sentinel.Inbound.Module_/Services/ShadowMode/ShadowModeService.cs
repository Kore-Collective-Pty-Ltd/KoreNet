using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Data.Entities;

namespace Sentinel.Inbound.Module.Services.ShadowMode;

/// <summary>
/// Service for managing Sentinel Shadow Mode (Phase A - Dry Run).
/// Handles activation, deactivation, exit criteria tracking, and evidence logging.
/// </summary>
public interface IShadowModeService
{
    ShadowModeConfig CurrentConfig { get; }
    bool IsActive { get; }
    bool IsReadyForLiveFire { get; }

    Task<ShadowModeActivationResult> ActivateAsync(int durationHours, string activatedBy, CancellationToken ct = default);
    Task<ShadowModeDeactivationResult> DeactivateAsync(string deactivatedBy, string reason, CancellationToken ct = default);
    Task<ShadowModeTransitionResult> TransitionToLiveFireAsync(string authorizedBy, CancellationToken ct = default);

    Task RecordAckWithoutPostAsync(string incidentId, string koreId, string bankName, string details, CancellationToken ct = default);
    Task RecordVisibilityMismatchAsync(string incidentId, string koreId, string sourceSystem, string targetSystem, string details, CancellationToken ct = default);
    Task RecordSpendabilityBlockAsync(string incidentId, string koreId, string blockReason, bool hasLegalHold, string details, CancellationToken ct = default);

    Task<ShadowModeStatusResponse> GetStatusAsync(CancellationToken ct = default);
    Task<ShadowModeEvidencePackResult> GenerateEvidencePackAsync(string incidentId, CancellationToken ct = default);
}

public class ShadowModeService : IShadowModeService
{
    private readonly ILogger<ShadowModeService> _logger;
    private readonly SentinelInboundDbContext _dbContext;
    private readonly IShadowModeEvidenceLogger _evidenceLogger;
    private ShadowModeConfig _config;
    private readonly object _lock = new();

    public ShadowModeService(
        ILogger<ShadowModeService> logger,
        SentinelInboundDbContext dbContext,
        IShadowModeEvidenceLogger evidenceLogger)
    {
        _logger = logger;
        _dbContext = dbContext;
        _evidenceLogger = evidenceLogger;
        _config = new ShadowModeConfig();

        LoadPersistedState();
    }

    public ShadowModeConfig CurrentConfig => _config;
    public bool IsActive => _config.Enabled && !IsExpired;
    public bool IsReadyForLiveFire => _config.ExitCriteria.AllCriteriaMet;

    private bool IsExpired => _config.ExpiresAtUtc.HasValue && DateTime.UtcNow > _config.ExpiresAtUtc.Value;

    public async Task<ShadowModeActivationResult> ActivateAsync(int durationHours, string activatedBy, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_config.Enabled)
            {
                return new ShadowModeActivationResult
                {
                    Success = false,
                    Error = "Shadow Mode is already active"
                };
            }

            if (durationHours < _config.MinDurationHours)
            {
                return new ShadowModeActivationResult
                {
                    Success = false,
                    Error = $"Duration must be at least {_config.MinDurationHours} hours"
                };
            }

            if (durationHours > _config.MaxDurationHours)
            {
                return new ShadowModeActivationResult
                {
                    Success = false,
                    Error = $"Duration cannot exceed {_config.MaxDurationHours} hours"
                };
            }

            var now = DateTime.UtcNow;
            _config.Enabled = true;
            _config.ActivatedAtUtc = now;
            _config.ExpiresAtUtc = now.AddHours(durationHours);
            _config.ExitCriteria = new ShadowModeExitCriteria();
        }

        await PersistStateAsync(ct);

        _logger.LogInformation(
            "SHADOW MODE ACTIVATED: Duration={DurationHours}h, ActivatedBy={ActivatedBy}, ExpiresAt={ExpiresAt}",
            durationHours, activatedBy, _config.ExpiresAtUtc);

        await _evidenceLogger.LogActivationAsync(activatedBy, durationHours, ct);

        return new ShadowModeActivationResult
        {
            Success = true,
            ActivatedAtUtc = _config.ActivatedAtUtc!.Value,
            ExpiresAtUtc = _config.ExpiresAtUtc!.Value,
            DurationHours = durationHours
        };
    }

    public async Task<ShadowModeDeactivationResult> DeactivateAsync(string deactivatedBy, string reason, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (!_config.Enabled)
            {
                return new ShadowModeDeactivationResult
                {
                    Success = false,
                    Error = "Shadow Mode is not active"
                };
            }

            _config.Enabled = false;
        }

        await PersistStateAsync(ct);

        _logger.LogInformation(
            "SHADOW MODE DEACTIVATED: DeactivatedBy={DeactivatedBy}, Reason={Reason}, ExitCriteriaMet={ExitCriteriaMet}",
            deactivatedBy, reason, _config.ExitCriteria.AllCriteriaMet);

        await _evidenceLogger.LogDeactivationAsync(deactivatedBy, reason, _config.ExitCriteria.GetSummary(), ct);

        return new ShadowModeDeactivationResult
        {
            Success = true,
            DeactivatedAtUtc = DateTime.UtcNow,
            ExitCriteriaSummary = _config.ExitCriteria.GetSummary()
        };
    }

    public async Task<ShadowModeTransitionResult> TransitionToLiveFireAsync(string authorizedBy, CancellationToken ct = default)
    {
        if (!IsActive)
        {
            return new ShadowModeTransitionResult
            {
                Success = false,
                Error = "Shadow Mode is not active"
            };
        }

        if (!IsReadyForLiveFire)
        {
            return new ShadowModeTransitionResult
            {
                Success = false,
                Error = "Exit criteria not met. All three criteria must be detected before transitioning to Live-Fire.",
                ExitCriteriaSummary = _config.ExitCriteria.GetSummary()
            };
        }

        var deactivateResult = await DeactivateAsync(authorizedBy, "TRANSITION_TO_LIVE_FIRE", ct);
        if (!deactivateResult.Success)
        {
            return new ShadowModeTransitionResult
            {
                Success = false,
                Error = deactivateResult.Error
            };
        }

        _logger.LogCritical(
            "SENTINEL LIVE-FIRE MODE ACTIVATED: AuthorizedBy={AuthorizedBy}, AllExitCriteriaMet=true",
            authorizedBy);

        await _evidenceLogger.LogLiveFireTransitionAsync(authorizedBy, _config.ExitCriteria.GetSummary(), ct);

        return new ShadowModeTransitionResult
        {
            Success = true,
            TransitionedAtUtc = DateTime.UtcNow,
            ExitCriteriaSummary = _config.ExitCriteria.GetSummary(),
            LiveFireEnabled = true
        };
    }

    public async Task RecordAckWithoutPostAsync(string incidentId, string koreId, string bankName, string details, CancellationToken ct = default)
    {
        if (!IsActive) return;

        lock (_lock)
        {
            _config.ExitCriteria.AckWithoutPost.RecordDetection(incidentId);
        }

        await PersistStateAsync(ct);

        _logger.LogWarning(
            "SHADOW MODE EXIT CRITERION DETECTED: ACK_WITHOUT_POST - IncidentId={IncidentId}, KoreId={KoreId}, Bank={Bank}",
            incidentId, koreId, bankName);

        await _evidenceLogger.LogExitCriterionDetectedAsync(
            "ACK_WITHOUT_POST", incidentId, koreId,
            new { BankName = bankName, Details = details }, ct);

        await CheckAndNotifyExitCriteriaAsync(ct);
    }

    public async Task RecordVisibilityMismatchAsync(string incidentId, string koreId, string sourceSystem, string targetSystem, string details, CancellationToken ct = default)
    {
        if (!IsActive) return;

        lock (_lock)
        {
            _config.ExitCriteria.VisibilityMismatch.RecordDetection(incidentId);
        }

        await PersistStateAsync(ct);

        _logger.LogWarning(
            "SHADOW MODE EXIT CRITERION DETECTED: VISIBILITY_MISMATCH - IncidentId={IncidentId}, KoreId={KoreId}, Source={Source}, Target={Target}",
            incidentId, koreId, sourceSystem, targetSystem);

        await _evidenceLogger.LogExitCriterionDetectedAsync(
            "VISIBILITY_MISMATCH", incidentId, koreId,
            new { SourceSystem = sourceSystem, TargetSystem = targetSystem, Details = details }, ct);

        await CheckAndNotifyExitCriteriaAsync(ct);
    }

    public async Task RecordSpendabilityBlockAsync(string incidentId, string koreId, string blockReason, bool hasLegalHold, string details, CancellationToken ct = default)
    {
        if (!IsActive) return;

        if (hasLegalHold)
        {
            _logger.LogInformation(
                "Spendability block with legal hold (not a violation): IncidentId={IncidentId}, KoreId={KoreId}",
                incidentId, koreId);
            return;
        }

        lock (_lock)
        {
            _config.ExitCriteria.SpendabilityBlockWithoutLegalHold.RecordDetection(incidentId);
        }

        await PersistStateAsync(ct);

        _logger.LogWarning(
            "SHADOW MODE EXIT CRITERION DETECTED: SPENDABILITY_BLOCK_WITHOUT_LEGAL_HOLD - IncidentId={IncidentId}, KoreId={KoreId}, Reason={Reason}",
            incidentId, koreId, blockReason);

        await _evidenceLogger.LogExitCriterionDetectedAsync(
            "SPENDABILITY_BLOCK_WITHOUT_LEGAL_HOLD", incidentId, koreId,
            new { BlockReason = blockReason, HasLegalHold = hasLegalHold, Details = details }, ct);

        await CheckAndNotifyExitCriteriaAsync(ct);
    }

    public Task<ShadowModeStatusResponse> GetStatusAsync(CancellationToken ct = default)
    {
        var response = new ShadowModeStatusResponse
        {
            IsActive = IsActive,
            IsExpired = IsExpired,
            IsReadyForLiveFire = IsReadyForLiveFire,
            ActivatedAtUtc = _config.ActivatedAtUtc,
            ExpiresAtUtc = _config.ExpiresAtUtc,
            RemainingHours = _config.ExpiresAtUtc.HasValue
                ? Math.Max(0, (_config.ExpiresAtUtc.Value - DateTime.UtcNow).TotalHours)
                : null,
            ExitCriteriaSummary = _config.ExitCriteria.GetSummary()
        };

        return Task.FromResult(response); // Production: sync result wrapped
    }

    public async Task<ShadowModeEvidencePackResult> GenerateEvidencePackAsync(string incidentId, CancellationToken ct = default)
    {
        if (!IsActive)
        {
            return new ShadowModeEvidencePackResult
            {
                Success = false,
                Error = "Shadow Mode is not active"
            };
        }

        return await _evidenceLogger.GenerateEvidencePackAsync(incidentId, _config, ct);
    }

    private async Task CheckAndNotifyExitCriteriaAsync(CancellationToken ct)
    {
        if (_config.ExitCriteria.AllCriteriaMet && _config.Notifications.NotifyOnExitCriteriaMet)
        {
            _logger.LogCritical(
                "ALL SHADOW MODE EXIT CRITERIA MET - System is ready for Live-Fire transition");

            await _evidenceLogger.LogAllCriteriaMetAsync(_config.ExitCriteria.GetSummary(), ct);
        }
    }

    private void LoadPersistedState()
    {
        try
        {
            var stateJson = Environment.GetEnvironmentVariable("SENTINEL_SHADOW_MODE_STATE");
            if (!string.IsNullOrEmpty(stateJson))
            {
                var loaded = JsonSerializer.Deserialize<ShadowModeConfig>(stateJson);
                if (loaded != null)
                {
                    _config = loaded;
                    _logger.LogInformation("Loaded persisted Shadow Mode state: Enabled={Enabled}", _config.Enabled);
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to load persisted Shadow Mode state, using defaults");
        }
    }

    private async Task PersistStateAsync(CancellationToken ct)
    {
        try
        {
            var entity = new SentinelShadowModeStateEntity
            {
                Id = 1,
                ConfigJson = JsonSerializer.Serialize(_config),
                UpdatedAtUtc = DateTime.UtcNow
            };

            var existing = await _dbContext.ShadowModeStates.FindAsync(new object[] { 1L }, ct);
            if (existing != null)
            {
                existing.ConfigJson = entity.ConfigJson;
                existing.UpdatedAtUtc = entity.UpdatedAtUtc;
            }
            else
            {
                _dbContext.ShadowModeStates.Add(entity);
            }

            await _dbContext.SaveChangesAsync(ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to persist Shadow Mode state");
        }
    }
}

public class ShadowModeActivationResult
{
    public bool Success { get; set; }
    public string? Error { get; set; }
    public DateTime ActivatedAtUtc { get; set; }
    public DateTime ExpiresAtUtc { get; set; }
    public int DurationHours { get; set; }
}

public class ShadowModeDeactivationResult
{
    public bool Success { get; set; }
    public string? Error { get; set; }
    public DateTime DeactivatedAtUtc { get; set; }
    public ExitCriteriaSummary? ExitCriteriaSummary { get; set; }
}

public class ShadowModeTransitionResult
{
    public bool Success { get; set; }
    public string? Error { get; set; }
    public DateTime TransitionedAtUtc { get; set; }
    public ExitCriteriaSummary? ExitCriteriaSummary { get; set; }
    public bool LiveFireEnabled { get; set; }
}

public class ShadowModeStatusResponse
{
    public bool IsActive { get; set; }
    public bool IsExpired { get; set; }
    public bool IsReadyForLiveFire { get; set; }
    public DateTime? ActivatedAtUtc { get; set; }
    public DateTime? ExpiresAtUtc { get; set; }
    public double? RemainingHours { get; set; }
    public ExitCriteriaSummary? ExitCriteriaSummary { get; set; }
}

public class ShadowModeEvidencePackResult
{
    public bool Success { get; set; }
    public string? Error { get; set; }
    public string? EvidencePackUri { get; set; }
    public string? EvidencePackHash { get; set; }
    public DateTime GeneratedAtUtc { get; set; }
}
