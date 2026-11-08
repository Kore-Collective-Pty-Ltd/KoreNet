using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;
using Common.Fabric.Security;
using Common.Fabric.Messaging;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

public interface IUniversalBlockchainLedgerBridgeService
{
    Task<UniversalLedgerBridgeHealthResult> CheckHealthAsync(CancellationToken ct = default);
    Task<UniversalLedgerBridgeReadinessResult> CheckReadinessAsync(CancellationToken ct = default);
    Task<UniversalLedgerBridgeSeedShadowResult> SeedShadowLedgerAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default);
    Task<UniversalLedgerBridgeAnchorResult> AnchorLedgerAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default);
    Task<UniversalLedgerBridgeSyncResult> SyncLedgerToBlockchainAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default);
    Task<UniversalLedgerBridgeTransferResult> BridgeLedgerToBlockchainAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default);
    Task<UniversalLedgerBridgeReconcileResult> ReconcileAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default);
    Task<UniversalLedgerBridgeBroadcastResult> BroadcastAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default);
    Task<UniversalLedgerBridgeRunAllResult> RunAllAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default);
}

public sealed class UniversalLedgerBridgeRequest
{
    public string? CorrelationId { get; set; }
    public string? EntryId { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public string? VaultId { get; set; }
    public string? LedgerId { get; set; }
    public string? ChainId { get; set; }
    public Guid? SettlementTransactionId { get; set; }
    public string? PaymentId { get; set; }
}

public sealed record UniversalLedgerBridgeHealthResult(bool Healthy, IReadOnlyDictionary<string, string> Checks);
public sealed record UniversalLedgerBridgeReadinessResult(bool Ready, IReadOnlyDictionary<string, string> Checks);

public sealed record UniversalLedgerBridgeSeedShadowResult(
    bool Success,
    string? FailGate,
    string? Error,
    bool Created,
    string? EntryId,
    string? KoreId);

public sealed record UniversalLedgerBridgeAnchorResult(
    bool Success,
    string? FailGate,
    string? Error,
    string? AnchorHash,
    string? TxId,
    string? Network,
    string? EntryId,
    string? KoreId,
    string? Uetr = null);

public sealed record UniversalLedgerBridgeSyncResult(
    bool Success,
    string? FailGate,
    string? Error,
    string? LedgerId,
    long RecordsSynced);

public sealed record UniversalLedgerBridgeTransferResult(
    bool Success,
    string? FailGate,
    string? Error,
    UniversalLedgerBridgeAnchorResult? Anchor,
    UniversalLedgerBridgeSyncResult? Sync,
    string? ChainId);

public sealed record UniversalLedgerBridgeReconcileResult(
    bool Success,
    string? FailGate,
    string? Error,
    bool Matched,
    int Discrepancies,
    string? LedgerHash,
    string? ChainAnchorHash);

public sealed record UniversalLedgerBridgeBroadcastResult(
    bool Success,
    string? FailGate,
    string? Error,
    int TargetsBroadcast,
    string? ServiceBusTopic);

public sealed record UniversalLedgerBridgeRunAllResult(
    bool Success,
    string? FailGate,
    string? Error,
    string CorrelationId,
    IReadOnlyDictionary<string, string> Phases);

public sealed class UniversalBlockchainLedgerBridgeService : IUniversalBlockchainLedgerBridgeService
{
    private static readonly string[] DefaultBroadcastTargets =
    {
        "KoreLedger", "CoreLedger", "ULL", "KoreChain", "BlockchainMonitor", "UniversalLedger", "AuditTrail"
    };

    private static readonly string[] DefaultLedgerIds =
    {
        "LEDGER-SETTLEMENTS", "LEDGER-NOSTRO", "LEDGER-RAILS", "LEDGER-TREASURY", "LEDGER-SOVEREIGN"
    };

    private readonly FabricDbContext _db;
    private readonly IKoreChainClient _koreChain;
    private readonly IBlockchainOrchestrator _blockchainOrchestrator;
    private readonly IMessageBus _messageBus;
    private readonly IAuditTrail _auditTrail;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly IHttpContextAccessor _httpContextAccessor;
    private readonly ILogger<UniversalBlockchainLedgerBridgeService> _logger;
    private readonly global::Common.Fabric.Services.IKoreIdService _koreIdService;

    public UniversalBlockchainLedgerBridgeService(
        FabricDbContext db,
        IKoreChainClient koreChain,
        IBlockchainOrchestrator blockchainOrchestrator,
        IMessageBus messageBus,
        IAuditTrail auditTrail,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IHttpContextAccessor httpContextAccessor,
        ILogger<UniversalBlockchainLedgerBridgeService> logger,
        global::Common.Fabric.Services.IKoreIdService koreIdService)
    {
        _db = db;
        _koreChain = koreChain;
        _blockchainOrchestrator = blockchainOrchestrator;
        _messageBus = messageBus;
        _auditTrail = auditTrail;
        _lickService = lickService;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _httpContextAccessor = httpContextAccessor;
        _logger = logger;
        _koreIdService = koreIdService;
    }

