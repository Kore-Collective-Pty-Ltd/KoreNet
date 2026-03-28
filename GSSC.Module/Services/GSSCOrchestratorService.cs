using System.Text.Json;
using GSSC.Module.Models;

namespace GSSC.Module.Services;

public sealed class GSSCOrchestratorService : IGSSCOrchestratorService
{
    private readonly ISignalIngestionService _ingestion;
    private readonly ISRIComputationService _sri;
    private readonly IModeTransitionService _mode;
    private readonly IDecisionEngineService _decision;
    private readonly IDirectiveDispatcherService _dispatcher;
    private readonly IIncidentService _incidents;
    private readonly IDashboardService _dashboard;
    private readonly IEvidencePacketService _evidence;
    private readonly ILogger<GSSCOrchestratorService> _logger;

    public GSSCOrchestratorService(
        ISignalIngestionService ingestion,
        ISRIComputationService sri,
        IModeTransitionService mode,
        IDecisionEngineService decision,
        IDirectiveDispatcherService dispatcher,
        IIncidentService incidents,
        IDashboardService dashboard,
        IEvidencePacketService evidence,
        ILogger<GSSCOrchestratorService> logger)
    {
        _ingestion = ingestion;
        _sri = sri;
        _mode = mode;
        _decision = decision;
        _dispatcher = dispatcher;
        _incidents = incidents;
        _dashboard = dashboard;
        _evidence = evidence;
        _logger = logger;
    }

    public async Task<GSSCHealthResponse> GetHealthAsync()
    {
        var currentSRI = await _sri.GetLatestSRIAsync();
        var currentMode = await _mode.GetCurrentModeAsync();
        var pendingDecisions = await _decision.GetPendingDecisionsAsync();
        var activeDirectives = await _dispatcher.GetActiveDirectivesAsync();
        var openIncidents = await _incidents.GetOpenIncidentsAsync();

        return new GSSCHealthResponse(
            true,
            "77777.7.7",
            "GSSC",
            currentMode.Mode,
            currentSRI?.OverallScore ?? 0,
            currentSRI?.RiskTier ?? "NORMAL",
            0,
            pendingDecisions.Count,
            activeDirectives.Count,
            openIncidents.Count,
            DateTime.UtcNow);
    }

    public async Task RunStabilityLoopAsync()
    {
        _logger.LogInformation("GSSC Stability loop starting");

        var sriSnapshot = await _sri.ComputeCurrentSRIAsync();
        _logger.LogInformation("SRI computed: {Score} ({Tier})", sriSnapshot.OverallScore, sriSnapshot.RiskTier);

        var modeSnapshot = await _mode.EvaluateAndTransitionAsync(sriSnapshot.OverallScore);
        _logger.LogInformation("Current mode: {Mode}", modeSnapshot.Mode);

        var decisions = await _decision.EvaluateControlLoopsAsync();
        _logger.LogInformation("Control loops evaluated: {Count} decisions", decisions.Count);

        foreach (var dec in decisions.Where(d => d.Status == "APPROVED"))
        {
            try
            {
                var directives = await _dispatcher.ExecuteDecisionAsync(dec.DecisionId);
                _logger.LogInformation("Decision {DecisionId}: dispatched {Count} directives",
                    dec.DecisionId, directives.Count);

                if (dec.RecommendedActions.Any(a => a.Contains("freeze") || a.Contains("lock")))
                {
                    await _incidents.CreateIncidentAsync(
                        $"Critical intervention: {dec.DecisionType}",
                        $"Automated intervention via {dec.ControlLoop}: {dec.Reasoning}",
                        sriSnapshot.OverallScore > 75 ? "CRITICAL" : "HIGH",
                        dec.ControlLoop,
                        new List<string> { dec.DecisionId });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute decision {DecisionId}", dec.DecisionId);
                await _incidents.CreateIncidentAsync(
                    $"Directive execution failed: {dec.DecisionId}",
                    $"Error: {ex.Message}",
                    "HIGH",
                    dec.ControlLoop,
                    new List<string> { dec.DecisionId });
            }
        }

        _logger.LogInformation("GSSC Stability loop completed: SRI={SRI}, mode={Mode}, decisions={Decisions}",
            sriSnapshot.OverallScore, modeSnapshot.Mode, decisions.Count);
    }

    public Task<StabilityDashboard> GetDashboardAsync() => _dashboard.GetDashboardAsync();

    public async Task<ModeSnapshot> RequestOverrideAsync(OverrideRequest request)
    {
        _logger.LogWarning("GSSC Override requested by {AuthorizedBy}: {Reason}", request.AuthorizedBy, request.Reason);

        await _evidence.GeneratePacketAsync("EMERGENCY_OVERRIDE",
            $"Emergency override by {request.AuthorizedBy}",
            new Dictionary<string, object>
            {
                ["authorized_by"] = request.AuthorizedBy,
                ["approver_one"] = request.ApproverOne,
                ["approver_two"] = request.ApproverTwo,
                ["reason"] = request.Reason,
                ["expiry_minutes"] = request.ExpiryMinutes,
                ["timestamp"] = DateTime.UtcNow.ToString("O")
            });

        var currentSRI = await _sri.GetLatestSRIAsync();
        return await _mode.TransitionModeAsync(
            StabilityMode.NORMAL,
            $"Emergency override: {request.Reason} (expires in {request.ExpiryMinutes}min)",
            request.AuthorizedBy,
            currentSRI?.OverallScore ?? 0);
    }
}
