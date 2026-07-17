using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

/// <summary>
/// KoreNation GoLive orchestrator API — phases 1–24 (REV 7.7.7).
/// Phase 23 (ETERNAL_GOLIVE_SEAL) is irreversible; callers must opt in explicitly.
/// </summary>
[ApiController]
[Route("api/[controller]")]
[AllowAnonymous]
public sealed class KoreNationGoLiveController : ControllerBase
{
    private const string Version = "7.7.7";
    private const int MaxPhase = 24;

    private static readonly IReadOnlyDictionary<int, string> PhaseNames = new Dictionary<int, string>
    {
        [1] = "PRE_GOLIVE_SIMULATION_PURGE",
        [2] = "PRODUCTION_MODE_ENFORCEMENT",
        [3] = "SOVEREIGN_IDENTITY_GOLIVE",
        [4] = "GBCC_GOLIVE",
        [5] = "SENTINEL_LIVE_FIRE",
        [6] = "KORS_READINESS_CHECK",
        [7] = "TREASURY_PRODUCTION_ACTIVATION",
        [8] = "GODMODE_AUTONOMOUS_ACTIVATION",
        [9] = "RAIL_GOLIVE",
        [10] = "NOSTRO_GOLIVE",
        [11] = "CORRIDOR_GOLIVE",
        [12] = "LEDGER_GOLIVE",
        [13] = "BLOCKCHAIN_GOLIVE",
        [14] = "COMPLIANCE_GOLIVE",
        [15] = "OMNIVISION_GOLIVE",
        [16] = "AIML_GOLIVE",
        [17] = "ENTERPRISE_GOLIVE",
        [18] = "WORLD_EXPERT_GOLIVE",
        [19] = "PAYMENT_FACTORY_GOLIVE",
        [20] = "OMEGA_CELESTIAL_GOLIVE",
        [21] = "SOVEREIGN_RUN_ALL_GOLIVE",
        [22] = "KORE_NATION_BROADCAST",
        [23] = "ETERNAL_GOLIVE_SEAL",
        [24] = "POST_GOLIVE_VERIFICATION",
    };

    private readonly IKoreNationGoLiveOrchestrator _goLive;
    private readonly ILogger<KoreNationGoLiveController> _logger;

    public KoreNationGoLiveController(
        IKoreNationGoLiveOrchestrator goLive,
        ILogger<KoreNationGoLiveController> logger)
    {
        _goLive = goLive;
        _logger = logger;
    }

    [HttpGet("status")]
    public async Task<IActionResult> GetStatus(CancellationToken ct)
    {
        var readiness = await _goLive.CheckGoLiveReadinessAsync(ct);
        return Ok(new
        {
            service = "KoreNationGoLive",
            version = Version,
            revision = Version,
            totalPhases = MaxPhase,
            readiness,
            phaseCatalog = PhaseNames.Select(p => new { phase = p.Key, name = p.Value }),
            timestamp = DateTime.UtcNow,
        });
    }

    [HttpPost("phases/execute")]
    public async Task<IActionResult> ExecutePhases(
        [FromBody] GoLivePhasesExecuteRequest request,
        CancellationToken ct)
    {
        var fromPhase = request.FromPhase <= 0 ? 1 : request.FromPhase;
        var toPhase = request.ToPhase <= 0 ? MaxPhase : request.ToPhase;
        var actor = string.IsNullOrWhiteSpace(request.RequestedBy) ? "system" : request.RequestedBy.Trim();

        if (fromPhase < 1 || toPhase > MaxPhase || fromPhase > toPhase)
        {
            return BadRequest(new
            {
                success = false,
                error = $"Invalid phase range {fromPhase}-{toPhase}. Must be 1-{MaxPhase} with fromPhase <= toPhase.",
            });
        }

        if (toPhase >= 23 && !request.IncludeEternalSeal)
        {
            return BadRequest(new
            {
                success = false,
                error = "Phases 23–24 require includeEternalSeal=true (irreversible eternal seal).",
            });
        }

        _logger.LogWarning(
            "[KoreNationGoLive] Execute phases {From}-{To} requested by {Actor}",
            fromPhase, toPhase, actor);

        var executionId = $"GOLIVE-PHASES-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var results = new List<GoLivePhaseResult>();
        var failed = 0;

        for (var phase = fromPhase; phase <= toPhase; phase++)
        {
            if (!PhaseNames.TryGetValue(phase, out var phaseName))
            {
                return BadRequest(new { success = false, error = $"Unknown phase {phase}" });
            }

            var result = await _goLive.ExecuteGoLivePhaseAsync(phase, phaseName, ct);
            results.Add(result);
            if (!result.Success)
            {
                failed++;
            }
        }

        var success = failed == 0;
        return Ok(new
        {
            success,
            executionId,
            actor,
            fromPhase,
            toPhase,
            phasesExecuted = results.Count,
            phasesFailed = failed,
            includeEternalSeal = request.IncludeEternalSeal,
            results,
            timestamp = DateTime.UtcNow,
        });
    }

    public sealed class GoLivePhasesExecuteRequest
    {
        public string RequestedBy { get; set; } = "Bryan Wayne Maiden";
        public int FromPhase { get; set; } = 1;
        public int ToPhase { get; set; } = 22;
        public bool IncludeEternalSeal { get; set; }
    }
}
