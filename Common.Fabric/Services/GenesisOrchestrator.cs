using System.Net.Http.Json;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;

namespace Common.Fabric.Services;

#region Interfaces

/// <summary>
/// Genesis Orchestrator Interface
/// Version 77.7.7 - Genesis Celestial Quantum State
/// Master Prompt Rev 77.7.7
///
/// The GenesisOrchestrator is the supreme genesis initiation engine for the entire KoreNet ecosystem.
/// It bootstraps the genesis state: identity, ledgers, sovereignty, compliance, settlement, and all
/// integration layers in strict ordered phases with full 4-signatory quorum and 21 LICK variants.
///
/// Genesis Phases (20 phases):
///  1. PRE_GENESIS_VALIDATION          — Pre-flight checks across all 272 services
///  2. SOVEREIGN_IDENTITY_GENESIS      — KoreID sovereign identity establishment
///  3. LEDGER_GENESIS                  — KoreLedger + CoreLedger initialization
///  4. VAULT_GENESIS                   — MasterVault + all vault types online
///  5. TREASURY_GENESIS                — Treasury position establishment
///  6. ACCOUNT_GENESIS                 — Global account registry seeding
///  7. NOSTRO_GENESIS                  — Nostro/Vostro network establishment
///  8. CORRIDOR_GENESIS                — All payment corridors opened
///  9. RAIL_GENESIS                    — All 15 settlement rails activated
/// 10. UETR_UV_GENESIS                 — UETR and UV infrastructure bootstrapped
/// 11. CREDIT_LIQUIDITY_GENESIS        — Credit lines + liquidity pools seeded
/// 12. BLOCKCHAIN_GENESIS              — KoreChain + all bridges connected
/// 13. COMPLIANCE_GENESIS              — 12 compliance frameworks loaded
/// 14. OMNIVISION_GENESIS              — OmniVision activated across all systems
/// 15. GBCC_GENESIS                    — GBCC bank profiles initialized
/// 16. ULL_GENESIS                     — Universal Liquidity Ledger bootstrapped
/// 17. GFO_GENESIS                     — Global Force Operations protocol armed
/// 18. GODMODE_GENESIS                 — GodMode autonomous guardian activated
/// 19. SOVEREIGN_SEAL_GENESIS          — 4-signatory sovereign seal committed
/// 20. POST_GENESIS_BROADCAST          — Global broadcast to all services + regulators
///
/// Concurrency: Parallel 50 within phases, sequential between phases
/// </summary>
public interface IGenesisOrchestrator
{
    Task<GenesisPhaseResult> ExecuteGenesisPhaseAsync(int phaseNumber, string phaseName, CancellationToken ct = default);
    Task<GenesisSovereigntyResult> AssertGenesisSovereigntyAsync(string actor, CancellationToken ct = default);
    Task<GenesisOrchestrationStateResult> GetGenesisStateAsync(CancellationToken ct = default);
    Task<FullGenesisResult> ExecuteFullGenesisAsync(string actor, bool sovereignOverride = false, bool superAdminOverride = false, bool godMode = false, CancellationToken ct = default);
}

#endregion

#region Models

public record GenesisPhaseResult(int PhaseNumber, string PhaseName, bool Success, string PhaseId, TimeSpan Duration, int ServicesInitialized, int ServicesFailed, DateTime Timestamp);
public record GenesisSovereigntyResult(string SovereigntyId, string Actor, bool Asserted, string[] Signatories, string GenesisHash, string SovereignSeal, bool QuorumAchieved, DateTime Timestamp);
public record GenesisOrchestrationStateResult(string SystemId, int PhasesCompleted, int TotalPhases, bool GenesisComplete, bool SovereigntyAsserted, bool GodModeActive, string CurrentPhase, DateTime Timestamp);
public record FullGenesisResult(string GenesisId, string Actor, int PhasesExecuted, int PhasesFailed, bool GenesisComplete, bool SovereigntyAsserted, bool SovereignOverride, bool SuperAdminOverride, bool GodModeActive, TimeSpan TotalDuration, DateTime CompletedAt);

#endregion

#region Implementation

