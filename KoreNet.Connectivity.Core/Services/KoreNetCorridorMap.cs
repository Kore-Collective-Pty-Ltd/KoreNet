using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.Connectivity.Core.Domain;
using KoreNet.Connectivity.Core.Enums;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System.Reflection;

namespace KoreNet.Connectivity.Core.Services;

// ── Corridor Map Interface ────────────────────────────────────────────────────

public sealed record CreateCorridorRequest(
    string CorrelationId,
    string IdempotencyKey,
    string OriginNodeId,
    string DestinationNodeId,
    string CorridorType,
    string GenesisContextId,
    string AuthorizedByKoreId
);

public sealed record CorridorOperationResult(
    bool Success,
    string CorrelationId,
    string? CorridorId,
    CorridorConnectionState? State,
    string? ErrorCode,
    string? ErrorMessage
);

/// <summary>
/// Manages settlement corridors between KoreNet nodes.
/// Corridors represent active settlement rails (SATOSHI, SWIFT_MX, GOVERNANCE, etc.).
/// </summary>
public interface IKoreNetCorridorMap
{
    Task<CorridorOperationResult> CreateCorridorAsync(CreateCorridorRequest request, CancellationToken ct = default);
    Task<CorridorOperationResult> ActivateCorridorAsync(string corridorId, string authorizedByKoreId, string correlationId, CancellationToken ct = default);
    Task<CorridorOperationResult> SuspendCorridorAsync(string corridorId, string reason, string correlationId, CancellationToken ct = default);
    Task<CorridorOperationResult> TerminateCorridorAsync(string corridorId, string reason, string correlationId, CancellationToken ct = default);
    Task<KoreNetCorridor?> GetCorridorAsync(string corridorId, CancellationToken ct = default);
    Task<IReadOnlyList<KoreNetCorridor>> GetActiveCorridorsAsync(CancellationToken ct = default);
    Task<IReadOnlyList<KoreNetCorridor>> GetCorridorsForNodeAsync(string nodeId, CancellationToken ct = default);
    /// <summary>Returns true if all required genesis corridors are active.</summary>
    Task<bool> AreRequiredCorridorsActiveAsync(IReadOnlyList<string> requiredCorridorTypes, CancellationToken ct = default);
}

// ── Corridor Map Implementation ───────────────────────────────────────────────

public sealed class KoreNetCorridorMap : IKoreNetCorridorMap
{
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<KoreNetCorridorMap> _logger;
    private readonly FabricDbContext _db;
    private readonly SemaphoreSlim _lock = new(1, 1);

    public KoreNetCorridorMap(IAuditTrail auditTrail, ILogger<KoreNetCorridorMap> logger, FabricDbContext db)
    {
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _db = db ?? throw new ArgumentNullException(nameof(db));
    }

