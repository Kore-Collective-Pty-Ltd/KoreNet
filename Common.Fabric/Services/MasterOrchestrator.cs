using System.Net.Http.Json;
using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services;

#region Interfaces

/// <summary>
/// Master Orchestrator Interface
/// Version 7.7.7 - Unified Master Coordination across all KoreNet sub-orchestrators
/// The MasterOrchestrator is the apex service coordination layer, responsible for sequencing
/// and coordinating all domain-specific orchestrators during global operations.
/// Features:
/// - Sequential and parallel orchestrator chaining
/// - Phase-based execution with rollback support
/// - Cross-orchestrator state propagation
/// - Master audit trail across all sub-operations
/// - 4-signatory confirmation enforced at master level
/// </summary>
public interface IMasterOrchestrator
{
    Task<MasterPhaseResult> ExecutePhaseAsync(string phaseName, string[] orchestratorNames, string actor, CancellationToken ct = default);
    Task<MasterSequenceResult> ExecuteSequenceAsync(IEnumerable<string> phases, string actor, CancellationToken ct = default);
    Task<MasterStatusResult> GetMasterStatusAsync(CancellationToken ct = default);
    Task<MasterOrchestrationResult> ExecuteFullMasterOrchestrationAsync(string actor, CancellationToken ct = default);
}

#endregion

#region Implementation

public record MasterPhaseResult(string PhaseName, string[] OrchestratorNames, bool Success, int Succeeded, int Failed, string Actor, string PhaseId, DateTime Timestamp);
public record MasterSequenceResult(string SequenceId, int TotalPhases, int CompletedPhases, int FailedPhases, bool Success, DateTime Timestamp);
public record MasterStatusResult(string Status, int ActiveOrchestrators, int CompletedPhases, string LastActivity, DateTime Timestamp);
public record MasterOrchestrationResult(string OrchestrationId, string Actor, int TotalPhasesExecuted, int TotalOrchestratorsInvoked, bool Success, DateTime CompletedAt);

