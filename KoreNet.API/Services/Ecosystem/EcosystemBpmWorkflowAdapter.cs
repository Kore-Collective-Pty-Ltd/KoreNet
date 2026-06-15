using Common.Fabric.Services;
using KoreNet.API.Services;

namespace KoreNet.API.Services.Ecosystem;

/// <summary>
/// Workflow-engine adapter for Omega777 / Eternal Godmode ecosystem orchestration phases.
/// Uses <see cref="IWorkflowEngineService"/> for durable step dispatch and optional
/// <see cref="IGodModeAutonomousOrchestrator"/> for read-only anomaly attestation.
/// </summary>
public sealed class EcosystemBpmWorkflowAdapter : IEcosystemBpmWorkflowAdapter
{
    private const string OrchestrationWorkflowType = "SOVEREIGN_ECOSYSTEM_ORCHESTRATE";
    private const string CrossIntegrateWorkflowType = "SOVEREIGN_ECOSYSTEM_CROSS_INTEGRATE";

    private readonly IWorkflowEngineService _workflowEngine;
    private readonly IGodModeAutonomousOrchestrator _godMode;
    private readonly ILogger<EcosystemBpmWorkflowAdapter> _logger;

    public EcosystemBpmWorkflowAdapter(
        IWorkflowEngineService workflowEngine,
        IGodModeAutonomousOrchestrator godMode,
        ILogger<EcosystemBpmWorkflowAdapter> logger)
    {
        _workflowEngine = workflowEngine;
        _godMode = godMode;
        _logger = logger;
    }

    public async Task<BpmWorkflowStartResult> StartOrchestrationWorkflowAsync(
        string ecosystemId,
        string correlationId,
        IReadOnlyList<string> phases,
        CancellationToken ct = default)
    {
        var normalizedPhases = NormalizePhases(phases);
        try
        {
            var definition = BuildDefinition(
                OrchestrationWorkflowType,
                $"{ecosystemId}-orchestrate",
                normalizedPhases,
                correlationId,
                ecosystemId,
                topic: "korenet.workflow.sovereign-ecosystem");

            var workflowId = await _workflowEngine.StartWorkflowAsync(definition);
            var godModeScan = await TryScanAnomaliesAsync(normalizedPhases, ct);

            _logger.LogInformation(
                "BPM orchestration workflow started ecosystem={EcosystemId} correlationId={CorrelationId} workflowId={WorkflowId} phases={PhaseCount}",
                ecosystemId, correlationId, workflowId, normalizedPhases.Count);

            return new BpmWorkflowStartResult
            {
                Started = true,
                WorkflowId = workflowId,
                WorkflowType = OrchestrationWorkflowType,
                Phases = normalizedPhases,
                GodModeScan = godModeScan,
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "BPM orchestration workflow failed ecosystem={EcosystemId} correlationId={CorrelationId}", ecosystemId, correlationId);
            return new BpmWorkflowStartResult
            {
                Started = false,
                WorkflowType = OrchestrationWorkflowType,
                Phases = normalizedPhases,
                Error = ex.Message,
            };
        }
    }

    public async Task<BpmWorkflowStartResult> StartCrossIntegrationWorkflowAsync(
        string ecosystemId,
        string correlationId,
        IReadOnlyList<string> targets,
        CancellationToken ct = default)
    {
        var normalizedTargets = targets.Where(t => !string.IsNullOrWhiteSpace(t)).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        if (normalizedTargets.Count == 0)
            normalizedTargets = new List<string> { "Omega777", "KoreChain", "MasterVault", "Sentinel" };

        var phaseLabels = normalizedTargets.Select(t => $"CROSS_{t.ToUpperInvariant()}").ToList();
        try
        {
            var definition = BuildDefinition(
                CrossIntegrateWorkflowType,
                $"{ecosystemId}-cross-integrate",
                phaseLabels,
                correlationId,
                ecosystemId,
                topic: "korenet.workflow.sovereign-cross-integrate",
                extraParameters: new Dictionary<string, object> { ["targets"] = normalizedTargets });

            var workflowId = await _workflowEngine.StartWorkflowAsync(definition);
            var godModeScan = await TryScanAnomaliesAsync(phaseLabels, ct);

            return new BpmWorkflowStartResult
            {
                Started = true,
                WorkflowId = workflowId,
                WorkflowType = CrossIntegrateWorkflowType,
                Phases = phaseLabels,
                GodModeScan = godModeScan,
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "BPM cross-integration workflow failed ecosystem={EcosystemId} correlationId={CorrelationId}", ecosystemId, correlationId);
            return new BpmWorkflowStartResult
            {
                Started = false,
                WorkflowType = CrossIntegrateWorkflowType,
                Phases = phaseLabels,
                Error = ex.Message,
            };
        }
    }