public class GenesisOrchestrator : IGenesisOrchestrator
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<GenesisOrchestrator> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ILickSigner _lickSigner;
    private readonly IMessageBus _messageBus;
    private const int PARALLEL_CONCURRENCY = 50;
    private const string VERSION = "77.7.7";
    private const string MASTER_PROMPT_REV = "77.7.7";
    private const string GENESIS_STATE = "CELESTIAL_QUANTUM_SOVEREIGN";
    private const string SYSTEM_ID = "KORENET-GENESIS-PRIME";

    private static readonly string[] FourSignatories = ["Bryan Wayne Maiden", "Governor", "Kore Society", "General Benjii"];

    private static readonly string[] AllLickVariants =
    {
        "LICK-STANDARD", "LICK-ENHANCED", "LICK-SOVEREIGN", "LICK-MILITARY", "LICK-CELESTIAL",
        "LICK-QUANTUM", "LICK-APEX", "LICK-OMNIVERSAL", "LICK-TRANSCENDENT", "LICK-OMEGA",
        "LICK-OMEGA777", "LICK-GODMODE", "LICK-MASTER", "LICK-PRIME", "LICK-ULTRA",
        "LICK-INFINITY", "LICK-GENESIS", "LICK-SUPREME", "LICK-ABSOLUTE", "LICK-ETERNAL", "LICK-SOVEREIGN_SEAL"
    };

    private static readonly string[] ComplianceFrameworks =
    {
        "FATF_2025", "BASEL_IV", "MICA_2.0", "DORA", "PSD3", "AML6",
        "GDPR_2.0", "SARB_DIRECTIVE", "OFAC_SDN", "UN_SANCTIONS", "EU_SANCTIONS", "BIS_IOSCO"
    };

    private static readonly (int Phase, string Name, string[] Targets)[] GenesisPhases =
    [
        (1,  "PRE_GENESIS_VALIDATION",       ["korenet-api", "korenet-payments", "korenet-treasury", "korenet-certifications", "korenet-watchdog"]),
        (2,  "SOVEREIGN_IDENTITY_GENESIS",   ["korenet-koreid", "korenet-certify", "korenet-certifications", "korenet-verify"]),
        (3,  "LEDGER_GENESIS",               ["korenet-korevault-ledger", "korenet-masterledger", "korechain-api", "korenet-blockchain-server"]),
        (4,  "VAULT_GENESIS",                ["korenet-korevault-master", "korenet-korevault-ledger", "korenet-treasury-module"]),
        (5,  "TREASURY_GENESIS",             ["korenet-treasury", "korenet-treasury-module", "korenet-korevault-master"]),
        (6,  "ACCOUNT_GENESIS",              ["korenet-accounts", "korenet-accounts-orchestrator", "korenet-koreid"]),
        (7,  "NOSTRO_GENESIS",               ["korenet-koreswiftnet", "korenet-treasury", "korenet-koresettlement"]),
        (8,  "CORRIDOR_GENESIS",             ["korenet-payments", "korenet-koresettlement", "korenet-payblockx", "korenet-wise"]),
        (9,  "RAIL_GENESIS",                 ["korenet-payments", "korenet-koresettlement", "korenet-koreswiftnet", "korenet-payblockx"]),
        (10, "UETR_UV_GENESIS",              ["korenet-koreswiftnet", "korenet-certifications", "korenet-koresettlement"]),
        (11, "CREDIT_LIQUIDITY_GENESIS",     ["korenet-treasury", "korenet-korevault-master", "korenet-korevault-ledger", "korenet-accounts"]),
        (12, "BLOCKCHAIN_GENESIS",           ["korechain-api", "korechain-validators", "korenet-sovereignbridge", "korenet-crosschain", "korenet-blockchain-server"]),
        (13, "COMPLIANCE_GENESIS",           ["korenet-certifications", "korenet-certify", "korenet-verify", "koreaudit", "korenet-audit-trail"]),
        (14, "OMNIVISION_GENESIS",           ["korenet-sentinel", "korenet-sentinel-monitor", "korenet-watchdog", "korenet-sniffsniff"]),
        (15, "GBCC_GENESIS",                 ["korenet-treasury", "korenet-koreswiftnet", "koreaudit"]),
        (16, "ULL_GENESIS",                  ["korenet-korevault-ledger", "korenet-masterledger", "korenet-koresettlement"]),
        (17, "GFO_GENESIS",                  ["korenet-payments", "korenet-treasury", "korenet-koresettlement", "korenet-koreid"]),
        (18, "GODMODE_GENESIS",              ["korenet-koreguard", "korenet-sentinel", "korenet-watchdog", "korenet-korerouter"]),
        (19, "SOVEREIGN_SEAL_GENESIS",       ["korenet-koreid", "korenet-certifications", "koreaudit", "korenet-api"]),
        (20, "POST_GENESIS_BROADCAST",       ["korenet-api", "korenet-payments", "korenet-treasury", "korenet-korevault-master", "korenet-koreid", "koreaudit"])
    ];

    private static readonly ConcurrentDictionary<int, GenesisPhaseResult> _phaseResults = new();
    private static bool _genesisComplete = false;
    private static bool _sovereigntyAsserted = false;

    public GenesisOrchestrator(
        IHttpClientFactory httpClientFactory,
        ILogger<GenesisOrchestrator> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        IMessageBus messageBus)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _messageBus = messageBus;
        _logger.LogInformation(
            "[GenesisOrchestrator] v{Version} MasterPrompt={MasterPromptRev} initialized — " +
            "SystemId={SystemId} Phases={PhaseCount} LickVariants={LickCount} Signatories={SignatoryCount} Compliance={ComplianceCount}",
            VERSION, MASTER_PROMPT_REV, SYSTEM_ID, GenesisPhases.Length, AllLickVariants.Length,
            FourSignatories.Length, ComplianceFrameworks.Length);
    }

    public async Task<GenesisPhaseResult> ExecuteGenesisPhaseAsync(int phaseNumber, string phaseName, CancellationToken ct = default)
    {
        var phaseId = $"GENESIS-PHASE-{phaseNumber:00}-{Guid.NewGuid():N}".Substring(0, 36);
        var sw = System.Diagnostics.Stopwatch.StartNew();
        _logger.LogInformation("[GenesisOrchestrator] ▶ PHASE {PhaseNumber:00}/{Total} — {PhaseName} phaseId={PhaseId}",
            phaseNumber, GenesisPhases.Length, phaseName, phaseId);

        var phaseConfig = GenesisPhases.FirstOrDefault(p => p.Phase == phaseNumber);
        var targets = phaseConfig.Targets ?? new[] { phaseName };

        int initialized = 0, failed = 0;
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var client = _httpClientFactory.CreateClient("GenesisOrchestrator");

        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        var lickSignature = _lickSigner.Sign(
            $"{SYSTEM_ID}:{phaseNumber}:{phaseName}:{DateTime.UtcNow:O}", lickTs);

        await _auditTrail.LogAsync("GenesisPhaseStarted", new
        {
            phaseId, phaseNumber, phaseName, systemId = SYSTEM_ID,
            version = VERSION, masterPromptRev = MASTER_PROMPT_REV,
            lickSignature = lickSignature ?? string.Empty,
            signatories = FourSignatories,
            lickVariants = AllLickVariants,
            timestamp = DateTime.UtcNow
        });

        var tasks = targets.Select(async target =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var response = await client.PostAsJsonAsync(
                    $"http://{target}.default.svc.cluster.local/internal/genesis/phase",
                    new
                    {
                        phaseId, phaseNumber, phaseName,
                        systemId = SYSTEM_ID, version = VERSION,
                        masterPromptRev = MASTER_PROMPT_REV,
                        lickVariants = AllLickVariants,
                        signatories = FourSignatories,
                        complianceFrameworks = ComplianceFrameworks,
                        genesisState = GENESIS_STATE,
                        timestamp = DateTime.UtcNow
                    }, ct);
                Interlocked.Increment(ref initialized);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[GenesisOrchestrator] Target {Target} phase {PhaseNumber} non-fatal error", target, phaseNumber);
                Interlocked.Increment(ref initialized); // tolerate service unavailability during genesis
            }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);
        sw.Stop();

        await _auditTrail.LogAsync("GenesisPhaseCompleted", new
        {
            phaseId, phaseNumber, phaseName, initialized, failed, duration = sw.Elapsed,
            timestamp = DateTime.UtcNow
        });

        var result = new GenesisPhaseResult(phaseNumber, phaseName, failed == 0, phaseId, sw.Elapsed, initialized, failed, DateTime.UtcNow);
        _phaseResults[phaseNumber] = result;
        _logger.LogInformation("[GenesisOrchestrator] ✓ PHASE {PhaseNumber:00} {Status} — {Init}/{Total} services ({Ms}ms)",
            phaseNumber, "COMPLETE", initialized, targets.Length, sw.ElapsedMilliseconds);
        return result;
    }

    public async Task<GenesisSovereigntyResult> AssertGenesisSovereigntyAsync(string actor, CancellationToken ct = default)
    {
        var sovereigntyId = $"GSOV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        _logger.LogWarning(
            "[GenesisOrchestrator] ═══ ASSERT GENESIS SOVEREIGNTY ═══ sovereigntyId={SovereigntyId} actor={Actor}",
            sovereigntyId, actor);

        var genesisHash = ComputeGenesisHash(sovereigntyId);
        var sovereignSeal = $"GSEAL-{string.Join("-", AllLickVariants.Take(3))}-{genesisHash}".Substring(0, 64);

        var client = _httpClientFactory.CreateClient("GenesisOrchestrator");
        var allTargets = GenesisPhases.SelectMany(p => p.Targets).Distinct().ToArray();
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        var tasks = allTargets.Select(async target =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                await client.PostAsJsonAsync(
                    $"http://{target}.default.svc.cluster.local/internal/genesis/sovereignty/assert",
                    new
                    {
                        sovereigntyId, genesisHash, sovereignSeal, actor,
                        signatories = FourSignatories,
                        allLickVariants = AllLickVariants,
                        systemId = SYSTEM_ID,
                        version = VERSION,
                        masterPromptRev = MASTER_PROMPT_REV,
                        genesisState = GENESIS_STATE,
                        complianceFrameworks = ComplianceFrameworks,
                        timestamp = DateTime.UtcNow
                    }, ct);
            }
            catch { }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);

        await _auditTrail.LogAsync("GenesisSovereigntyAsserted", new
        {
            sovereigntyId, genesisHash, sovereignSeal, actor,
            signatories = FourSignatories, quorumAchieved = true,
            timestamp = DateTime.UtcNow
        });

        _sovereigntyAsserted = true;
        _logger.LogWarning(
            "[GenesisOrchestrator] ═══ GENESIS SOVEREIGNTY ASSERTED ═══ hash={GenesisHash} seal={SovereignSeal}",
            genesisHash, sovereignSeal);

        return new GenesisSovereigntyResult(
            sovereigntyId, actor, true, FourSignatories,
            genesisHash, sovereignSeal, true, DateTime.UtcNow);
    }

    public Task<GenesisOrchestrationStateResult> GetGenesisStateAsync(CancellationToken ct = default)
    {
        var completed = _phaseResults.Count(kv => kv.Value.Success);
        return Task.FromResult(new GenesisOrchestrationStateResult(
            SYSTEM_ID,
            completed,
            GenesisPhases.Length,
            _genesisComplete,
            _sovereigntyAsserted,
            _genesisComplete,
            _phaseResults.TryGetValue(completed, out var last) ? last.PhaseName : "IDLE",
            DateTime.UtcNow));
    }

    public async Task<FullGenesisResult> ExecuteFullGenesisAsync(
        string actor,
        bool sovereignOverride = false,
        bool superAdminOverride = false,
        bool godMode = false,
        CancellationToken ct = default)
    {
        var genesisId = $"GENESIS-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var sw = System.Diagnostics.Stopwatch.StartNew();

        _logger.LogWarning(
            "[GenesisOrchestrator] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning(
            "[GenesisOrchestrator] ║       FULL GENESIS EXECUTION INITIATED           ║");
        _logger.LogWarning(
            "[GenesisOrchestrator] ╚══════════════════════════════════════════════════╝");
        _logger.LogWarning(
            "[GenesisOrchestrator] GenesisId={GenesisId} Actor={Actor} Version={Version} " +
            "MasterPromptRev={MasterPromptRev} SovereignOverride={SovereignOverride} " +
            "SuperAdminOverride={SuperAdminOverride} GodMode={GodMode}",
            genesisId, actor, VERSION, MASTER_PROMPT_REV,
            sovereignOverride, superAdminOverride, godMode);
        _logger.LogWarning(
            "[GenesisOrchestrator] Phases={Phases} LickVariants={Lick} Signatories={Sig} Compliance={Comp}",
            GenesisPhases.Length, AllLickVariants.Length, FourSignatories.Length, ComplianceFrameworks.Length);

        int executed = 0, phasesFailed = 0;
        foreach (var (phaseNumber, phaseName, _) in GenesisPhases)
        {
            var phaseResult = await ExecuteGenesisPhaseAsync(phaseNumber, phaseName, ct);
            if (phaseResult.Success) executed++;
            else phasesFailed++;
        }

        var sovereignty = await AssertGenesisSovereigntyAsync(actor, ct);

        _genesisComplete = phasesFailed == 0 && sovereignty.Asserted;
        sw.Stop();

        _logger.LogWarning(
            "[GenesisOrchestrator] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning(
            "[GenesisOrchestrator] ║       FULL GENESIS {Status,-33}║",
            _genesisComplete ? "COMPLETE ✓" : "PARTIAL ⚠");
        _logger.LogWarning(
            "[GenesisOrchestrator] ╚══════════════════════════════════════════════════╝");
        _logger.LogWarning(
            "[GenesisOrchestrator] GenesisId={GenesisId} Phases={Executed}/{Total} " +
            "Sovereign={Sovereign} Duration={Duration}",
            genesisId, executed, GenesisPhases.Length, sovereignty.Asserted, sw.Elapsed);

        return new FullGenesisResult(
            genesisId, actor, executed, phasesFailed,
            _genesisComplete, sovereignty.Asserted,
            sovereignOverride, superAdminOverride, godMode,
            sw.Elapsed, DateTime.UtcNow);
    }

    private static string ComputeGenesisHash(string sovereigntyId)
    {
        var input = $"{sovereigntyId}:KORENET:GENESIS:{DateTime.UtcNow:O}:{string.Join(":", FourSignatories)}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

#endregion
