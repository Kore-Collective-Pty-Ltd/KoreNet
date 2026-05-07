using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.WorldExpert;

namespace Sentinel.API.Controllers;

[ApiController]
[Route("api/worldexpert")]
public class WorldExpertController : ControllerBase
{
    private readonly IWorldExpertGrandmasterService _worldExpert;
    private readonly IGrandmasterFleetService _fleet;

    public WorldExpertController(IWorldExpertGrandmasterService worldExpert, IGrandmasterFleetService fleet)
    {
        _worldExpert = worldExpert;
        _fleet = fleet;
    }

    [HttpPost("advisory")]
    public async Task<IActionResult> RequestAdvisory([FromBody] StrategicAdvisoryRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.RequestStrategicAdvisoryAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("multi-domain-analysis")]
    public async Task<IActionResult> RunMultiDomainAnalysis([FromBody] MultiDomainAnalysisRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.PerformMultiDomainAnalysisAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("consensus")]
    public async Task<IActionResult> GetExpertConsensus([FromBody] ExpertConsensusRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.ReachExpertConsensusAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("decision")]
    public async Task<IActionResult> MakeGrandmasterDecision([FromBody] GrandmasterDecisionContext ctx, CancellationToken ct = default)
    {
        var result = await _worldExpert.MakeGrandmasterDecisionAsync(ctx, ct);
        return Ok(result);
    }

    [HttpPost("report")]
    public async Task<IActionResult> GenerateWorldExpertReport([FromBody] WorldExpertReportRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.GenerateWorldExpertReportAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("intel-brief/{domainCode}")]
    public async Task<IActionResult> GetEliteIntelBrief(string domainCode, CancellationToken ct = default)
    {
        var result = await _worldExpert.GetEliteIntelligenceBriefAsync(domainCode, ct);
        return Ok(result);
    }

    [HttpPost("strategic-forecast")]
    public async Task<IActionResult> GenerateStrategicForecast([FromBody] StrategicForecastRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.GenerateStrategicForecastAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("risk-matrix/{entityId}")]
    public async Task<IActionResult> GetRiskSovereignMatrix(string entityId, CancellationToken ct = default)
    {
        var result = await _worldExpert.ComputeSovereignRiskMatrixAsync(entityId, ct);
        return Ok(result);
    }

    [HttpGet("persona/{personaId}/expert-profile")]
    public async Task<IActionResult> GetPersonaExpertProfile(string personaId, CancellationToken ct = default)
    {
        var result = await _worldExpert.GetPersonaExpertProfileAsync(personaId, ct);
        return Ok(result);
    }

    [HttpGet("fleet/{fleetId}/intel")]
    public async Task<IActionResult> GetFleetIntelligence(string fleetId, CancellationToken ct = default)
    {
        var result = await _worldExpert.AnalyzeFleetIntelligenceAsync(fleetId, ct);
        return Ok(result);
    }

    [HttpPost("optimize")]
    public async Task<IActionResult> OptimizeSystemGlobally([FromBody] GlobalOptimizationRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.OptimizeSystemGloballyAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("crisis-response")]
    public async Task<IActionResult> FormulateCrisisResponse([FromBody] CrisisScenario crisis, CancellationToken ct = default)
    {
        var result = await _worldExpert.FormulateKrisResponseAsync(crisis, ct);
        return Ok(result);
    }

    [HttpPost("knowledge-graph")]
    public async Task<IActionResult> QueryKnowledgeGraph([FromBody] KnowledgeGraphQuery query, CancellationToken ct = default)
    {
        var result = await _worldExpert.QueryKnowledgeGraphAsync(query, ct);
        return Ok(result);
    }

    [HttpPost("simulate")]
    public async Task<IActionResult> RunGrandmasterSimulation([FromBody] SimulationRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.RunSimulationAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("parallel-intel")]
    public async Task<IActionResult> ExecuteParallelIntel([FromBody] ParallelIntelConfig config, CancellationToken ct = default)
    {
        var result = await _worldExpert.ExecuteParallelIntelligenceAsync(config, ct);
        return Ok(result);
    }

    [HttpPost("infinity-loop-analysis")]
    public async Task<IActionResult> ExecuteInfinityLoopAnalysis([FromBody] InfinityLoopConfig config, CancellationToken ct = default)
    {
        var result = await _worldExpert.ExecuteInfinityLoopAnalysisAsync(config, ct);
        return Ok(result);
    }

    [HttpPost("omega-intel")]
    public async Task<IActionResult> InvokeOmegaIntelligence([FromBody] OmegaIntelQuery query, CancellationToken ct = default)
    {
        var result = await _worldExpert.InvokeOmegaIntelligenceAsync(query, ct);
        return Ok(result);
    }

    [HttpGet("prime-brief")]
    public async Task<IActionResult> GetPrimeSovereignBrief(CancellationToken ct = default)
    {
        var result = await _worldExpert.GetPrimeSovereignBriefAsync(ct);
        return Ok(result);
    }

