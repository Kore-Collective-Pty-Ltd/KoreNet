using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Sentinel.Inbound.Module.Services.ShadowMode;

/// <summary>
/// Evidence logger for Shadow Mode operations.
/// Generates and stores evidence packs silently during dry-run phase.
/// </summary>
public interface IShadowModeEvidenceLogger
{
    Task LogActivationAsync(string activatedBy, int durationHours, CancellationToken ct = default);
    Task LogDeactivationAsync(string deactivatedBy, string reason, ExitCriteriaSummary summary, CancellationToken ct = default);
    Task LogLiveFireTransitionAsync(string authorizedBy, ExitCriteriaSummary summary, CancellationToken ct = default);
    Task LogExitCriterionDetectedAsync(string criterionType, string incidentId, string koreId, object details, CancellationToken ct = default);
    Task LogAllCriteriaMetAsync(ExitCriteriaSummary summary, CancellationToken ct = default);
    Task<ShadowModeEvidencePackResult> GenerateEvidencePackAsync(string incidentId, ShadowModeConfig config, CancellationToken ct = default);
}

public class ShadowModeEvidenceLogger : IShadowModeEvidenceLogger
{
    private readonly ILogger<ShadowModeEvidenceLogger> _logger;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    public ShadowModeEvidenceLogger(ILogger<ShadowModeEvidenceLogger> logger)
    {
        _logger = logger;
    }

    public Task LogActivationAsync(string activatedBy, int durationHours, CancellationToken ct = default)
    {
        var entry = new ShadowModeLogEntry
        {
            EventType = "SHADOW_MODE_ACTIVATED",
            Timestamp = DateTime.UtcNow,
            Actor = activatedBy,
            Details = new
            {
                DurationHours = durationHours,
                Purpose = "Prove correctness, capture baseline misbehavior, remove 'we didn't know' defenses"
            }
        };

        LogEntry(entry);
        return Task.CompletedTask;
    }

    public Task LogDeactivationAsync(string deactivatedBy, string reason, ExitCriteriaSummary summary, CancellationToken ct = default)
    {
        var entry = new ShadowModeLogEntry
        {
            EventType = "SHADOW_MODE_DEACTIVATED",
            Timestamp = DateTime.UtcNow,
            Actor = deactivatedBy,
            Details = new
            {
                Reason = reason,
                ExitCriteriaSummary = summary
            }
        };

        LogEntry(entry);
        return Task.CompletedTask;
    }

    public Task LogLiveFireTransitionAsync(string authorizedBy, ExitCriteriaSummary summary, CancellationToken ct = default)
    {
        var entry = new ShadowModeLogEntry
        {
            EventType = "LIVE_FIRE_TRANSITION",
            Timestamp = DateTime.UtcNow,
            Actor = authorizedBy,
            Severity = "CRITICAL",
            Details = new
            {
                Message = "Sentinel transitioning from Shadow Mode to Live-Fire enforcement",
                ExitCriteriaSummary = summary,
                EnforcementEnabled = true
            }
        };

        LogEntry(entry);
        return Task.CompletedTask;
    }

    public Task LogExitCriterionDetectedAsync(string criterionType, string incidentId, string koreId, object details, CancellationToken ct = default)
    {
        var entry = new ShadowModeLogEntry
        {
            EventType = "EXIT_CRITERION_DETECTED",
            Timestamp = DateTime.UtcNow,
            Severity = "WARNING",
            Details = new
            {
                CriterionType = criterionType,
                IncidentId = incidentId,
                KoreId = koreId,
                CriterionDetails = details,
                ShadowModeAction = "LOGGED_NOT_ENFORCED"
            }
        };

        LogEntry(entry);
        return Task.CompletedTask;
    }

    public Task LogAllCriteriaMetAsync(ExitCriteriaSummary summary, CancellationToken ct = default)
    {
        var entry = new ShadowModeLogEntry
        {
            EventType = "ALL_EXIT_CRITERIA_MET",
            Timestamp = DateTime.UtcNow,
            Severity = "CRITICAL",
            Details = new
            {
                Message = "All Shadow Mode exit criteria have been met. System is ready for Live-Fire transition.",
                ExitCriteriaSummary = summary,
                NextAction = "Human authorization required to transition to Live-Fire mode"
            }
        };

        LogEntry(entry);
        return Task.CompletedTask;
    }

    public Task<ShadowModeEvidencePackResult> GenerateEvidencePackAsync(string incidentId, ShadowModeConfig config, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;

        var evidencePack = new ShadowModeEvidencePack
        {
            PackId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            IncidentId = incidentId,
            GeneratedAtUtc = now,
            ShadowModeActivatedAtUtc = config.ActivatedAtUtc,
            ShadowModeExpiresAtUtc = config.ExpiresAtUtc,
            ExitCriteriaSummary = config.ExitCriteria.GetSummary(),
            GeneratedSilently = config.Evidence.GenerateSilently,
            EnforcementSuppressed = true
        };

        var packJson = JsonSerializer.Serialize(evidencePack, JsonOptions);
        var packHash = ComputeSha256Hash(packJson);

        _logger.LogInformation(
            "SHADOW MODE EVIDENCE PACK GENERATED (SILENT): PackId={PackId}, IncidentId={IncidentId}, Hash={Hash}",
            evidencePack.PackId, incidentId, packHash);

        return Task.FromResult(new ShadowModeEvidencePackResult
        {
            Success = true,
            EvidencePackUri = $"memory://shadow-evidence/{evidencePack.PackId}",
            EvidencePackHash = packHash,
            GeneratedAtUtc = now
        }); // Production: sync result wrapped
    }

    private void LogEntry(ShadowModeLogEntry entry)
    {
        entry.Hash = ComputeEntryHash(entry);

        var json = JsonSerializer.Serialize(entry, JsonOptions);

        switch (entry.Severity)
        {
            case "CRITICAL":
                _logger.LogCritical("SHADOW_MODE_LOG: {Entry}", json);
                break;
            case "WARNING":
                _logger.LogWarning("SHADOW_MODE_LOG: {Entry}", json);
                break;
            default:
                _logger.LogInformation("SHADOW_MODE_LOG: {Entry}", json);
                break;
        }
    }

    private static string ComputeEntryHash(ShadowModeLogEntry entry)
    {
        var content = $"{entry.EventType}|{entry.Timestamp:O}|{entry.Actor}|{JsonSerializer.Serialize(entry.Details)}";
        return ComputeSha256Hash(content);
    }

    private static string ComputeSha256Hash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public class ShadowModeLogEntry
{
    public string EventType { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string? Actor { get; set; }
    public string Severity { get; set; } = "INFO";
    public object? Details { get; set; }
    public string? Hash { get; set; }
}

public class ShadowModeEvidencePack
{
    public string PackId { get; set; } = string.Empty;
    public string IncidentId { get; set; } = string.Empty;
    public DateTime GeneratedAtUtc { get; set; }
    public DateTime? ShadowModeActivatedAtUtc { get; set; }
    public DateTime? ShadowModeExpiresAtUtc { get; set; }
    public ExitCriteriaSummary? ExitCriteriaSummary { get; set; }
    public bool GeneratedSilently { get; set; }
    public bool EnforcementSuppressed { get; set; }
}
