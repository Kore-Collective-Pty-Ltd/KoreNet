using BRYAN.Module.Models;
using BRYAN.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace BRYAN.Module.Controllers;

[ApiController]
[Route("bryan")]
[Produces("application/json")]
public sealed class BryanController : ControllerBase
{
    private readonly IRiskScoringEngine _risk;
    private readonly IDecisionEngine _decision;
    private readonly ISystemIntelligenceService _intelligence;
    private readonly IAiOrchestrationService _orchestration;
    private readonly ILogger<BryanController> _logger;

    public BryanController(
        IRiskScoringEngine risk,
        IDecisionEngine decision,
        ISystemIntelligenceService intelligence,
        IAiOrchestrationService orchestration,
        ILogger<BryanController> logger)
    {
        _risk = risk;
        _decision = decision;
        _intelligence = intelligence;
        _orchestration = orchestration;
        _logger = logger;
    }

    /// <summary>POST /bryan/risk/score — Submit entity for risk scoring.</summary>
    [HttpPost("risk/score")]
    [ProducesResponseType(typeof(RiskScore), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Score([FromBody] RiskAssessmentRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var score = await _risk.ScoreAsync(request, ct);
        return Ok(score);
    }

    /// <summary>GET /bryan/risk/history/{entityId} — Get recent risk scores for entity.</summary>
    [HttpGet("risk/history/{entityId}")]
    [ProducesResponseType(typeof(IReadOnlyList<RiskScore>), 200)]
    public async Task<IActionResult> GetRiskHistory(string entityId, CancellationToken ct) =>
        Ok(await _risk.GetRecentScoresAsync(entityId, ct));

    /// <summary>POST /bryan/decision — Request a decision from B.R.Y.A.N.</summary>
    [HttpPost("decision")]
    [ProducesResponseType(typeof(DecisionOutcome), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Decide([FromBody] DecisionRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var outcome = await _decision.DecideAsync(request, ct);
        return Ok(outcome);
    }

    /// <summary>POST /bryan/intelligence/query — Query B.R.Y.A.N. for domain intelligence.</summary>
    [HttpPost("intelligence/query")]
    [ProducesResponseType(typeof(IntelligenceResponse), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> QueryIntelligence([FromBody] IntelligenceQuery query, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var response = await _intelligence.QueryAsync(query, ct);
        return Ok(response);
    }

    /// <summary>POST /bryan/orchestrate — AI orchestration endpoint.</summary>
    [HttpPost("orchestrate")]
    [ProducesResponseType(typeof(IntelligenceResponse), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Orchestrate([FromBody] IntelligenceQuery query, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var response = await _orchestration.OrchestrateAsync(query, ct);
        return Ok(response);
    }

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "BRYAN" });
}
