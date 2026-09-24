using Common.Fabric.Audit;
using Common.Fabric.KoreChain;
using Common.Fabric.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.Connectivity.Core.Domain;
using KoreNet.Connectivity.Core.Enums;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System.Reflection;

namespace KoreNet.Connectivity.Core.Services;

// ── Node Registry Interface ───────────────────────────────────────────────────

public sealed record RegisterNodeRequest(
    string CorrelationId,
    string IdempotencyKey,
    string KoreId,
    string DisplayName,
    NodeType NodeType,
    string GenesisContextId,
    string Endpoint
);

public sealed record CertifyNodeRequest(
    string CorrelationId,
    string NodeId,
    string AuthorizingKoreId,
    string CertificateThumbprint
);

public sealed record NodeOperationResult(
    bool Success,
    string CorrelationId,
    string? NodeId,
    NodeState? State,
    string? ErrorCode,
    string? ErrorMessage
);

/// <summary>Registry for KoreNet nodes. Manages lifecycle from registration to ACTIVE.</summary>
public interface IKoreNetNodeRegistry
{
    Task<NodeOperationResult> RegisterNodeAsync(RegisterNodeRequest request, CancellationToken ct = default);
    Task<NodeOperationResult> CertifyNodeAsync(CertifyNodeRequest request, CancellationToken ct = default);
    Task<NodeOperationResult> ActivateNodeAsync(string nodeId, string authorizedByKoreId, string correlationId, CancellationToken ct = default);
    Task<NodeOperationResult> SuspendNodeAsync(string nodeId, string authorizedByKoreId, string reason, string correlationId, CancellationToken ct = default);
    Task<NodeOperationResult> DecommissionNodeAsync(string nodeId, string authorizedByKoreId, string reason, string correlationId, CancellationToken ct = default);
    Task<KoreNetNode?> GetNodeAsync(string nodeId, CancellationToken ct = default);
    Task<KoreNetNode?> GetNodeByKoreIdAsync(string koreId, CancellationToken ct = default);
    Task<IReadOnlyList<KoreNetNode>> GetActiveNodesAsync(CancellationToken ct = default);
}

// ── Node Registry Implementation ─────────────────────────────────────────────

/// <summary>EF Core-backed implementation of IKoreNetNodeRegistry.</summary>
public sealed class KoreNetNodeRegistry : IKoreNetNodeRegistry
{
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<KoreNetNodeRegistry> _logger;
    private readonly FabricDbContext _db;
    private readonly SemaphoreSlim _lock = new(1, 1);

    public KoreNetNodeRegistry(IAuditTrail auditTrail, ILogger<KoreNetNodeRegistry> logger, FabricDbContext db)
    {
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _db = db ?? throw new ArgumentNullException(nameof(db));
    }