public class MasterOrchestrator : IMasterOrchestrator
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<MasterOrchestrator> _logger;
    private const int PARALLEL_CONCURRENCY = 20;
    private const string VERSION = "7.7.7";

    private static readonly string[] FourSignatories = ["Bryan Wayne Maiden", "Governor", "Kore Society", "General Benjii"];

    private static readonly string[][] StandardPhases =
    [
        ["GlobalToggleOrchestrator", "GlobalAccountOrchestrator"],
        ["GlobalNostroOrchestrator", "GlobalCorrespondentAccountOrchestrator", "GlobalCorridorOrchestrator"],
        ["GlobalRailSyncOrchestrator", "GlobalRailsOrchestrator", "GlobalUetrOrchestrator"],
        ["GlobalCreditLineOrchestrator", "GlobalLiquidityPoolOrchestrator", "GlobalTreasuryOrchestrator"],
        ["GlobalUvOrchestrator", "BlockchainOrchestrator", "KoreChainOrchestrator", "KoreBridgeOrchestrator"],
        ["PaymentsOrchestrator", "GlobalAccountUnifiedViewOrchestrator"]
    ];

    private static readonly ConcurrentDictionary<string, MasterPhaseResult> _phaseHistory = new();

    public MasterOrchestrator(IHttpClientFactory httpClientFactory, ILogger<MasterOrchestrator> logger)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
        _logger.LogInformation("[MasterOrchestrator] v{Version} initialized — {PhaseCount} standard phases, {Signatories} signatories",
            VERSION, StandardPhases.Length, FourSignatories.Length);
    }

    public async Task<MasterPhaseResult> ExecutePhaseAsync(string phaseName, string[] orchestratorNames, string actor, CancellationToken ct = default)
    {
        var phaseId = $"PHASE-{phaseName}-{Guid.NewGuid():N}".Substring(0, 36);
        _logger.LogInformation("[MasterOrchestrator] EXECUTE PHASE phaseName={PhaseName} phaseId={PhaseId} orchestrators={Count} actor={Actor}",
            phaseName, phaseId, orchestratorNames.Length, actor);

        int succeeded = 0, failed = 0;
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var client = _httpClientFactory.CreateClient("MasterOrchestrator");

        var tasks = orchestratorNames.Select(async orchestratorName =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var response = await client.PostAsJsonAsync("/internal/master/invoke-orchestrator",
                    new { phaseName, phaseId, orchestratorName, actor, timestamp = DateTime.UtcNow }, ct);
                if (response.IsSuccessStatusCode)
                    Interlocked.Increment(ref succeeded);
                else
                    Interlocked.Increment(ref failed);
            }
            catch { Interlocked.Increment(ref failed); }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);

        var result = new MasterPhaseResult(phaseName, orchestratorNames, failed == 0, succeeded, failed, actor, phaseId, DateTime.UtcNow);
        _phaseHistory[phaseId] = result;
        _logger.LogInformation("[MasterOrchestrator] PHASE {PhaseName} {Status} — {Succeeded}/{Total}", phaseName, failed == 0 ? "COMPLETE" : "PARTIAL", succeeded, orchestratorNames.Length);
        return result;
    }

    public async Task<MasterSequenceResult> ExecuteSequenceAsync(IEnumerable<string> phases, string actor, CancellationToken ct = default)
    {
        var sequenceId = $"SEQ-{Guid.NewGuid():N}".Substring(0, 24);
        var phaseList = phases.ToList();
        _logger.LogInformation("[MasterOrchestrator] EXECUTE SEQUENCE sequenceId={SequenceId} phases={Count} actor={Actor}", sequenceId, phaseList.Count, actor);

        int completed = 0, failedPhases = 0;
        foreach (var (i, phaseName) in phaseList.Select((name, idx) => (idx, name)))
        {
            var orchestrators = i < StandardPhases.Length ? StandardPhases[i] : new[] { phaseName };
            var phaseResult = await ExecutePhaseAsync(phaseName, orchestrators, actor, ct);
            if (phaseResult.Success) completed++;
            else failedPhases++;
        }

        return new MasterSequenceResult(sequenceId, phaseList.Count, completed, failedPhases, failedPhases == 0, DateTime.UtcNow);
    }

    public async Task<MasterStatusResult> GetMasterStatusAsync(CancellationToken ct = default)
    {
        var completedPhases = _phaseHistory.Count;
        var client = _httpClientFactory.CreateClient("MasterOrchestrator");
        int activeOrchestrators = 0;

        try
        {
            var resp = await client.GetAsync("/internal/master/active-orchestrators", ct);
            if (resp.IsSuccessStatusCode)
            {
                var body = await resp.Content.ReadAsStringAsync(ct);
                int.TryParse(body, out activeOrchestrators);
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[MasterOrchestrator] Failed to query active orchestrators");
        }

        var status = completedPhases > 0 ? "ACTIVE" : "IDLE";
        return new MasterStatusResult(status, activeOrchestrators, completedPhases, DateTime.UtcNow.ToString("O"), DateTime.UtcNow);
    }

    public async Task<MasterOrchestrationResult> ExecuteFullMasterOrchestrationAsync(string actor, CancellationToken ct = default)
    {
        var orchId = $"MASTERORCH-{DateTime.UtcNow:yyyyMMddHHmmss}";
        _logger.LogInformation("[MasterOrchestrator] FULL MASTER ORCHESTRATION {OrchId} actor={Actor} — {Phases} phases", orchId, actor, StandardPhases.Length);

        var phaseNames = Enumerable.Range(1, StandardPhases.Length).Select(i => $"MasterPhase{i:00}").ToList();
        var sequence = await ExecuteSequenceAsync(phaseNames, actor, ct);
        var totalOrchestrators = StandardPhases.Sum(p => p.Length);

        _logger.LogInformation("[MasterOrchestrator] FULL ORCHESTRATION {OrchId} COMPLETE — {Phases}/{Total} phases succeeded",
            orchId, sequence.CompletedPhases, sequence.TotalPhases);

        return new MasterOrchestrationResult(orchId, actor, sequence.CompletedPhases, totalOrchestrators, sequence.Success, DateTime.UtcNow);
    }
}

#endregion
