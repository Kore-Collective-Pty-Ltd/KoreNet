using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;
using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;

namespace KoreNet.Sentinel.Services;

/// <summary>
/// Service for managing Sentinel operational modes.
/// Supports Observer, Active, Forensic, and Autonomous modes.
/// </summary>
public class SentinelModeService : ISentinelModeService
{
    private readonly ILogger<SentinelModeService> _logger;
    private readonly IAnomalyRepository _anomalyRepository;
    private SentinelModeConfig _currentConfig;
    private readonly object _configLock = new();

    public SentinelModeService(
        ILogger<SentinelModeService> logger,
        IAnomalyRepository anomalyRepository,
        SentinelModeConfig? initialConfig = null)
    {
        _logger = logger;
        _anomalyRepository = anomalyRepository;
        _currentConfig = initialConfig ?? new SentinelModeConfig
        {
            Mode = SentinelMode.Autonomous,
            PolicyBoundary = PolicyBoundary.FullAutonomous,
            AutoCaptureEvidence = true,
            AutoGenerateOpsPacks = true,
            AutoEscalate = true,
            MaxAutoEscalationTier = 5,
            RequireHumanGateAtTier5 = false,
            HumanGateActor = "Bryan Maiden +27 73 8555959 bryan@korecollective.co.za"
        };

        _logger.LogInformation(
            "SENTINEL_MODE: Initialized with mode {Mode}, policy boundary {PolicyBoundary}",
            _currentConfig.Mode, _currentConfig.PolicyBoundary);
    }

    public Task<SentinelMode> GetCurrentModeAsync(CancellationToken ct = default)
    {
        lock (_configLock)
        {
            return Task.FromResult(_currentConfig.Mode); // Production: sync result wrapped
        }
    }

    public Task<SentinelModeConfig> GetModeConfigAsync(CancellationToken ct = default)
    {
        lock (_configLock)
        {
            return Task.FromResult(new SentinelModeConfig
            {
                Mode = _currentConfig.Mode,
                PolicyBoundary = _currentConfig.PolicyBoundary,
                AutoCaptureEvidence = _currentConfig.AutoCaptureEvidence,
                AutoGenerateOpsPacks = _currentConfig.AutoGenerateOpsPacks,
                AutoEscalate = _currentConfig.AutoEscalate,
                MaxAutoEscalationTier = _currentConfig.MaxAutoEscalationTier,
                RequireHumanGateAtTier5 = _currentConfig.RequireHumanGateAtTier5,
                HumanGateActor = _currentConfig.HumanGateActor,
                NotificationRecipients = new List<string>(_currentConfig.NotificationRecipients),
                AnomalyDetectionInterval = _currentConfig.AnomalyDetectionInterval,
                EvidenceCaptureTimeout = _currentConfig.EvidenceCaptureTimeout
            });
        }
    }

    public Task<ChangeModeResult> ChangeModeAsync(ChangeModeRequest request, CancellationToken ct = default)
    {
        var result = new ChangeModeResult();

        try
        {
            lock (_configLock)
            {
                var previousMode = _currentConfig.Mode;

                _logger.LogInformation(
                    "SENTINEL_MODE: Changing mode from {PreviousMode} to {NewMode} by {RequestedBy}: {Reason}",
                    previousMode, request.NewMode, request.RequestedBy, request.Reason);

                _currentConfig.Mode = request.NewMode;

                if (request.PolicyBoundary.HasValue)
                {
                    _currentConfig.PolicyBoundary = request.PolicyBoundary.Value;
                }
                else
                {
                    _currentConfig.PolicyBoundary = request.NewMode switch
                    {
                        SentinelMode.Observer => PolicyBoundary.ObserveOnly,
                        SentinelMode.Active => PolicyBoundary.GeneratePacksOnly,
                        SentinelMode.Forensic => PolicyBoundary.GeneratePacksOnly,
                        SentinelMode.Autonomous => PolicyBoundary.FullAutonomous,
                        _ => PolicyBoundary.ObserveOnly
                    };
                }

                _currentConfig.AutoCaptureEvidence = request.NewMode == SentinelMode.Forensic || request.NewMode == SentinelMode.Autonomous;
                _currentConfig.AutoGenerateOpsPacks = request.NewMode == SentinelMode.Active || request.NewMode == SentinelMode.Autonomous;
                _currentConfig.AutoEscalate = request.NewMode == SentinelMode.Autonomous;

                result.Success = true;
                result.PreviousMode = previousMode;
                result.NewMode = request.NewMode;

                _logger.LogInformation(
                    "SENTINEL_MODE: Mode changed successfully. AutoCapture={AutoCapture}, AutoOpsPacks={AutoOpsPacks}, AutoEscalate={AutoEscalate}",
                    _currentConfig.AutoCaptureEvidence, _currentConfig.AutoGenerateOpsPacks, _currentConfig.AutoEscalate);
            }

            return Task.FromResult(result); // Production: sync result wrapped
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SENTINEL_MODE: Failed to change mode to {NewMode}", request.NewMode);

            result.Success = false;
            result.ErrorCode = "MODE_CHANGE_FAILED";
            result.ErrorMessage = ex.Message;
            return Task.FromResult(result); // Production: sync result wrapped
        }
    }