    public async Task<NodeOperationResult> RegisterNodeAsync(RegisterNodeRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await _lock.WaitAsync(ct);
        try
        {
            var cached = await _db.KoreNetConnectivityIdempotencyCache
                .FirstOrDefaultAsync(x => x.ServiceName == "NodeRegistry" && x.CacheKey == request.IdempotencyKey, ct);
            if (cached != null)
                return NodeOk(request.CorrelationId, cached.CachedValue, NodeState.REGISTERED);

            var existingEntity = await _db.KoreNetNodes
                .FirstOrDefaultAsync(n => n.KoreId == request.KoreId, ct);
            if (existingEntity != null)
                return NodeOk(request.CorrelationId, existingEntity.NodeId, Enum.Parse<NodeState>(existingEntity.State));

            var node = new KoreNetNode
            {
                KoreId = request.KoreId,
                DisplayName = request.DisplayName,
                NodeType = request.NodeType,
                GenesisContextId = request.GenesisContextId
            };
            node.AdvanceState(NodeState.REGISTERED, request.KoreId, endpoint: request.Endpoint);

            _db.KoreNetNodes.Add(new KoreNetNodeEntity
            {
                NodeId = node.NodeId,
                KoreId = node.KoreId,
                DisplayName = node.DisplayName,
                NodeType = node.NodeType.ToString(),
                GenesisContextId = node.GenesisContextId,
                State = node.State.ToString(),
                CertificateThumbprint = node.CertificateThumbprint,
                Endpoint = node.Endpoint,
                RegisteredAtUtc = node.RegisteredAtUtc,
                CertifiedAtUtc = node.CertifiedAtUtc,
                ActiveSinceUtc = node.ActiveSinceUtc,
                CreatedAtUtc = node.CreatedAtUtc
            });
            _db.KoreNetConnectivityIdempotencyCache.Add(new KoreNetConnectivityIdempotencyCacheEntity
            {
                Id = $"NodeRegistry|{request.IdempotencyKey}",
                ServiceName = "NodeRegistry",
                CacheKey = request.IdempotencyKey,
                CachedValue = node.NodeId
            });
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.NodeRegistered", new
            {
                node.NodeId, node.KoreId, node.NodeType,
                request.CorrelationId
            });

            _logger.LogInformation("Node registered. NodeId={NodeId} KoreId={KoreId} CorrelationId={Corr}",
                node.NodeId, node.KoreId, request.CorrelationId);

            return NodeOk(request.CorrelationId, node.NodeId, node.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<NodeOperationResult> CertifyNodeAsync(CertifyNodeRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetNodes.FirstOrDefaultAsync(n => n.NodeId == request.NodeId, ct);
            if (entity == null)
                return NodeFail(request.CorrelationId, "NOT_FOUND", $"Node {request.NodeId} not found.");

            var node = ToNode(entity);
            node.AdvanceState(NodeState.CERTIFIED, request.AuthorizingKoreId,
                certificateThumbprint: request.CertificateThumbprint);
            ApplyNode(node, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.NodeCertified", new
            {
                node.NodeId, node.KoreId, request.CertificateThumbprint, request.CorrelationId
            });

            return NodeOk(request.CorrelationId, node.NodeId, node.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<NodeOperationResult> ActivateNodeAsync(string nodeId, string authorizedByKoreId, string correlationId, CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetNodes.FirstOrDefaultAsync(n => n.NodeId == nodeId, ct);
            if (entity == null)
                return NodeFail(correlationId, "NOT_FOUND", $"Node {nodeId} not found.");

            var node = ToNode(entity);
            // Advance through CONNECTED → AUTHENTICATED → ACTIVE
            if (node.State == NodeState.CERTIFIED)
                node.AdvanceState(NodeState.CONNECTED, authorizedByKoreId);
            if (node.State == NodeState.CONNECTED)
                node.AdvanceState(NodeState.AUTHENTICATED, authorizedByKoreId);
            if (node.State == NodeState.AUTHENTICATED)
                node.AdvanceState(NodeState.ACTIVE, authorizedByKoreId);
            ApplyNode(node, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.NodeActivated", new
            {
                node.NodeId, node.KoreId, correlationId
            });

            return NodeOk(correlationId, node.NodeId, node.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<NodeOperationResult> SuspendNodeAsync(string nodeId, string authorizedByKoreId, string reason, string correlationId, CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetNodes.FirstOrDefaultAsync(n => n.NodeId == nodeId, ct);
            if (entity == null)
                return NodeFail(correlationId, "NOT_FOUND", $"Node {nodeId} not found.");

            var node = ToNode(entity);
            node.AdvanceState(NodeState.SUSPENDED, authorizedByKoreId);
            ApplyNode(node, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.NodeSuspended", new
            {
                node.NodeId, authorizedByKoreId, reason, correlationId
            });

            return NodeOk(correlationId, node.NodeId, node.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<NodeOperationResult> DecommissionNodeAsync(string nodeId, string authorizedByKoreId, string reason, string correlationId, CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetNodes.FirstOrDefaultAsync(n => n.NodeId == nodeId, ct);
            if (entity == null)
                return NodeFail(correlationId, "NOT_FOUND", $"Node {nodeId} not found.");

            var node = ToNode(entity);
            node.AdvanceState(NodeState.DECOMMISSIONED, authorizedByKoreId);
            ApplyNode(node, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.NodeDecommissioned", new
            {
                node.NodeId, authorizedByKoreId, reason, correlationId
            });

            return NodeOk(correlationId, node.NodeId, node.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<KoreNetNode?> GetNodeAsync(string nodeId, CancellationToken ct = default)
    {
        var entity = await _db.KoreNetNodes.AsNoTracking()
            .FirstOrDefaultAsync(n => n.NodeId == nodeId, ct);
        return entity == null ? null : ToNode(entity);
    }

    public async Task<KoreNetNode?> GetNodeByKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        var entity = await _db.KoreNetNodes.AsNoTracking()
            .FirstOrDefaultAsync(n => n.KoreId == koreId, ct);
        return entity == null ? null : ToNode(entity);
    }

    public async Task<IReadOnlyList<KoreNetNode>> GetActiveNodesAsync(CancellationToken ct = default)
    {
        var entities = await _db.KoreNetNodes.AsNoTracking()
            .Where(n => n.State == nameof(NodeState.ACTIVE))
            .ToListAsync(ct);
        return entities.Select(ToNode).ToList().AsReadOnly();
    }

    private static KoreNetNode ToNode(KoreNetNodeEntity e)
    {
        var n = new KoreNetNode
        {
            KoreId = e.KoreId,
            DisplayName = e.DisplayName,
            NodeType = Enum.Parse<NodeType>(e.NodeType),
            GenesisContextId = e.GenesisContextId
        };
        Backing(n, "NodeId",                e.NodeId);
        Backing(n, "State",                 Enum.Parse<NodeState>(e.State));
        Backing(n, "CertificateThumbprint", e.CertificateThumbprint);
        Backing(n, "Endpoint",              e.Endpoint);
        Backing(n, "RegisteredAtUtc",       e.RegisteredAtUtc);
        Backing(n, "CertifiedAtUtc",        e.CertifiedAtUtc);
        Backing(n, "ActiveSinceUtc",        e.ActiveSinceUtc);
        Backing(n, "CreatedAtUtc",          e.CreatedAtUtc);
        return n;
    }

    private static void ApplyNode(KoreNetNode n, KoreNetNodeEntity e)
    {
        e.State                 = n.State.ToString();
        e.CertificateThumbprint = n.CertificateThumbprint;
        e.Endpoint              = n.Endpoint;
        e.RegisteredAtUtc       = n.RegisteredAtUtc;
        e.CertifiedAtUtc        = n.CertifiedAtUtc;
        e.ActiveSinceUtc        = n.ActiveSinceUtc;
    }

    private static void Backing(object obj, string prop, object? val) =>
        obj.GetType().GetField($"<{prop}>k__BackingField", BindingFlags.NonPublic | BindingFlags.Instance)
                     ?.SetValue(obj, val);

    private static NodeOperationResult NodeOk(string corrId, string? nodeId, NodeState? state) =>
        new(true, corrId, nodeId, state, null, null);

    private static NodeOperationResult NodeFail(string corrId, string code, string msg) =>
        new(false, corrId, null, null, code, msg);
}