    [HttpPost("ultra-decision")]
    public async Task<IActionResult> MakeUltraDecision([FromBody] UltraDecisionRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.MakeUltraDecisionAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("global-network")]
    public async Task<IActionResult> GetGlobalExpertNetworkStatus(CancellationToken ct = default)
    {
        var result = await _worldExpert.GetGlobalExpertNetworkStatusAsync(ct);
        return Ok(result);
    }

    // Fleet endpoints
    [HttpPost("fleet/deploy")]
    public async Task<IActionResult> DeployFleet([FromBody] FleetDeploymentRequest req, CancellationToken ct = default)
    {
        var result = await _fleet.DeployGrandmasterFleetAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("fleet/{fleetId}/coordinate")]
    public async Task<IActionResult> CoordinateFleet(string fleetId, [FromBody] FleetCoordinateMission req, CancellationToken ct = default)
    {
        var result = await _fleet.CoordinateFleetAsync(fleetId, req.Mission, ct);
        return Ok(result);
    }

    [HttpPost("fleet/{fleetId}/recall")]
    public async Task<IActionResult> RecallFleet(string fleetId, [FromBody] FleetRecallBody req, CancellationToken ct = default)
    {
        var result = await _fleet.RecallFleetAsync(fleetId, req.Reason, ct);
        return Ok(result);
    }

    [HttpGet("fleet/{fleetId}/status")]
    public async Task<IActionResult> GetFleetStatus(string fleetId, CancellationToken ct = default)
    {
        var result = await _fleet.GetFleetStatusAsync(fleetId, ct);
        return Ok(result);
    }

    [HttpGet("fleet/active")]
    public async Task<IActionResult> ListActiveFleetUnits(CancellationToken ct = default)
    {
        var result = await _fleet.ListActiveFleetUnitsAsync(ct);
        return Ok(result);
    }

    [HttpPost("fleet/{fleetId}/upgrade")]
    public async Task<IActionResult> UpgradeFleet(string fleetId, [FromBody] FleetUpgradeBody req, CancellationToken ct = default)
    {
        var result = await _fleet.UpgradeFleetCapabilitiesAsync(fleetId, req.Capabilities, ct);
        return Ok(result);
    }

    [HttpPost("fleet/{fleetId}/mission")]
    public async Task<IActionResult> AssignMission(string fleetId, [FromBody] MissionDefinition mission, CancellationToken ct = default)
    {
        var result = await _fleet.AssignMissionAsync(fleetId, mission, ct);
        return Ok(result);
    }

    [HttpGet("fleet/{fleetId}/sovereign-brief")]
    public async Task<IActionResult> GetFleetSovereignBrief(string fleetId, CancellationToken ct = default)
    {
        var result = await _fleet.GetFleetSovereignBriefAsync(fleetId, ct);
        return Ok(result);
    }
}

public class FleetCoordinateMission
{
    public string Mission { get; set; } = string.Empty;
}

public class FleetRecallBody
{
    public string Reason { get; set; } = string.Empty;
}

