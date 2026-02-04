using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Data.Entities;
using System.Security.Cryptography;

namespace Sentinel.Inbound.Module.Services.LiveFire;

/// <summary>
/// Phase B - Live-Fire Enforcement Service.
/// Controls whether Sentinel enforcement actions are executed or suppressed.
/// 
/// Modes:
/// - SHADOW: All triggers execute, escalations logged but NOT enforced (Phase A)
/// - LIVE_FIRE: Full enforcement enabled after shadow mode exit criteria met (Phase B)
/// 
/// Operating Philosophy (vNext+++):
/// - Banks do not define truth
/// - Posting is reconciliation not permission
/// - Silence is evidence
/// - Delay is liability
/// - Liquidity must move
/// </summary>
public interface ILiveFireEnforcementService
{
    bool IsLiveFireEnabled { get; }
    LiveFireMode CurrentMode { get; }
    DateTime? LiveFireActivatedAtUtc { get; }
    string? LiveFireActivatedBy { get; }

    Task<bool> EnableLiveFireAsync(string authorizedBy, string shadowModeExitSummary, CancellationToken ct = default);
    Task<bool> DisableLiveFireAsync(string authorizedBy, string reason, CancellationToken ct = default);
    Task<LiveFireStatus> GetStatusAsync(CancellationToken ct = default);

    Task<EnforcementDecision> ShouldEnforceAsync(string incidentId, int escalationLevel, CancellationToken ct = default);
    Task RecordEnforcementActionAsync(string incidentId, int escalationLevel, string actionType, bool wasEnforced, string details, CancellationToken ct = default);
}

public enum LiveFireMode
{
    Shadow,
    LiveFire
}

public class LiveFireStatus
{
    public LiveFireMode Mode { get; set; }
    public bool IsLiveFireEnabled { get; set; }
    public DateTime? ActivatedAtUtc { get; set; }
    public string? ActivatedBy { get; set; }
    public string? ShadowModeExitSummary { get; set; }
    public int TotalEnforcementActions { get; set; }
    public int EnforcedActions { get; set; }
    public int SuppressedActions { get; set; }
}

public class EnforcementDecision
{
    public bool ShouldEnforce { get; set; }
    public string Reason { get; set; } = string.Empty;
    public LiveFireMode CurrentMode { get; set; }
}

public class LiveFireEnforcementService : ILiveFireEnforcementService
{
    private readonly ILogger<LiveFireEnforcementService> _logger;
    private readonly SentinelInboundDbContext _dbContext;
    private LiveFireState _state;
    private readonly object _lock = new();

    public LiveFireEnforcementService(
        ILogger<LiveFireEnforcementService> logger,
        SentinelInboundDbContext dbContext)
    {
        _logger = logger;
        _dbContext = dbContext;
        _state = new LiveFireState();

        LoadPersistedState();
    }

    public bool IsLiveFireEnabled => _state.IsLiveFireEnabled;
    public LiveFireMode CurrentMode => _state.IsLiveFireEnabled ? LiveFireMode.LiveFire : LiveFireMode.Shadow;
    public DateTime? LiveFireActivatedAtUtc => _state.ActivatedAtUtc;
    public string? LiveFireActivatedBy => _state.ActivatedBy;

    public async Task<bool> EnableLiveFireAsync(string authorizedBy, string shadowModeExitSummary, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_state.IsLiveFireEnabled)
            {
                _logger.LogWarning("Live-Fire mode is already enabled");
                return false;
            }

