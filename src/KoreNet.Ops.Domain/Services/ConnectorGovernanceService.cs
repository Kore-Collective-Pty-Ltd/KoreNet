namespace KoreNet.Ops.Domain.Services;

using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Exceptions;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

public sealed class ConnectorGovernanceService
{
    private readonly IConnectorCertificationGate _certificationGate;
    private readonly IConnectorScorecardEngine _scorecardEngine;
    private readonly IRollingSlaEngine _rollingSlaEngine;
    private readonly IKoreOrchestratorClient _orchestratorClient;
    private readonly ConnectorCertificationOptions _certificationOptions;
    private readonly ConnectorTelemetryScoreOptions _telemetryScoreOptions;
    private readonly CorridorThresholdOptions _corridorThresholds;
    private readonly OrchestratorOptions _orchestratorOptions;
    private readonly ILogger<ConnectorGovernanceService> _logger;

    public ConnectorGovernanceService(
        IConnectorCertificationGate certificationGate,
        IConnectorScorecardEngine scorecardEngine,
        IRollingSlaEngine rollingSlaEngine,
        IKoreOrchestratorClient orchestratorClient,
        IOptions<ConnectorCertificationOptions> certificationOptions,
        IOptions<ConnectorTelemetryScoreOptions> telemetryScoreOptions,
        IOptions<CorridorThresholdOptions> corridorThresholds,
        IOptions<OrchestratorOptions> orchestratorOptions,
        ILogger<ConnectorGovernanceService> logger)
    {
        _certificationGate = certificationGate;
        _scorecardEngine = scorecardEngine;
        _rollingSlaEngine = rollingSlaEngine;
        _orchestratorClient = orchestratorClient;
        _certificationOptions = certificationOptions.Value;
        _telemetryScoreOptions = telemetryScoreOptions.Value;
        _corridorThresholds = corridorThresholds.Value;
        _orchestratorOptions = orchestratorOptions.Value;
        _logger = logger;
    }

    public async Task<ConnectorRegistration> EvaluateAndEnforceAsync(
        ConnectorRegistration connector,
        CancellationToken ct = default)
    {
        if (_orchestratorOptions.Enabled)
        {
            bool healthy = await _orchestratorClient.HealthCheckAsync(ct);
            if (!healthy)
            {
                throw new OrchestratorUnreachableException(_orchestratorOptions.ApiBaseUrl);
            }
        }

        var certification = await _certificationGate.EvaluateAsync(connector.ConnectorId, ct);
        connector.ApplyCertification(certification);

        if (!certification.Passed)
        {
            _logger.LogWarning("Connector {ConnectorId} failed certification. Mode set to DISABLED.", connector.ConnectorId);
            connector.Demote(ConnectorMode.DISABLED);
            return connector;
        }

        var scorecard = await _scorecardEngine.ComputeAsync(connector.ConnectorId, ct);
        connector.ApplyScorecard(scorecard);

        var slaResult = await _rollingSlaEngine.ComputeAsync(connector.ConnectorId, ct);
        connector.UpdateRollingSla(slaResult.Score);

        double corridorMinimum = _corridorThresholds.GetMinimumScore(connector.CorridorCode);

        bool meetsThreshold = scorecard.MeetsThreshold(
            _certificationOptions.MinimumExecutionScore,
            corridorMinimum,
            _telemetryScoreOptions.MinRollingSlaScoreToStayExecutionEnabled,
            slaResult.Score);

        if (!meetsThreshold)
        {
            var demotedMode = await _rollingSlaEngine.EvaluateDemotionAsync(
                connector.ConnectorId, slaResult.Score, ct);

            if (demotedMode != ConnectorMode.EXECUTION_ENABLED)
            {
                connector.Demote(demotedMode);
                _logger.LogWarning(
                    "Connector {ConnectorId} demoted to {Mode}: score={Score:F1}, sla={Sla:F1}",
                    connector.ConnectorId, demotedMode, scorecard.OverallScore, slaResult.Score);
            }
            else
            {
                connector.Demote(ConnectorMode.MONITOR_ONLY);
                _logger.LogWarning(
                    "Connector {ConnectorId} demoted to MONITOR_ONLY (scorecard below threshold): score={Score:F1}, sla={Sla:F1}",
                    connector.ConnectorId, scorecard.OverallScore, slaResult.Score);
            }

            return connector;
        }

        if (connector.Mode != ConnectorMode.EXECUTION_ENABLED)
        {
            connector.Enable();
            _logger.LogInformation("Connector {ConnectorId} promoted to EXECUTION_ENABLED: score={Score:F1}, sla={Sla:F1}",
                connector.ConnectorId, scorecard.OverallScore, slaResult.Score);
        }

        return connector;
    }

    public async Task<StepToken> RequestExecutionTokenAsync(
        ConnectorRegistration connector,
        string workflowId,
        CancellationToken ct = default)
    {
        if (connector.Mode != ConnectorMode.EXECUTION_ENABLED)
        {
            throw new ConnectorNotCertifiedException(connector.ConnectorId);
        }

        if (connector.LatestScorecard is not null)
        {
            double corridorMinimum = _corridorThresholds.GetMinimumScore(connector.CorridorCode);
            if (connector.LatestScorecard.OverallScore < _certificationOptions.MinimumExecutionScore ||
                connector.LatestScorecard.OverallScore < corridorMinimum)
            {
                throw new ScoreBelowThresholdException(
                    connector.ConnectorId,
                    connector.LatestScorecard.OverallScore,
                    Math.Max(_certificationOptions.MinimumExecutionScore, corridorMinimum));
            }
        }

        if (_orchestratorOptions.Enabled && _orchestratorOptions.RequireStepToken)
        {
            var token = await _orchestratorClient.RequestStepTokenAsync(
                workflowId, $"connector-exec-{connector.ConnectorId}", ct);
            return token;
        }

        return new StepToken
        {
            Token = Guid.NewGuid().ToString("N"),
            WorkflowId = workflowId,
            StepName = $"connector-exec-{connector.ConnectorId}",
            IssuedAt = DateTimeOffset.UtcNow,
            ExpiresAt = DateTimeOffset.UtcNow.AddSeconds(_orchestratorOptions.TimeoutSeconds)
        };
    }
}