    public async Task<CorridorOperationResult> CreateCorridorAsync(CreateCorridorRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await _lock.WaitAsync(ct);
        try
        {
            var cached = await _db.KoreNetConnectivityIdempotencyCache
                .FirstOrDefaultAsync(x => x.ServiceName == "CorridorMap" && x.CacheKey == request.IdempotencyKey, ct);
            if (cached != null)
                return CorridorOk(request.CorrelationId, cached.CachedValue, CorridorConnectionState.INACTIVE);

            if (request.OriginNodeId == request.DestinationNodeId)
                return CorridorFail(request.CorrelationId, "VALIDATION_ERROR", "Origin and destination must be different nodes.");

            var corridor = new KoreNetCorridor
            {
                OriginNodeId = request.OriginNodeId,
                DestinationNodeId = request.DestinationNodeId,
                CorridorType = request.CorridorType,
                GenesisContextId = request.GenesisContextId,
                AuthorizedByKoreId = request.AuthorizedByKoreId
            };

            _db.KoreNetCorridors.Add(new KoreNetCorridorEntity
            {
                CorridorId = corridor.CorridorId,
                OriginNodeId = corridor.OriginNodeId,
                DestinationNodeId = corridor.DestinationNodeId,
                CorridorType = corridor.CorridorType,
                GenesisContextId = corridor.GenesisContextId,
                AuthorizedByKoreId = corridor.AuthorizedByKoreId,
                State = corridor.State.ToString(),
                CreatedAtUtc = corridor.CreatedAtUtc,
                ActiveSinceUtc = corridor.ActiveSinceUtc
            });
            _db.KoreNetConnectivityIdempotencyCache.Add(new KoreNetConnectivityIdempotencyCacheEntity
            {
                Id = $"CorridorMap|{request.IdempotencyKey}",
                ServiceName = "CorridorMap",
                CacheKey = request.IdempotencyKey,
                CachedValue = corridor.CorridorId
            });
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.CorridorCreated", new
            {
                corridor.CorridorId, corridor.CorridorType,
                corridor.OriginNodeId, corridor.DestinationNodeId,
                request.CorrelationId
            });

            _logger.LogInformation("Corridor created. CorridorId={Id} Type={Type} CorrelationId={Corr}",
                corridor.CorridorId, corridor.CorridorType, request.CorrelationId);

            return CorridorOk(request.CorrelationId, corridor.CorridorId, corridor.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<CorridorOperationResult> ActivateCorridorAsync(string corridorId, string authorizedByKoreId, string correlationId, CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetCorridors.FirstOrDefaultAsync(c => c.CorridorId == corridorId, ct);
            if (entity == null)
                return CorridorFail(correlationId, "NOT_FOUND", $"Corridor {corridorId} not found.");

            var corridor = ToCorridor(entity);
            if (corridor.State == CorridorConnectionState.INACTIVE ||
                corridor.State == CorridorConnectionState.SUSPENDED)
                corridor.AdvanceState(CorridorConnectionState.ACTIVATING);

            if (corridor.State == CorridorConnectionState.ACTIVATING)
                corridor.AdvanceState(CorridorConnectionState.ACTIVE);
            ApplyCorridor(corridor, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.CorridorActivated", new
            {
                corridor.CorridorId, corridor.CorridorType, correlationId
            });

            return CorridorOk(correlationId, corridor.CorridorId, corridor.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<CorridorOperationResult> SuspendCorridorAsync(string corridorId, string reason, string correlationId, CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetCorridors.FirstOrDefaultAsync(c => c.CorridorId == corridorId, ct);
            if (entity == null)
                return CorridorFail(correlationId, "NOT_FOUND", $"Corridor {corridorId} not found.");

            var corridor = ToCorridor(entity);
            corridor.AdvanceState(CorridorConnectionState.SUSPENDED);
            ApplyCorridor(corridor, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.CorridorSuspended", new
            {
                corridor.CorridorId, reason, correlationId
            });

            return CorridorOk(correlationId, corridor.CorridorId, corridor.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<CorridorOperationResult> TerminateCorridorAsync(string corridorId, string reason, string correlationId, CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetCorridors.FirstOrDefaultAsync(c => c.CorridorId == corridorId, ct);
            if (entity == null)
                return CorridorFail(correlationId, "NOT_FOUND", $"Corridor {corridorId} not found.");

            var corridor = ToCorridor(entity);
            if (corridor.State == CorridorConnectionState.TERMINATED)
                return CorridorOk(correlationId, corridor.CorridorId, corridor.State);

            corridor.AdvanceState(CorridorConnectionState.TERMINATED);
            ApplyCorridor(corridor, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.CorridorTerminated", new
            {
                corridor.CorridorId, reason, correlationId
            });

            return CorridorOk(correlationId, corridor.CorridorId, corridor.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<KoreNetCorridor?> GetCorridorAsync(string corridorId, CancellationToken ct = default)
    {
        var entity = await _db.KoreNetCorridors.AsNoTracking()
            .FirstOrDefaultAsync(c => c.CorridorId == corridorId, ct);
        return entity == null ? null : ToCorridor(entity);
    }

    public async Task<IReadOnlyList<KoreNetCorridor>> GetActiveCorridorsAsync(CancellationToken ct = default)
    {
        var entities = await _db.KoreNetCorridors.AsNoTracking()
            .Where(c => c.State == nameof(CorridorConnectionState.ACTIVE))
            .ToListAsync(ct);
        return entities.Select(ToCorridor).ToList().AsReadOnly();
    }

    public async Task<IReadOnlyList<KoreNetCorridor>> GetCorridorsForNodeAsync(string nodeId, CancellationToken ct = default)
    {
        var entities = await _db.KoreNetCorridors.AsNoTracking()
            .Where(c => c.OriginNodeId == nodeId || c.DestinationNodeId == nodeId)
            .ToListAsync(ct);
        return entities.Select(ToCorridor).ToList().AsReadOnly();
    }

    public async Task<bool> AreRequiredCorridorsActiveAsync(IReadOnlyList<string> requiredCorridorTypes, CancellationToken ct = default)
    {
        var activeTypes = await _db.KoreNetCorridors.AsNoTracking()
            .Where(c => c.State == nameof(CorridorConnectionState.ACTIVE))
            .Select(c => c.CorridorType)
            .ToListAsync(ct);
        var activeSet = new HashSet<string>(activeTypes, StringComparer.OrdinalIgnoreCase);
        return requiredCorridorTypes.All(t => activeSet.Contains(t));
    }

    private static KoreNetCorridor ToCorridor(KoreNetCorridorEntity e)
    {
        var c = new KoreNetCorridor
        {
            OriginNodeId       = e.OriginNodeId,
            DestinationNodeId  = e.DestinationNodeId,
            CorridorType       = e.CorridorType,
            GenesisContextId   = e.GenesisContextId,
            AuthorizedByKoreId = e.AuthorizedByKoreId
        };
        Backing(c, "CorridorId",     e.CorridorId);
        Backing(c, "State",          Enum.Parse<CorridorConnectionState>(e.State));
        Backing(c, "CreatedAtUtc",   e.CreatedAtUtc);
        Backing(c, "ActiveSinceUtc", e.ActiveSinceUtc);
        return c;
    }

    private static void ApplyCorridor(KoreNetCorridor c, KoreNetCorridorEntity e)
    {
        e.State          = c.State.ToString();
        e.ActiveSinceUtc = c.ActiveSinceUtc;
    }

    private static void Backing(object obj, string prop, object? val) =>
        obj.GetType().GetField($"<{prop}>k__BackingField", BindingFlags.NonPublic | BindingFlags.Instance)
                     ?.SetValue(obj, val);

    private static CorridorOperationResult CorridorOk(string corrId, string? corridorId, CorridorConnectionState? state) =>
        new(true, corrId, corridorId, state, null, null);

    private static CorridorOperationResult CorridorFail(string corrId, string code, string msg) =>
        new(false, corrId, null, null, code, msg);
}