public class FleetUpgradeBody
{
    public List<string> Capabilities { get; set; } = new();
}

    [HttpPost("multi-domain-analysis")]
    public async Task<IActionResult> RunMultiDomainAnalysis([FromBody] MultiDomainAnalysisRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.RunMultiDomainAnalysisAsync(req.Domains, req.Context, ct);
        return Ok(result);
    }

    [HttpPost("consensus")]
    public async Task<IActionResult> GetExpertConsensus([FromBody] ExpertConsensusRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.GetExpertConsensusAsync(req.Question, req.ExpertDomains, ct);
        return Ok(result);
    }

    [HttpPost("decision")]
    public async Task<IActionResult> MakeGrandmasterDecision([FromBody] GrandmasterDecisionRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.MakeGrandmasterDecisionAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("report")]
    public async Task<IActionResult> GenerateWorldExpertReport([FromBody] WorldExpertReportRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.GenerateWorldExpertReportAsync(req.EntityId, req.ReportType, ct);
        return Ok(result);
    }

    [HttpPost("intel-brief")]
    public async Task<IActionResult> GenerateEliteIntelBrief([FromBody] EliteIntelBriefRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.GenerateEliteIntelligenceBriefAsync(req.Scope, req.ClassificationLevel, ct);
        return Ok(result);
    }

    [HttpPost("strategic-forecast")]
    public async Task<IActionResult> RunStrategicForecast([FromBody] StrategicForecastRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.RunStrategicForecastAsync(req.Domain, req.HorizonDays, ct);
        return Ok(result);
    }

    [HttpGet("risk-matrix/{entityId}")]
    public async Task<IActionResult> GetRiskSovereignMatrix(string entityId, CancellationToken ct = default)
    {
        var result = await _worldExpert.GetRiskSovereignMatrixAsync(entityId, ct);
        return Ok(result);
    }

    [HttpGet("persona/{personaId}/expert-profile")]
    public async Task<IActionResult> GetPersonaExpertProfile(string personaId, CancellationToken ct = default)
    {
        var result = await _worldExpert.GetPersonaExpertProfileAsync(personaId, ct);
        return Ok(result);
    }

    [HttpPost("parallel-intel")]
    public async Task<IActionResult> RunParallelIntel([FromBody] ParallelIntelRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.RunParallelIntelligenceAsync(req.Config, ct);
        return Ok(result);
    }

    [HttpPost("optimize")]
    public async Task<IActionResult> RunGrandmasterOptimization([FromBody] OptimizationRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.OptimizeWithGrandmasterAsync(req.ObjectiveType, req.Constraints, ct);
        return Ok(result);
    }

    [HttpPost("crisis-response")]
    public async Task<IActionResult> InvokeCrisisResponse([FromBody] CrisisEventRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.InvokeCrisisResponseAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("knowledge-graph/{domain}")]
    public async Task<IActionResult> QueryKnowledgeGraph(string domain, [FromQuery] string? entityId = null, CancellationToken ct = default)
    {
        var result = await _worldExpert.QueryKnowledgeGraphAsync(domain, entityId, ct);
        return Ok(result);
    }

    [HttpPost("simulate")]
    public async Task<IActionResult> RunGrandmasterSimulation([FromBody] SimulationRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.RunGrandmasterSimulationAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("omega-result")]
    public async Task<IActionResult> GetOmegaIntelligenceResult([FromBody] OmegaIntelRequest req, CancellationToken ct = default)
    {
        var result = await _worldExpert.GetOmegaIntelligenceResultAsync(req.Domain, req.CycleCount, ct);
        return Ok(result);
    }

    [HttpGet("prime-brief/{entityId}")]
    public async Task<IActionResult> GetPrimeSovereignBrief(string entityId, CancellationToken ct = default)
    {
        var result = await _worldExpert.GetPrimeSovereignBriefAsync(entityId, ct);
        return Ok(result);
    }

    [HttpPost("ultra-decision")]
    public async Task<IActionResult> GetUltraDecision([FromBody] UltraDecisionRequestBody req, CancellationToken ct = default)
    {
        var result = await _worldExpert.GetUltraDecisionResultAsync(req.DecisionType, req.Context, ct);
        return Ok(result);
    }

    [HttpGet("global-network")]
    public async Task<IActionResult> GetGlobalExpertNetwork(CancellationToken ct = default)
    {
        var result = await _worldExpert.GetGlobalExpertNetworkAsync(ct);
        return Ok(result);
    }

    // Fleet endpoints
    [HttpPost("fleet/deploy")]
    public async Task<IActionResult> DeployFleet([FromBody] FleetDeploymentRequest req, CancellationToken ct = default)
    {
        var result = await _fleet.DeployGrandmasterFleetAsync(req, ct);
        return Ok(result);
    }

    [HttpPost("fleet/coordinate")]
    public async Task<IActionResult> CoordinateFleet([FromBody] FleetCoordinationRequest req, CancellationToken ct = default)
    {
        var result = await _fleet.CoordinateFleetAsync(req, ct);
        return Ok(result);
    }

    [HttpGet("fleet/{fleetId}/status")]
    public async Task<IActionResult> GetFleetStatus(string fleetId, CancellationToken ct = default)
    {
        var result = await _fleet.GetFleetStatusAsync(fleetId, ct);
        return Ok(result);
    }
}

public class MultiDomainAnalysisRequest
{
    public string Domain { get; set; } = string.Empty;
    public List<string> Domains { get; set; } = new();
    public Dictionary<string, object> Context { get; set; } = new();
}

public class ExpertConsensusRequest
{
    public string Question { get; set; } = string.Empty;
    public List<string> ExpertDomains { get; set; } = new();
}

public class WorldExpertReportRequest
{
    public string EntityId { get; set; } = string.Empty;
    public string ReportType { get; set; } = "FULL";
}

public class EliteIntelBriefRequest
{
    public string Scope { get; set; } = string.Empty;
    public string ClassificationLevel { get; set; } = "PRIME";
}

public class StrategicForecastRequest
{
    public string Domain { get; set; } = string.Empty;
    public int HorizonDays { get; set; } = 90;
}

public class ParallelIntelRequest
{
    public ParallelIntelConfig Config { get; set; } = new();
}

public class OptimizationRequest
{
    public string ObjectiveType { get; set; } = string.Empty;
    public Dictionary<string, object> Constraints { get; set; } = new();
}

public class OmegaIntelRequest
{
    public string Domain { get; set; } = string.Empty;
    public int CycleCount { get; set; } = 40;
}

public class UltraDecisionRequestBody
{
    public string DecisionType { get; set; } = string.Empty;
    public Dictionary<string, object> Context { get; set; } = new();
}