            _state.IsLiveFireEnabled = true;
            _state.ActivatedAtUtc = DateTime.UtcNow;
            _state.ActivatedBy = authorizedBy;
            _state.ShadowModeExitSummary = shadowModeExitSummary;
        }

        await PersistStateAsync(ct);

        _logger.LogCritical(
            "LIVE-FIRE ENFORCEMENT ENABLED: AuthorizedBy={AuthorizedBy}, ActivatedAt={ActivatedAt}",
            authorizedBy, _state.ActivatedAtUtc);

        return true;
    }

    public async Task<bool> DisableLiveFireAsync(string authorizedBy, string reason, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (!_state.IsLiveFireEnabled)
            {
                _logger.LogWarning("Live-Fire mode is not enabled");
                return false;
            }

            _state.IsLiveFireEnabled = false;
            _state.DeactivatedAtUtc = DateTime.UtcNow;
            _state.DeactivatedBy = authorizedBy;
            _state.DeactivationReason = reason;
        }

        await PersistStateAsync(ct);

        _logger.LogCritical(
            "LIVE-FIRE ENFORCEMENT DISABLED: AuthorizedBy={AuthorizedBy}, Reason={Reason}",
            authorizedBy, reason);

        return true;
    }

    public async Task<LiveFireStatus> GetStatusAsync(CancellationToken ct = default)
    {
        var stats = await GetEnforcementStatsAsync(ct);

        return new LiveFireStatus
        {
            Mode = CurrentMode,
            IsLiveFireEnabled = _state.IsLiveFireEnabled,
            ActivatedAtUtc = _state.ActivatedAtUtc,
            ActivatedBy = _state.ActivatedBy,
            ShadowModeExitSummary = _state.ShadowModeExitSummary,
            TotalEnforcementActions = stats.Total,
            EnforcedActions = stats.Enforced,
            SuppressedActions = stats.Suppressed
        };
    }

    public Task<EnforcementDecision> ShouldEnforceAsync(string incidentId, int escalationLevel, CancellationToken ct = default)
    {
        var decision = new EnforcementDecision
        {
            CurrentMode = CurrentMode,
            ShouldEnforce = _state.IsLiveFireEnabled,
            Reason = _state.IsLiveFireEnabled
                ? $"Live-Fire mode enabled. Enforcement authorized for L{escalationLevel} escalation."
                : $"Shadow mode active. L{escalationLevel} escalation logged but NOT enforced."
        };

        _logger.LogInformation(
            "Enforcement decision for incident {IncidentId}: Mode={Mode}, ShouldEnforce={ShouldEnforce}",
            incidentId, decision.CurrentMode, decision.ShouldEnforce);

        return Task.FromResult(decision); // Production: sync result wrapped
    }

    public async Task RecordEnforcementActionAsync(
        string incidentId,
        int escalationLevel,
        string actionType,
        bool wasEnforced,
        string details,
        CancellationToken ct = default)
    {
        var entity = new SentinelLiveFireActionEntity
        {
            ActionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            IncidentId = incidentId,
            EscalationLevel = escalationLevel,
            ActionType = actionType,
            WasEnforced = wasEnforced,
            Mode = CurrentMode.ToString(),
            Details = details,
            CreatedAtUtc = DateTime.UtcNow
        };

        _dbContext.LiveFireActions.Add(entity);
        await _dbContext.SaveChangesAsync(ct);

        var logLevel = wasEnforced ? LogLevel.Warning : LogLevel.Information;
        _logger.Log(logLevel,
            "Enforcement action recorded: IncidentId={IncidentId}, Level=L{Level}, " +
            "ActionType={ActionType}, WasEnforced={WasEnforced}, Mode={Mode}",
            incidentId, escalationLevel, actionType, wasEnforced, CurrentMode);
    }

    private async Task<(int Total, int Enforced, int Suppressed)> GetEnforcementStatsAsync(CancellationToken ct)
    {
        try
        {
            var total = await _dbContext.LiveFireActions.CountAsync(ct);
            var enforced = await _dbContext.LiveFireActions.CountAsync(a => a.WasEnforced, ct);
            return (total, enforced, total - enforced);
        }
        catch
        {
            return (0, 0, 0);
        }
    }

    private void LoadPersistedState()
    {
        try
        {
            var stateJson = Environment.GetEnvironmentVariable("SENTINEL_LIVE_FIRE_STATE");
            if (!string.IsNullOrEmpty(stateJson))
            {
                var loaded = JsonSerializer.Deserialize<LiveFireState>(stateJson);
                if (loaded != null)
                {
                    _state = loaded;
                    _logger.LogInformation(
                        "Loaded persisted Live-Fire state: IsEnabled={IsEnabled}",
                        _state.IsLiveFireEnabled);
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to load persisted Live-Fire state, using defaults");
        }
    }

    private async Task PersistStateAsync(CancellationToken ct)
    {
        try
        {
            var entity = new SentinelLiveFireStateEntity
            {
                Id = 1,
                StateJson = JsonSerializer.Serialize(_state),
                UpdatedAtUtc = DateTime.UtcNow
            };

            var existing = await _dbContext.LiveFireStates.FindAsync(new object[] { 1L }, ct);
            if (existing != null)
            {
                existing.StateJson = entity.StateJson;
                existing.UpdatedAtUtc = entity.UpdatedAtUtc;
            }
            else
            {
                _dbContext.LiveFireStates.Add(entity);
            }

            await _dbContext.SaveChangesAsync(ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to persist Live-Fire state");
        }
    }
}

internal class LiveFireState
{
    public bool IsLiveFireEnabled { get; set; }
    public DateTime? ActivatedAtUtc { get; set; }
    public string? ActivatedBy { get; set; }
    public string? ShadowModeExitSummary { get; set; }
    public DateTime? DeactivatedAtUtc { get; set; }
    public string? DeactivatedBy { get; set; }
    public string? DeactivationReason { get; set; }
}