    public async Task<BpmWorkflowMonitorResult> AttachMonitoringAsync(
        string correlationId,
        string? workflowId,
        CancellationToken ct = default)
    {
        string? status = null;
        if (!string.IsNullOrWhiteSpace(workflowId))
        {
            var execution = await _workflowEngine.GetWorkflowStatusAsync(workflowId);
            status = execution?.Status;
        }

        var active = await _workflowEngine.GetActiveWorkflowsAsync();
        var godModeScan = await TryScanAnomaliesAsync(new[] { "MONITOR" }, ct);

        return new BpmWorkflowMonitorResult
        {
            CorrelationId = correlationId,
            WorkflowId = workflowId,
            WorkflowStatus = status,
            GodModeScan = godModeScan,
            ActiveWorkflowCount = active.Count,
        };
    }

    private static IReadOnlyList<string> NormalizePhases(IReadOnlyList<string> phases)
    {
        if (phases == null || phases.Count == 0)
        {
            return new[]
            {
                "ENHANCE", "VALIDATE", "LIFE_GATE", "CROSS_INTEGRATE", "ORCHESTRATE", "MONITOR", "DEPLOY",
            };
        }

        return phases.Where(p => !string.IsNullOrWhiteSpace(p)).ToList();
    }

    private static WorkflowEngineDefinition BuildDefinition(
        string workflowType,
        string name,
        IReadOnlyList<string> phaseLabels,
        string correlationId,
        string ecosystemId,
        string topic,
        Dictionary<string, object>? extraParameters = null)
    {
        var steps = new List<WorkflowStepDefinition>();
        for (var i = 0; i < phaseLabels.Count; i++)
        {
            var phase = phaseLabels[i];
            steps.Add(new WorkflowStepDefinition
            {
                StepId = $"S{i + 1:D3}",
                StepName = phase,
                StepType = "AUDIT",
                Parameters = new Dictionary<string, object>
                {
                    ["correlationId"] = correlationId,
                    ["ecosystemId"] = ecosystemId,
                    ["phase"] = phase,
                    ["sovereignMode"] = "ETERNAL_GODMODE",
                    ["omega777"] = "7.7.7",
                },
            });
            steps.Add(new WorkflowStepDefinition
            {
                StepId = $"S{i + 1:D3}P",
                StepName = $"{phase}_PUBLISH",
                StepType = "PUBLISH_EVENT",
                Parameters = new Dictionary<string, object>
                {
                    ["topic"] = topic,
                    ["correlationId"] = correlationId,
                    ["ecosystemId"] = ecosystemId,
                    ["phase"] = phase,
                },
            });
        }

        var configuration = new Dictionary<string, object>
        {
            ["correlationId"] = correlationId,
            ["ecosystemId"] = ecosystemId,
            ["sovereignMode"] = "ETERNAL_GODMODE",
            ["omega777"] = "7.7.7",
        };
        if (extraParameters != null)
        {
            foreach (var (key, value) in extraParameters)
                configuration[key] = value;
        }

        return new WorkflowEngineDefinition
        {
            WorkflowType = workflowType,
            Name = name,
            Steps = steps,
            Configuration = configuration,
            Parameters = new Dictionary<string, object> { ["correlationId"] = correlationId },
        };
    }

    private async Task<object?> TryScanAnomaliesAsync(IReadOnlyList<string> phases, CancellationToken ct)
    {
        if (!phases.Any(p => p.Contains("MONITOR", StringComparison.OrdinalIgnoreCase)))
            return null;

        try
        {
            var scan = await _godMode.ScanForAnomaliesAsync(ct);
            return new
            {
                scan.ScanId,
                scan.AnomaliesDetected,
                scan.CriticalAnomalies,
                scan.Resolved,
                scan.AnomalyTypes,
                scan.Timestamp,
            };
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "GodMode anomaly scan skipped (non-fatal)");
            return new { skipped = true, reason = ex.Message };
        }
    }
}
