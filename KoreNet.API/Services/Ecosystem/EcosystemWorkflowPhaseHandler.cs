using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Vault;

namespace KoreNet.API.Services.Ecosystem;

/// <summary>
/// Omega777 Eternal Godmode phase executor \x97 sovereign stack, LIFE ladder, vault, treasury gates.
/// </summary>
public sealed class EcosystemWorkflowPhaseHandler : IEcosystemWorkflowPhaseHandler
{
    private readonly IEcosystemApexOrchestrationService _apex;
    private readonly IFleetSovereignStackOrchestrationService _fleet;
    private readonly IVaultEcosystemOrchestrationService _vault;
    private readonly LifeLadderProbeService _lifeLadder;
    private readonly ILogger<EcosystemWorkflowPhaseHandler> _logger;

    public EcosystemWorkflowPhaseHandler(
        IEcosystemApexOrchestrationService apex,
        IFleetSovereignStackOrchestrationService fleet,
        IVaultEcosystemOrchestrationService vault,
        LifeLadderProbeService lifeLadder,
        ILogger<EcosystemWorkflowPhaseHandler> logger)
    {
        _apex = apex;
        _fleet = fleet;
        _vault = vault;
        _lifeLadder = lifeLadder;
        _logger = logger;
    }

    public async Task<EcosystemPhaseResult> ExecutePhaseAsync(
        string phase,
        string ecosystemId,
        string correlationId,
        CancellationToken ct = default)
    {
        var normalized = (phase ?? "").Trim().ToUpperInvariant();
        if (normalized.StartsWith("CROSS_", StringComparison.Ordinal))
            normalized = "CROSS_INTEGRATE";

        try
        {
            object? payload = normalized switch
            {
                "VALIDATE" => await _vault.ValidateAsync(correlationId, null, failClosed: true, ct),
                "REGULATORY_VALIDATE" => await _fleet.ValidateAsync(new FleetSovereignStackRequest
                {
                    CorrelationId = correlationId,
                    FailClosed = true,
                }, ct),
                "LIFE_GATE" or "LIFE_LADDER" => await _lifeLadder.ProbeAsync(correlationId, ct),
                "TOPOLOGY_HYDRATION_STATUS" => await _fleet.MonitorAsync(new FleetSovereignStackRequest
                {
                    CorrelationId = correlationId,
                    IncludeControlPlanes = true,
                }, ct),
                "CROSS_INTEGRATE" => await ExecuteCrossIntegrateAsync(ecosystemId, correlationId, ct),
                "ORCHESTRATE" => await _fleet.OrchestrateAsync(new FleetSovereignStackRequest
                {
                    CorrelationId = correlationId,
                    EntityId = ecosystemId,
                    IncludeOmegaOrchestration = true,
                }, ct),
                "MONITOR" => await _fleet.MonitorAsync(new FleetSovereignStackRequest
                {
                    CorrelationId = correlationId,
                    IncludeControlPlanes = true,
                    FailClosed = true,
                }, ct),
                "DEPLOY" => await _fleet.DeployAsync(new FleetSovereignStackRequest
                {
                    CorrelationId = correlationId,
                    EntityId = ecosystemId,
                }, ct),
                "TREASURY_RELEASE_GATE" => await _vault.GetHealthAsync(correlationId, ct),
                _ => null,
            };

            if (payload == null)
            {
                _logger.LogWarning("Phase {Phase} delegated to facade (enhance/parallel) ecosystem={EcosystemId}", phase, ecosystemId);
                return new EcosystemPhaseResult
                {
                    Phase = phase,
                    Success = true,
                    Payload = new { skipped = true, reason = "facade-only phase", phase },
                };
            }

            return new EcosystemPhaseResult
            {
                Phase = phase,
                Success = ExtractSuccess(payload),
                Payload = payload,
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Ecosystem phase failed phase={Phase} ecosystem={EcosystemId}", phase, ecosystemId);
            return new EcosystemPhaseResult
            {
                Phase = phase,
                Success = false,
                Error = ex.Message,
            };
        }
    }

    private async Task<object> ExecuteCrossIntegrateAsync(string ecosystemId, string correlationId, CancellationToken ct)
    {
        var apex = await _apex.ExecuteCrossIntegrationAsync(new EcosystemCrossIntegrateRequest
        {
            CorrelationId = correlationId,
            EntityId = ecosystemId,
            IncludeOmegaOrchestration = true,
        }, ct);

        var fleet = await _fleet.CrossIntegrateAsync(new FleetSovereignStackRequest
        {
            CorrelationId = correlationId,
            EntityId = ecosystemId,
            IncludeOmegaOrchestration = true,
        }, ct);

        return new
        {
            success = apex.Success && fleet.Success,
            correlationId,
            apex,
            fleet,
        };
    }

    private static bool ExtractSuccess(object payload)
    {
        if (payload is System.Collections.IDictionary dict)
        {
            if (dict.Contains("success"))
                return Convert.ToBoolean(dict["success"]);
            if (dict.Contains("valid"))
                return Convert.ToBoolean(dict["valid"]);
            if (dict.Contains("AllGreen"))
                return Convert.ToBoolean(dict["AllGreen"]);
        }

        var successProp = payload.GetType().GetProperty("Success");
        if (successProp != null)
            return Convert.ToBoolean(successProp.GetValue(payload));

        return true;
    }
}