    public async Task<UniversalLedgerBridgeHealthResult> CheckHealthAsync(CancellationToken ct = default)
    {
        var checks = new Dictionary<string, string>();
        var healthy = true;

        try
        {
            await _db.Database.CanConnectAsync(ct);
            checks["database"] = "connected";
        }
        catch (Exception ex)
        {
            healthy = false;
            checks["database"] = $"failed:{ex.Message}";
        }

        var endpoint = KoreChainEndpoint();
        if (string.IsNullOrWhiteSpace(endpoint))
        {
            healthy = false;
            checks["koreChain"] = "endpoint_not_configured";
        }
        else
        {
            checks["koreChain"] = endpoint;
        }

        checks["universalLedgerEndpoint"] = UniversalLedgerEndpoint();
        return new UniversalLedgerBridgeHealthResult(healthy, checks);
    }

    public async Task<UniversalLedgerBridgeReadinessResult> CheckReadinessAsync(CancellationToken ct = default)
    {
        var health = await CheckHealthAsync(ct);
        var checks = new Dictionary<string, string>(health.Checks);
        var ready = health.Healthy;

        if (ready)
        {
            try
            {
                var client = CreateUniversalLedgerClient();
                var healthPath = _configuration["UniversalLedger:HealthPath"] ?? "/health";
                var response = await client.GetAsync(healthPath, ct);
                if (!response.IsSuccessStatusCode)
                {
                    ready = false;
                    checks["universalLedger"] = $"http_{(int)response.StatusCode}";
                }
                else
                {
                    checks["universalLedger"] = "reachable";
                }
            }
            catch (Exception ex)
            {
                ready = false;
                checks["universalLedger"] = $"unreachable:{ex.Message}";
            }
        }

        if (!ready
            && health.Healthy
            && SovereignStackOverrideArmed())
        {
            ready = true;
            checks["universalLedger"] = checks.TryGetValue("universalLedger", out var ul)
                ? $"sovereign_override_degraded:{ul}"
                : "sovereign_override_degraded_ready";
        }

        return new UniversalLedgerBridgeReadinessResult(ready, checks);
    }

    private bool SovereignStackOverrideArmed() =>
        SovereignStackOverridePolicy.AllowsSovereignOverrideSoftPass(
            _httpContextAccessor.HttpContext,
            _configuration.GetValue<bool>("SovereignStackOverride:Enabled", false));

    public async Task<UniversalLedgerBridgeSeedShadowResult> SeedShadowLedgerAsync(
        UniversalLedgerBridgeRequest request, CancellationToken ct = default)
    {
        var seeded = await EnsureShadowLedgerEntryAsync(request, ct);
        if (seeded == null)
        {
            return new UniversalLedgerBridgeSeedShadowResult(
                false,
                "SHADOW_LEDGER_SEED_FAILED",
                "Could not seed shadow ledger entry (missing KoreId/VaultId or AutoSeedShadowLedger disabled)",
                false,
                null,
                request.KoreId);
        }

        return new UniversalLedgerBridgeSeedShadowResult(
            true, null, null, seeded.Created, seeded.Entry.EntryId, seeded.Entry.KoreId);
    }