    public async Task<SentinelStatusReport> GetStatusReportAsync(CancellationToken ct = default)
    {
        var report = new SentinelStatusReport();

        lock (_configLock)
        {
            report.CurrentMode = _currentConfig.Mode;
            report.CurrentPolicyBoundary = _currentConfig.PolicyBoundary;
        }

        try
        {
            var activeAnomalies = await _anomalyRepository.GetActiveAnomaliesAsync(null, ct);

            report.ActiveAnomalies = activeAnomalies.Count;
            report.PendingOpsPacks = activeAnomalies.Count(a => a.Status == AnomalyStatus.OpsPackGenerated);
            report.PendingEvidenceBundles = activeAnomalies.Count(a => a.Status == AnomalyStatus.CapturingEvidence);
            report.EscalatedCases = activeAnomalies.Count(a => a.Status == AnomalyStatus.Escalated);
            report.AwaitingHumanAck = activeAnomalies.Count(a => a.Status == AnomalyStatus.AwaitingHumanAck);

            foreach (var anomaly in activeAnomalies)
            {
                if (!report.AnomaliesByType.ContainsKey(anomaly.AnomalyType))
                    report.AnomaliesByType[anomaly.AnomalyType] = 0;
                report.AnomaliesByType[anomaly.AnomalyType]++;

                if (!report.AnomaliesBySeverity.ContainsKey(anomaly.Severity))
                    report.AnomaliesBySeverity[anomaly.Severity] = 0;
                report.AnomaliesBySeverity[anomaly.Severity]++;

                if (!report.CasesByEscalationTier.ContainsKey(anomaly.EscalationTier))
                    report.CasesByEscalationTier[anomaly.EscalationTier] = 0;
                report.CasesByEscalationTier[anomaly.EscalationTier]++;
            }

            var latestAnomaly = activeAnomalies.OrderByDescending(a => a.DetectedAtUtc).FirstOrDefault();
            report.LastAnomalyDetectedAtUtc = latestAnomaly?.DetectedAtUtc;

            var latestOpsPack = activeAnomalies
                .Where(a => !string.IsNullOrEmpty(a.OpsPackId))
                .OrderByDescending(a => a.DetectedAtUtc)
                .FirstOrDefault();
            report.LastOpsPackGeneratedAtUtc = latestOpsPack?.DetectedAtUtc;

            var latestEscalation = activeAnomalies
                .Where(a => a.Status == AnomalyStatus.Escalated)
                .OrderByDescending(a => a.DetectedAtUtc)
                .FirstOrDefault();
            report.LastEscalationAtUtc = latestEscalation?.DetectedAtUtc;

            report.IsHealthy = true;
            report.HealthIssues = new List<string>();

            if (report.ActiveAnomalies > 100)
            {
                report.IsHealthy = false;
                report.HealthIssues.Add($"High number of active anomalies: {report.ActiveAnomalies}");
            }

            if (report.AwaitingHumanAck > 10)
            {
                report.IsHealthy = false;
                report.HealthIssues.Add($"Many cases awaiting human acknowledgment: {report.AwaitingHumanAck}");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SENTINEL_MODE: Failed to generate status report");
            report.IsHealthy = false;
            report.HealthIssues.Add($"Failed to retrieve anomaly data: {ex.Message}");
        }

        return report;
    }

    public Task<bool> IsActionAllowedAsync(string actionType, int? escalationTier = null, CancellationToken ct = default)
    {
        lock (_configLock)
        {
            var allowed = actionType.ToUpperInvariant() switch
            {
                "OBSERVE" => true,
                "LOG" => true,
                "GENERATE_OPS_PACK" => _currentConfig.PolicyBoundary >= PolicyBoundary.GeneratePacksOnly,
                "CAPTURE_EVIDENCE" => _currentConfig.AutoCaptureEvidence || _currentConfig.PolicyBoundary >= PolicyBoundary.GeneratePacksOnly,
                "ESCALATE" => _currentConfig.AutoEscalate && 
                              (!escalationTier.HasValue || escalationTier.Value <= _currentConfig.MaxAutoEscalationTier),
                "ESCALATE_TIER_5" => _currentConfig.PolicyBoundary >= PolicyBoundary.FullAutonomous || !_currentConfig.RequireHumanGateAtTier5,
                "AUTONOMOUS_ACTION" => _currentConfig.Mode == SentinelMode.Autonomous,
                _ => false
            };

            _logger.LogDebug(
                "SENTINEL_MODE: Action {ActionType} (tier {Tier}) allowed: {Allowed} under mode {Mode}",
                actionType, escalationTier, allowed, _currentConfig.Mode);

            return Task.FromResult(allowed); // Production: sync result wrapped
        }
    }
}
