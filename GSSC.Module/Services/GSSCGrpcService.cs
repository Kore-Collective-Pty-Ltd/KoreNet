using Grpc.Core;
using GSSC.Module.Models;
using GSSC.Module.Protos;

namespace GSSC.Module.Services;

public sealed class GSSCGrpcService : GSSCGrpc.GSSCGrpcBase
{
    private readonly IGSSCOrchestratorService _orchestrator;
    private readonly ISignalIngestionService _ingestion;
    private readonly ISRIComputationService _sri;
    private readonly IModeTransitionService _mode;
    private readonly IDecisionEngineService _decision;
    private readonly IDirectiveDispatcherService _dispatcher;
    private readonly ISimulationService _simulation;

    public GSSCGrpcService(
        IGSSCOrchestratorService orchestrator,
        ISignalIngestionService ingestion,
        ISRIComputationService sri,
        IModeTransitionService mode,
        IDecisionEngineService decision,
        IDirectiveDispatcherService dispatcher,
        ISimulationService simulation)
    {
        _orchestrator = orchestrator;
        _ingestion = ingestion;
        _sri = sri;
        _mode = mode;
        _decision = decision;
        _dispatcher = dispatcher;
        _simulation = simulation;
    }

    public override async Task<GSSCHealthReply> GetHealth(GSSCHealthRequest request, ServerCallContext context)
    {
        var health = await _orchestrator.GetHealthAsync();
        return new GSSCHealthReply
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Module = health.Module,
            CurrentMode = health.CurrentMode,
            CurrentSri = health.CurrentSRI,
            RiskTier = health.RiskTier,
            PendingDecisions = health.PendingDecisions,
            ActiveDirectives = health.ActiveDirectives,
            OpenIncidents = health.OpenIncidents,
            Timestamp = health.Timestamp.ToString("O")
        };
    }

    public override async Task<SRIReply> GetSRI(SRIRequest request, ServerCallContext context)
    {
        var snapshot = await _sri.ComputeCurrentSRIAsync();
        return MapSRIToReply(snapshot);
    }

    public override async Task<ModeReply> GetMode(ModeRequest request, ServerCallContext context)
    {
        var mode = await _mode.GetCurrentModeAsync();
        return MapModeToReply(mode);
    }

    public override async Task<GSSCIngestSignalReply> IngestSignal(GSSCIngestSignalRequest request, ServerCallContext context)
    {
        var signalId = await _ingestion.IngestSignalAsync(new IngestSignalRequest(
            request.Source, request.SignalType, request.Category,
            request.Value, request.Unit, request.Severity,
            request.AssetId, request.EntityId, request.RailId,
            request.Jurisdiction, null));

        return new GSSCIngestSignalReply { Success = true, SignalId = signalId };
    }

    public override async Task<StabilityLoopReply> RunStabilityLoop(StabilityLoopRequest request, ServerCallContext context)
    {
        await _orchestrator.RunStabilityLoopAsync();
        return new StabilityLoopReply { Success = true, Message = "Stability loop completed" };
    }

    public override async Task<GSSCDashboardReply> GetDashboard(GSSCDashboardRequest request, ServerCallContext context)
    {
        var dashboard = await _orchestrator.GetDashboardAsync();
        var reply = new GSSCDashboardReply
        {
            CurrentSri = MapSRIToReply(dashboard.CurrentSRI),
            CurrentMode = MapModeToReply(dashboard.CurrentMode),
            ActiveIncidents = dashboard.ActiveIncidents,
            PendingDecisions = dashboard.PendingDecisions,
            ActiveDirectives = dashboard.ActiveDirectives
        };
        reply.SriTimeline.AddRange(dashboard.SRITimeline.Select(MapSRIToReply));
        return reply;
    }

    public override async Task<ControlLoopReply> EvaluateControlLoops(ControlLoopRequest request, ServerCallContext context)
    {
        var decisions = await _decision.EvaluateControlLoopsAsync();
        var reply = new ControlLoopReply();
        reply.Decisions.AddRange(decisions.Select(d => new DecisionProto
        {
            DecisionId = d.DecisionId,
            DecisionType = d.DecisionType,
            ControlLoop = d.ControlLoop,
            Condition = d.Condition,
            Reasoning = d.Reasoning,
            Status = d.Status,
            SriAtDecision = d.SriAtDecision
        }));
        return reply;
    }

    public override async Task<ExecuteDecisionReply> ExecuteDecision(ExecuteDecisionRequest request, ServerCallContext context)
    {
        var directives = await _dispatcher.ExecuteDecisionAsync(request.DecisionId);
        var reply = new ExecuteDecisionReply { Success = true };
        reply.Directives.AddRange(directives.Select(d => new DirectiveProto
        {
            DirectiveId = d.DirectiveId,
            TargetSubsystem = d.TargetSubsystem,
            DirectiveType = d.DirectiveType,
            Status = d.Status,
            IsReversible = d.IsReversible
        }));
        return reply;
    }

    public override async Task<PolicyMatrixReply> GetPolicyMatrix(PolicyMatrixRequest request, ServerCallContext context)
    {
        var entries = await _decision.GetInterventionPolicyMatrixAsync();
        var reply = new PolicyMatrixReply();
        reply.Entries.AddRange(entries.Select(e =>
        {
            var entry = new PolicyEntryProto
            {
                Condition = e.Condition,
                RequiredMode = e.RequiredMode,
                Description = e.Description
            };
            entry.AllowedActionTypes.AddRange(e.AllowedActionTypes);
            return entry;
        }));
        return reply;
    }

    public override async Task<SimulationReply> RunSimulations(SimulationRequest request, ServerCallContext context)
    {
        var results = await _simulation.RunAllMandatoryScenariosAsync();
        var reply = new SimulationReply
        {
            Passed = results.Count(r => r.Passed),
            Total = results.Count
        };
        reply.Results.AddRange(results.Select(r => new SimulationResultProto
        {
            ScenarioName = r.ScenarioName,
            Passed = r.Passed,
            ActualMode = r.ActualMode,
            FinalSri = r.FinalSRI,
            FailureReason = r.FailureReason ?? string.Empty,
            DurationMs = r.Duration.TotalMilliseconds
        }));
        return reply;
    }

    private static SRIReply MapSRIToReply(SRISnapshot s)
    {
        var reply = new SRIReply
        {
            IndexId = s.IndexId,
            OverallScore = s.OverallScore,
            AssetRiskScore = s.AssetRiskScore,
            LiquidityHealthScore = s.LiquidityHealthScore,
            RailReliabilityScore = s.RailReliabilityScore,
            DependencyFragilityScore = s.DependencyFragilityScore,
            IdentityAnomalyScore = s.IdentityAnomalyScore,
            SovereignConstraintScore = s.SovereignConstraintScore,
            RiskTier = s.RiskTier,
            ComputedAt = s.ComputedAt.ToString("O")
        };
        foreach (var kvp in s.Components)
            reply.Components[kvp.Key] = kvp.Value;
        return reply;
    }

    private static ModeReply MapModeToReply(ModeSnapshot m) => new()
    {
        ModeId = m.ModeId,
        Mode = m.Mode,
        PreviousMode = m.PreviousMode,
        TriggerReason = m.TriggerReason,
        SriAtTransition = m.SriAtTransition,
        AuthorizedBy = m.AuthorizedBy,
        TransitionedAt = m.TransitionedAt.ToString("O")
    };
}