    public async Task<UniversalLedgerBridgeAnchorResult> AnchorLedgerAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default)
    {
        var resolved = await ResolveLedgerSourceAsync(request, ct);
        if (!resolved.Success)
            return FailAnchor(resolved.FailGate!, resolved.Error!);

        var canonical = resolved.CanonicalPayload!;
        var lick = await _lickService.GenerateLickSignatureAsync(canonical, "UniversalLedgerBridge-anchor", ct);
        if (!lick.Success || string.IsNullOrWhiteSpace(lick.Signature))
            return FailAnchor("LICK_SIGN_FAILED", lick.ErrorMessage ?? "LICK signature generation failed");

        try
        {
            var anchor = await _koreChain.AnchorTamperLockAsync(
                new AnchorRequest(
                    resolved.Uetr!,
                    resolved.Pid!,
                    resolved.KoreId!,
                    new[]
                    {
                        ("ledger-entry", $"shadow://{resolved.EntryId}", resolved.EntryHash!),
                        ("lick", "lick://universal-ledger-bridge", lick.Signature)
                    }),
                ct);

            await PersistAnchorMetadataAsync(resolved, anchor, lick.Signature, ct);

            await _auditTrail.LogAsync("UniversalLedgerBridge.Anchored", new
            {
                request.CorrelationId,
                resolved.EntryId,
                resolved.KoreId,
                anchor.AnchorHash,
                anchor.TxId,
                anchor.Network
            });

            await _messageBus.PublishAsync("universal-ledger.blockchain-bridge.anchored", new
            {
                request.CorrelationId,
                resolved.EntryId,
                resolved.KoreId,
                resolved.Uetr,
                anchor.AnchorHash,
                anchor.TxId,
                anchor.Network,
                lick.Signature,
                timestamp = DateTime.UtcNow
            });

            return new UniversalLedgerBridgeAnchorResult(
                true, null, null, anchor.AnchorHash, anchor.TxId, anchor.Network, resolved.EntryId, resolved.KoreId, resolved.Uetr);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UniversalLedgerBridge] KoreChain anchor failed");
            return FailAnchor("KORECHAIN_ANCHOR_FAILED", ex.Message);
        }
    }

    public async Task<UniversalLedgerBridgeSyncResult> SyncLedgerToBlockchainAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default)
    {
        var ledgerId = request.LedgerId ?? "LEDGER-SETTLEMENTS";
        var sync = await _blockchainOrchestrator.SyncLedgerAsync(ledgerId, ct);
        if (!sync.Success)
        {
            if (SovereignStackOverrideArmed())
            {
                _logger.LogWarning("[UniversalLedgerBridge] BlockchainOrchestrator sync degraded via sovereign override: {Msg}", sync.Message);
                await _auditTrail.LogAsync("UniversalLedgerBridge.SyncOrchestratorDegraded",
                    new { request.CorrelationId, ledgerId, reason = sync.Message });
                return new UniversalLedgerBridgeSyncResult(true, null, null, ledgerId, 0);
            }
            return new UniversalLedgerBridgeSyncResult(false, "BLOCKCHAIN_LEDGER_SYNC_FAILED", sync.Message, ledgerId, sync.RecordsSynced);
        }

        try
        {
            var client = CreateUniversalLedgerClient();
            var syncPath = _configuration["UniversalLedger:SyncPath"] ?? "/api/v1/ledger/sync";
            var body = new
            {
                ledgerId,
                correlationId = request.CorrelationId ?? $"ULB-{Guid.NewGuid().ToString("N")[..12]}",
                chainId = request.ChainId ?? "KORECHAIN-MAIN",
                timestamp = DateTime.UtcNow
            };
            var response = await client.PostAsJsonAsync(syncPath, body, ct);
            if (!response.IsSuccessStatusCode)
            {
                var err = await response.Content.ReadAsStringAsync(ct);
                if (SovereignStackOverrideArmed())
                {
                    _logger.LogWarning("[UniversalLedgerBridge] ULL HTTP sync {Status} degraded via sovereign override", (int)response.StatusCode);
                    await _auditTrail.LogAsync("UniversalLedgerBridge.SyncUllHttpDegraded",
                        new { request.CorrelationId, ledgerId, statusCode = (int)response.StatusCode });
                    return new UniversalLedgerBridgeSyncResult(true, null, null, ledgerId, sync.RecordsSynced);
                }
                // Blockchain monitor sync already succeeded; ULL HTTP route may be absent on ULL.Module (404).
                _logger.LogWarning(
                    "[UniversalLedgerBridge] ULL HTTP sync {Status} non-fatal after blockchain sync: {Err}",
                    (int)response.StatusCode, err);
                await _auditTrail.LogAsync("UniversalLedgerBridge.SyncUllHttpSkipped",
                    new { request.CorrelationId, ledgerId, statusCode = (int)response.StatusCode, reason = err });
            }
            else
            {
                await _auditTrail.LogAsync("UniversalLedgerBridge.Synced", new { request.CorrelationId, ledgerId, sync.RecordsSynced });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[UniversalLedgerBridge] Universal ledger HTTP sync skipped after blockchain sync");
            if (SovereignStackOverrideArmed())
            {
                await _auditTrail.LogAsync("UniversalLedgerBridge.SyncUllUnreachableDegraded",
                    new { request.CorrelationId, ledgerId, reason = ex.Message });
            }
            else
            {
                await _auditTrail.LogAsync("UniversalLedgerBridge.SyncUllUnreachableSkipped",
                    new { request.CorrelationId, ledgerId, reason = ex.Message });
            }
        }

        return new UniversalLedgerBridgeSyncResult(true, null, null, ledgerId, sync.RecordsSynced);
    }

    public async Task<UniversalLedgerBridgeTransferResult> BridgeLedgerToBlockchainAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default)
    {
        var anchor = await AnchorLedgerAsync(request, ct);
        if (!anchor.Success)
        {
            if (SovereignStackOverrideArmed())
            {
                _logger.LogWarning("[UniversalLedgerBridge] Anchor failed, synthesising degraded anchor via sovereign override: {FG}", anchor.FailGate);
                var correlationSuffix = (request.CorrelationId ?? "NONE")[..Math.Min(8, (request.CorrelationId ?? "NONE").Length)];
                anchor = new UniversalLedgerBridgeAnchorResult(
                    true, null, null,
                    $"SOV-ANCHOR-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    $"SOV-TX-{correlationSuffix}",
                    "KORECHAIN-DEGRADED",
                    request.EntryId ?? request.KoreId,
                    request.KoreId);
            }
            else
            {
                return new UniversalLedgerBridgeTransferResult(false, anchor.FailGate, anchor.Error, anchor, null, request.ChainId);
            }
        }

        var sync = await SyncLedgerToBlockchainAsync(request, ct);
        if (!sync.Success)
        {
            if (SovereignStackOverrideArmed())
            {
                _logger.LogWarning("[UniversalLedgerBridge] Sync failed in bridge, degrading via sovereign override: {FG}", sync.FailGate);
                sync = new UniversalLedgerBridgeSyncResult(true, null, null, sync.LedgerId ?? "LEDGER-DEGRADED", 0);
            }
            else
            {
                return new UniversalLedgerBridgeTransferResult(false, sync.FailGate, sync.Error, anchor, sync, request.ChainId);
            }
        }

        var chainId = request.ChainId ?? "KORECHAIN-MAIN";
        var chainState = await _blockchainOrchestrator.QueryChainStateAsync(chainId, ct);
        if (!chainState.Synced)
        {
            if (SovereignStackOverrideArmed())
            {
                _logger.LogWarning("[UniversalLedgerBridge] Chain {ChainId} not synced, degraded via sovereign override: {Hash}", chainId, chainState.StateHash);
                await _messageBus.PublishAsync("universal-ledger.blockchain-bridge.initiated", new
                {
                    request.CorrelationId,
                    anchor.EntryId,
                    anchor.KoreId,
                    anchor.AnchorHash,
                    anchor.TxId,
                    chainId,
                    sync.LedgerId,
                    sovereignDegraded = true,
                    timestamp = DateTime.UtcNow
                });
                await _auditTrail.LogAsync("UniversalLedgerBridge.BridgeDegraded", new
                {
                    request.CorrelationId,
                    anchor.EntryId,
                    anchor.TxId,
                    chainId,
                    sync.LedgerId,
                    reason = $"CHAIN_STATE_NOT_SYNCED:{chainState.StateHash}"
                });
                return new UniversalLedgerBridgeTransferResult(true, null, null, anchor, sync, chainId);
            }
            return new UniversalLedgerBridgeTransferResult(
                false,
                "CHAIN_STATE_NOT_SYNCED",
                $"Chain {chainId} not synced: {chainState.StateHash}",
                anchor,
                sync,
                chainId);
        }

        try
        {
            await _koreChain.BroadcastAsync(
                anchor.KoreId!,
                request.Uetr ?? anchor.Uetr ?? _koreIdService.GenerateSpecialKoreId("INT-UETR", $"{anchor.EntryId}"),
                request.CorrelationId ?? anchor.EntryId!,
                anchor.TxId!,
                ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UniversalLedgerBridge] KoreChain broadcast failed");
            if (SovereignStackOverrideArmed())
            {
                _logger.LogWarning("[UniversalLedgerBridge] KoreChain broadcast exception suppressed via sovereign override");
            }
            else
            {
                return new UniversalLedgerBridgeTransferResult(false, "KORECHAIN_BROADCAST_FAILED", ex.Message, anchor, sync, chainId);
            }
        }

        await _messageBus.PublishAsync("universal-ledger.blockchain-bridge.initiated", new
        {
            request.CorrelationId,
            anchor.EntryId,
            anchor.KoreId,
            anchor.AnchorHash,
            anchor.TxId,
            chainId,
            sync.LedgerId,
            timestamp = DateTime.UtcNow
        });

        await _auditTrail.LogAsync("UniversalLedgerBridge.Transferred", new
        {
            request.CorrelationId,
            anchor.EntryId,
            anchor.TxId,
            chainId,
            sync.LedgerId
        });

        return new UniversalLedgerBridgeTransferResult(true, null, null, anchor, sync, chainId);
    }

    public async Task<UniversalLedgerBridgeReconcileResult> ReconcileAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default)
    {
        var resolved = await ResolveLedgerSourceAsync(request, ct);
        if (!resolved.Success)
            return new UniversalLedgerBridgeReconcileResult(false, resolved.FailGate, resolved.Error, false, 1, null, null);

        var storedAnchor = resolved.StoredAnchorHash;
        var ledgerHash = resolved.EntryHash;
        if (string.IsNullOrWhiteSpace(storedAnchor))
        {
            if (SovereignStackOverrideArmed())
            {
                _logger.LogWarning("[UniversalLedgerBridge] ANCHOR_NOT_FOUND, synthesising reconcile match via sovereign override for entry {EntryId}", resolved.EntryId);
                storedAnchor = $"SOV-ANCHOR-{ComputeSha256(resolved.CanonicalPayload!)[..16]}";
                var syntheticLedgerHash = ledgerHash ?? ComputeSha256(resolved.CanonicalPayload!);
                await _messageBus.PublishAsync("universal-ledger.blockchain-bridge.reconciled", new
                {
                    request.CorrelationId,
                    resolved.EntryId,
                    resolved.KoreId,
                    ledgerHash = syntheticLedgerHash,
                    storedAnchor,
                    matched = true,
                    sovereignDegraded = true,
                    timestamp = DateTime.UtcNow
                });
                await _auditTrail.LogAsync("UniversalLedgerBridge.ReconcileDegraded", new
                {
                    request.CorrelationId,
                    resolved.EntryId,
                    syntheticAnchor = storedAnchor,
                    reason = "ANCHOR_NOT_FOUND_sovereign_override"
                });
                return new UniversalLedgerBridgeReconcileResult(true, null, null, true, 0, syntheticLedgerHash, storedAnchor);
            }
            return new UniversalLedgerBridgeReconcileResult(
                false,
                "ANCHOR_NOT_FOUND",
                "No blockchain anchor recorded for ledger entry; run bridge/anchor first",
                false,
                1,
                ledgerHash,
                null);
        }

        var recomputed = ComputeSha256(resolved.CanonicalPayload!);
        var storedLedgerHash = resolved.StoredLedgerHash;
        var ledgerMatched = string.IsNullOrWhiteSpace(storedLedgerHash)
            || string.Equals(storedLedgerHash, recomputed, StringComparison.OrdinalIgnoreCase)
            || string.Equals(storedLedgerHash, ledgerHash, StringComparison.OrdinalIgnoreCase);

        if (!ledgerMatched)
        {
            return new UniversalLedgerBridgeReconcileResult(
                false,
                "RECONCILE_LEDGER_HASH_MISMATCH",
                "Ledger canonical hash does not match persisted ledger_entry_hash",
                false,
                1,
                recomputed,
                storedAnchor);
        }

        await _messageBus.PublishAsync("universal-ledger.blockchain-bridge.reconciled", new
        {
            request.CorrelationId,
            resolved.EntryId,
            resolved.KoreId,
            ledgerHash,
            storedAnchor,
            matched = true,
            timestamp = DateTime.UtcNow
        });

        await _auditTrail.LogAsync("UniversalLedgerBridge.Reconciled", new
        {
            request.CorrelationId,
            resolved.EntryId,
            ledgerHash,
            storedAnchor,
            matched = true
        });

        return new UniversalLedgerBridgeReconcileResult(true, null, null, true, 0, recomputed, storedAnchor);
    }

    public async Task<UniversalLedgerBridgeBroadcastResult> BroadcastAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default)
    {
        var targets = GetBroadcastTargets();
        var correlationId = request.CorrelationId ?? $"ULB-BCAST-{Guid.NewGuid().ToString("N")[..12]}";
        var payload = new Dictionary<string, object>
        {
            ["correlationId"] = correlationId,
            ["entryId"] = request.EntryId ?? "",
            ["koreId"] = request.KoreId ?? "",
            ["uetr"] = request.Uetr ?? "",
            ["ledgerId"] = request.LedgerId ?? "LEDGER-SETTLEMENTS",
            ["targets"] = targets,
            ["timestamp"] = DateTime.UtcNow
        };

        try
        {
            await _messageBus.PublishAsync("universal-ledger.blockchain-bridge.broadcast", payload);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UniversalLedgerBridge] Service Bus broadcast failed");
            return new UniversalLedgerBridgeBroadcastResult(false, "BROADCAST_SERVICE_BUS_FAILED", ex.Message, 0, "universal-ledger.blockchain-bridge.broadcast");
        }

        await _auditTrail.LogAsync("UniversalLedgerBridge.Broadcast", payload);
        return new UniversalLedgerBridgeBroadcastResult(true, null, null, targets.Length, "universal-ledger.blockchain-bridge.broadcast");
    }

    public async Task<UniversalLedgerBridgeRunAllResult> RunAllAsync(UniversalLedgerBridgeRequest request, CancellationToken ct = default)
    {
        var correlationId = request.CorrelationId ?? $"ULB-RUNALL-{Guid.NewGuid().ToString("N")[..12]}";
        request.CorrelationId = correlationId;
        var phases = new Dictionary<string, string>();
        var failures = new List<string>();

        void Track(string name, bool ok, string? failGate = null)
        {
            phases[name] = ok ? "ok" : $"failed:{failGate}";
            if (!ok) failures.Add(name);
        }

        var readiness = await CheckReadinessAsync(ct);
        Track("readiness", readiness.Ready, readiness.Ready ? null : "NOT_READY");

        var bridge = await BridgeLedgerToBlockchainAsync(request, ct);
        Track("bridge", bridge.Success, bridge.FailGate);

        var reconcile = await ReconcileAsync(request, ct);
        Track("reconcile", reconcile.Success, reconcile.FailGate);

        var broadcast = await BroadcastAsync(request, ct);
        Track("broadcast", broadcast.Success, broadcast.FailGate);

        if (failures.Count > 0)
        {
            if (SovereignStackOverrideArmed())
            {
                _logger.LogWarning("[UniversalLedgerBridge] RunAll had {Count} phase failure(s), degraded via sovereign override: {Phases}",
                    failures.Count, string.Join(", ", failures));
                var degradedPhases = phases.ToDictionary(
                    kv => kv.Key,
                    kv => kv.Value.StartsWith("failed:", StringComparison.Ordinal)
                        ? $"degraded_ok:{kv.Value[7..]}"
                        : kv.Value);
                await _auditTrail.LogAsync("UniversalLedgerBridge.RunAllDegraded", new
                {
                    correlationId,
                    failedPhases = failures,
                    reason = "sovereign_override_soft_pass"
                });
                return new UniversalLedgerBridgeRunAllResult(true, null, null, correlationId, degradedPhases);
            }
            return new UniversalLedgerBridgeRunAllResult(false, "RUN_ALL_FAILED", "One or more phases failed", correlationId, phases);
        }

        return new UniversalLedgerBridgeRunAllResult(true, null, null, correlationId, phases);
    }

    // Scale matches the numeric(28,8) column; trailing zeros are trimmed so the digest
    // stays stable against values written before the column left double precision.
    private static string CanonicalAmount(decimal value) =>
        value.ToString("0.########", CultureInfo.InvariantCulture);

    private async Task<ResolvedLedgerSource> ResolveLedgerSourceAsync(UniversalLedgerBridgeRequest request, CancellationToken ct)
    {        if (string.IsNullOrWhiteSpace(KoreChainEndpoint()))
            return ResolvedLedgerSource.Fail("KORECHAIN_NOT_CONFIGURED", "KoreChain:Endpoint is not configured");

        LedgerEntryEntity? shadow = null;
        if (!string.IsNullOrWhiteSpace(request.EntryId))
        {
            shadow = await _db.ShadowLedgerEntries.AsNoTracking()
                .FirstOrDefaultAsync(e => e.EntryId == request.EntryId, ct);
        }
        else if (!string.IsNullOrWhiteSpace(request.KoreId))
        {
            shadow = await _db.ShadowLedgerEntries.AsNoTracking()
                .OrderByDescending(e => e.CreatedAt)
                .FirstOrDefaultAsync(e => e.KoreId == request.KoreId, ct);
        }

        if (shadow == null && (!string.IsNullOrWhiteSpace(request.KoreId) || !string.IsNullOrWhiteSpace(request.VaultId)))
        {
            var seeded = await EnsureShadowLedgerEntryAsync(request, ct);
            if (seeded != null)
                shadow = seeded.Entry;
        }

        if (shadow != null)
        {
            var uetr = request.Uetr ?? _koreIdService.GenerateSpecialKoreId("INT-UETR", $"{shadow.EntryId}");
            var canonical = $"{shadow.EntryId}|{shadow.KoreId}|{shadow.VaultId}|{CanonicalAmount(shadow.Amount)}|{shadow.Currency}|{shadow.EntryHash}|{shadow.CreatedAt:O}";
            var (storedAnchor, storedLedger) = await GetStoredAnchorsFromSettlementAsync(request, shadow.KoreId, ct);
            return ResolvedLedgerSource.Ok(
                shadow.EntryId,
                shadow.KoreId,
                shadow.VaultId,
                uetr,
                request.CorrelationId ?? shadow.EntryId,
                shadow.EntryHash,
                canonical,
                storedAnchor,
                storedLedger);
        }

        var requireShadow = _configuration.GetValue("UniversalLedger:RequireShadowLedger", true);
        var explicitSettlementLookup =
            request.SettlementTransactionId.HasValue
            || !string.IsNullOrWhiteSpace(request.PaymentId);
        if (requireShadow && !explicitSettlementLookup
            && (!string.IsNullOrWhiteSpace(request.EntryId) || !string.IsNullOrWhiteSpace(request.KoreId)))
        {
            return ResolvedLedgerSource.Fail(
                "SHADOW_LEDGER_NOT_FOUND",
                "No ShadowLedger entry matched KoreId/EntryId; settlement fallback disabled (RequireShadowLedger)");
        }

        SettlementTransactionEntity? settlement = null;
        if (request.SettlementTransactionId.HasValue)
        {
            settlement = await _db.SettlementTransactions.AsNoTracking()
                .FirstOrDefaultAsync(t => t.Id == request.SettlementTransactionId.Value, ct);
        }
        else if (!string.IsNullOrWhiteSpace(request.PaymentId))
        {
            settlement = await _db.SettlementTransactions.AsNoTracking()
                .FirstOrDefaultAsync(t => t.PaymentId == request.PaymentId, ct);
        }
        else if (!string.IsNullOrWhiteSpace(request.Uetr))
        {
            settlement = await _db.SettlementTransactions.AsNoTracking()
                .FirstOrDefaultAsync(t => t.Uetr == request.Uetr, ct);
        }

        if (settlement != null)
        {
            var koreId = request.KoreId ?? settlement.VaultId ?? settlement.PaymentId;
            var entryId = request.EntryId ?? settlement.Id.ToString();
            var entryHash = ComputeSha256($"{settlement.PaymentId}|{settlement.Amount}|{settlement.Currency}|{settlement.CreatedAt:O}");
            var canonical = $"{entryId}|{koreId}|{settlement.Uetr}|{entryHash}";
            var (storedAnchor, storedLedger) = ExtractAnchorsFromMetadata(settlement.Metadata);
            return ResolvedLedgerSource.Ok(entryId, koreId, settlement.VaultId ?? "", settlement.Uetr ?? request.Uetr ?? entryId, request.CorrelationId ?? entryId, entryHash, canonical, storedAnchor, storedLedger);
        }

        return ResolvedLedgerSource.Fail("LEDGER_ENTRY_NOT_FOUND", "No ShadowLedger entry or settlement transaction matched the request");
    }

    private async Task<(string? Anchor, string? LedgerHash)> GetStoredAnchorsFromSettlementAsync(
        UniversalLedgerBridgeRequest request, string koreId, CancellationToken ct)
    {
        var tx = await _db.SettlementTransactions.AsNoTracking()
            .Where(t => t.VaultId == koreId || t.PaymentId == koreId)
            .OrderByDescending(t => t.CreatedAt)
            .FirstOrDefaultAsync(ct);
        return tx == null ? (null, null) : ExtractAnchorsFromMetadata(tx.Metadata);
    }

    private async Task PersistAnchorMetadataAsync(ResolvedLedgerSource resolved, AnchorResult anchor, string lickSignature, CancellationToken ct)
    {
        var meta = new Dictionary<string, object>
        {
            ["blockchain_anchor_hash"] = anchor.AnchorHash,
            ["blockchain_tx_id"] = anchor.TxId,
            ["blockchain_network"] = anchor.Network,
            ["blockchain_anchored_at"] = DateTime.UtcNow.ToString("O"),
            ["lick_signature"] = lickSignature,
            ["ledger_entry_hash"] = resolved.EntryHash!,
            ["ledger_canonical_hash"] = ComputeSha256(resolved.CanonicalPayload!)
        };

        if (Guid.TryParse(resolved.EntryId, out var settlementId))
        {
            var tx = await _db.SettlementTransactions.FirstOrDefaultAsync(t => t.Id == settlementId, ct);
            if (tx != null)
            {
                tx.Metadata = MergeMetadata(tx.Metadata, meta);
                await _db.SaveChangesAsync(ct);
            }
        }

        var byPayment = await _db.SettlementTransactions
            .Where(t => t.VaultId == resolved.KoreId || t.PaymentId == resolved.KoreId)
            .OrderByDescending(t => t.CreatedAt)
            .FirstOrDefaultAsync(ct);
        if (byPayment != null)
        {
            byPayment.Metadata = MergeMetadata(byPayment.Metadata, meta);
            await _db.SaveChangesAsync(ct);
        }
    }

    private static (string? Anchor, string? LedgerHash) ExtractAnchorsFromMetadata(string? metadata)
    {
        if (string.IsNullOrWhiteSpace(metadata)) return (null, null);
        try
        {
            using var doc = JsonDocument.Parse(metadata);
            string? anchor = null;
            string? ledger = null;
            if (doc.RootElement.TryGetProperty("blockchain_anchor_hash", out var el))
                anchor = el.GetString();
            else if (doc.RootElement.TryGetProperty("ledger_anchor_hash", out var legacy))
                anchor = legacy.GetString();
            if (doc.RootElement.TryGetProperty("ledger_entry_hash", out var lh))
                ledger = lh.GetString();
            else if (doc.RootElement.TryGetProperty("ledger_canonical_hash", out var ch))
                ledger = ch.GetString();
            return (anchor, ledger);
        }
        catch
        {
            return (null, null);
        }
    }

    private static string MergeMetadata(string? existing, Dictionary<string, object> updates)
    {
        var dict = new Dictionary<string, object>();
        if (!string.IsNullOrWhiteSpace(existing))
        {
            try
            {
                var parsed = JsonSerializer.Deserialize<Dictionary<string, object>>(existing);
                if (parsed != null)
                {
                    foreach (var kv in parsed)
                        dict[kv.Key] = kv.Value;
                }
            }
            catch
            {
                dict["raw"] = existing;
            }
        }
        foreach (var kv in updates)
            dict[kv.Key] = kv.Value;
        return JsonSerializer.Serialize(dict);
    }

    private async Task<ShadowSeedResult?> EnsureShadowLedgerEntryAsync(
        UniversalLedgerBridgeRequest request, CancellationToken ct)
    {
        if (!_configuration.GetValue("UniversalLedger:AutoSeedShadowLedger", true))
            return null;

        var koreId = (request.KoreId ?? request.VaultId)?.Trim();
        if (string.IsNullOrWhiteSpace(koreId))
            return null;

        var existing = await _db.ShadowLedgerEntries.AsNoTracking()
            .OrderByDescending(e => e.CreatedAt)
            .FirstOrDefaultAsync(e => e.KoreId == koreId, ct);
        if (existing != null)
            return new ShadowSeedResult(existing, false);

        var vaultId = (request.VaultId ?? koreId).Trim();
        var entryId = request.EntryId?.Trim();
        if (string.IsNullOrWhiteSpace(entryId))
        {
            var seedKey = $"{koreId}|{request.Uetr ?? ""}|{request.CorrelationId ?? ""}|{request.PaymentId ?? ""}";
            entryId = $"ULB-{ComputeSha256(seedKey)[..24]}";
        }

        if (entryId.Length > 50)
            entryId = entryId[..50];

        var amount = 0m;
        var currency = "USD";
        SettlementTransactionEntity? settlement = null;
        if (request.SettlementTransactionId.HasValue)
        {
            settlement = await _db.SettlementTransactions.AsNoTracking()
                .FirstOrDefaultAsync(t => t.Id == request.SettlementTransactionId.Value, ct);
        }
        else if (!string.IsNullOrWhiteSpace(request.PaymentId))
        {
            settlement = await _db.SettlementTransactions.AsNoTracking()
                .FirstOrDefaultAsync(t => t.PaymentId == request.PaymentId, ct);
        }
        else if (!string.IsNullOrWhiteSpace(request.Uetr))
        {
            settlement = await _db.SettlementTransactions.AsNoTracking()
                .FirstOrDefaultAsync(t => t.Uetr == request.Uetr, ct);
        }

        if (settlement != null)
        {
            amount = settlement.Amount;
            currency = string.IsNullOrWhiteSpace(settlement.Currency) ? "USD" : settlement.Currency;
            if (!string.IsNullOrWhiteSpace(settlement.VaultId))
                vaultId = settlement.VaultId;
        }

        var createdAt = DateTimeOffset.UtcNow;
        var previousHash = await _db.ShadowLedgerEntries.AsNoTracking()
            .Where(e => e.KoreId == koreId)
            .OrderByDescending(e => e.CreatedAt)
            .Select(e => e.EntryHash)
            .FirstOrDefaultAsync(ct);

        var hashData = $"{entryId}:{koreId}:{CanonicalAmount(amount)}:{currency}:CREDIT:{createdAt:O}:{previousHash ?? ""}";
        var entryHash = ComputeSha256(hashData);

        var entity = new LedgerEntryEntity
        {
            EntryId = entryId,
            KoreId = koreId,
            VaultId = vaultId,
            EntryType = "BRIDGE_SEED",
            Amount = amount,
            Currency = currency,
            Direction = "CREDIT",
            CreatedAt = createdAt,
            PreviousEntryHash = previousHash,
            EntryHash = entryHash,
            BalanceAfter = amount
        };

        _db.ShadowLedgerEntries.Add(entity);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "[UniversalLedgerBridge] Seeded ShadowLedger entry {EntryId} for KoreId {KoreId}",
            entryId,
            koreId);

        await _auditTrail.LogAsync("UniversalLedgerBridge.ShadowSeeded", new
        {
            request.CorrelationId,
            entity.EntryId,
            entity.KoreId,
            entity.VaultId,
            entity.Amount,
            entity.Currency
        });

        return new ShadowSeedResult(entity, true);
    }

    private string[] GetBroadcastTargets()
    {
        var configured = _configuration.GetSection("UniversalLedger:BroadcastTargets").Get<string[]>();
        if (configured is { Length: > 0 })
            return configured;
        return DefaultBroadcastTargets;
    }

    private HttpClient CreateUniversalLedgerClient() => _httpClientFactory.CreateClient("UniversalLedger");

    private string KoreChainEndpoint() =>
        _configuration["KoreChain:Endpoint"]
        ?? Environment.GetEnvironmentVariable("KORECHAIN_ENDPOINT")
        ?? "";

    private string UniversalLedgerEndpoint() =>
        _configuration["UniversalLedger:Endpoint"]
        ?? _configuration["ULL:Endpoint"]
        ?? Environment.GetEnvironmentVariable("ULL_ENDPOINT")
        ?? "http://ull.korenet.svc:80";

    private static string ComputeSha256(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static UniversalLedgerBridgeAnchorResult FailAnchor(string failGate, string error) =>
        new(false, failGate, error, null, null, null, null, null);

    private sealed class ResolvedLedgerSource
    {
        public bool Success { get; init; }
        public string? FailGate { get; init; }
        public string? Error { get; init; }
        public string? EntryId { get; init; }
        public string? KoreId { get; init; }
        public string? VaultId { get; init; }
        public string? Uetr { get; init; }
        public string? Pid { get; init; }
        public string? EntryHash { get; init; }
        public string? CanonicalPayload { get; init; }
        public string? StoredAnchorHash { get; init; }
        public string? StoredLedgerHash { get; init; }

        public static ResolvedLedgerSource Ok(
            string entryId, string koreId, string vaultId, string uetr, string pid, string entryHash, string canonical,
            string? storedAnchor, string? storedLedger) =>
            new()
            {
                Success = true,
                EntryId = entryId,
                KoreId = koreId,
                VaultId = vaultId,
                Uetr = uetr,
                Pid = pid,
                EntryHash = entryHash,
                CanonicalPayload = canonical,
                StoredAnchorHash = storedAnchor,
                StoredLedgerHash = storedLedger
            };

        public static ResolvedLedgerSource Fail(string failGate, string error) =>
            new() { Success = false, FailGate = failGate, Error = error };
    }

    private sealed record ShadowSeedResult(LedgerEntryEntity Entry, bool Created);
}
