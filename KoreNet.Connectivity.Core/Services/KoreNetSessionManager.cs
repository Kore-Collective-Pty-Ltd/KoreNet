using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.Connectivity.Core.Domain;
using KoreNet.Connectivity.Core.Enums;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System.Reflection;

namespace KoreNet.Connectivity.Core.Services;

// ── Session Manager Interface ─────────────────────────────────────────────────

public sealed record InitiateSessionRequest(
    string CorrelationId,
    string IdempotencyKey,
    string InitiatorNodeId,
    string ResponderNodeId
);

public sealed record SessionOperationResult(
    bool Success,
    string CorrelationId,
    string? SessionId,
    SessionState? State,
    string? ErrorCode,
    string? ErrorMessage
);

/// <summary>Manages KoreNet sessions between nodes.</summary>
public interface IKoreNetSessionManager
{
    Task<SessionOperationResult> InitiateSessionAsync(InitiateSessionRequest request, CancellationToken ct = default);
    Task<SessionOperationResult> ActivateSessionAsync(string sessionId, string correlationId, CancellationToken ct = default);
    Task<SessionOperationResult> TerminateSessionAsync(string sessionId, string reason, string correlationId, CancellationToken ct = default);
    Task<KoreNetSession?> GetSessionAsync(string sessionId, CancellationToken ct = default);
    Task<IReadOnlyList<KoreNetSession>> GetActiveSessionsForNodeAsync(string nodeId, CancellationToken ct = default);
}

// ── Session Manager Implementation ───────────────────────────────────────────

public sealed class KoreNetSessionManager : IKoreNetSessionManager
{
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<KoreNetSessionManager> _logger;
    private readonly FabricDbContext _db;
    private readonly SemaphoreSlim _lock = new(1, 1);

    public KoreNetSessionManager(IAuditTrail auditTrail, ILogger<KoreNetSessionManager> logger, FabricDbContext db)
    {
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _db = db ?? throw new ArgumentNullException(nameof(db));
    }

    public async Task<SessionOperationResult> InitiateSessionAsync(InitiateSessionRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await _lock.WaitAsync(ct);
        try
        {
            var cached = await _db.KoreNetConnectivityIdempotencyCache
                .FirstOrDefaultAsync(x => x.ServiceName == "SessionManager" && x.CacheKey == request.IdempotencyKey, ct);
            if (cached != null)
                return SessionOk(request.CorrelationId, cached.CachedValue, SessionState.INITIATED);

            if (request.InitiatorNodeId == request.ResponderNodeId)
                return SessionFail(request.CorrelationId, "VALIDATION_ERROR", "Initiator and responder must be different nodes.");

            var session = new KoreNetSession
            {
                InitiatorNodeId = request.InitiatorNodeId,
                ResponderNodeId = request.ResponderNodeId,
                CorrelationId = request.CorrelationId
            };

            _db.KoreNetSessions.Add(new KoreNetSessionEntity
            {
                SessionId = session.SessionId,
                InitiatorNodeId = session.InitiatorNodeId,
                ResponderNodeId = session.ResponderNodeId,
                CorrelationId = session.CorrelationId,
                State = session.State.ToString(),
                CreatedAtUtc = session.CreatedAtUtc,
                ActiveSinceUtc = session.ActiveSinceUtc,
                TerminatedAtUtc = session.TerminatedAtUtc,
                TerminationReason = session.TerminationReason
            });
            _db.KoreNetConnectivityIdempotencyCache.Add(new KoreNetConnectivityIdempotencyCacheEntity
            {
                Id = $"SessionManager|{request.IdempotencyKey}",
                ServiceName = "SessionManager",
                CacheKey = request.IdempotencyKey,
                CachedValue = session.SessionId
            });
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.SessionInitiated", new
            {
                session.SessionId, session.InitiatorNodeId, session.ResponderNodeId, request.CorrelationId
            });

            _logger.LogInformation("Session initiated. SessionId={SessionId} Initiator={Init} Responder={Resp}",
                session.SessionId, request.InitiatorNodeId, request.ResponderNodeId);

            return SessionOk(request.CorrelationId, session.SessionId, session.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<SessionOperationResult> ActivateSessionAsync(string sessionId, string correlationId, CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetSessions.FirstOrDefaultAsync(s => s.SessionId == sessionId, ct);
            if (entity == null)
                return SessionFail(correlationId, "NOT_FOUND", $"Session {sessionId} not found.");

            var session = ToSession(entity);
            // Advance through full handshake pipeline
            if (session.State == SessionState.INITIATED)
                session.AdvanceState(SessionState.HANDSHAKING);
            if (session.State == SessionState.HANDSHAKING)
                session.AdvanceState(SessionState.ESTABLISHED);
            if (session.State == SessionState.ESTABLISHED)
                session.AdvanceState(SessionState.AUTHENTICATED);
            if (session.State == SessionState.AUTHENTICATED)
                session.AdvanceState(SessionState.ACTIVE);
            ApplySession(session, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.SessionActivated", new
            {
                session.SessionId, correlationId
            });

            return SessionOk(correlationId, session.SessionId, session.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<SessionOperationResult> TerminateSessionAsync(string sessionId, string reason, string correlationId, CancellationToken ct = default)
    {
        await _lock.WaitAsync(ct);
        try
        {
            var entity = await _db.KoreNetSessions.FirstOrDefaultAsync(s => s.SessionId == sessionId, ct);
            if (entity == null)
                return SessionFail(correlationId, "NOT_FOUND", $"Session {sessionId} not found.");

            var session = ToSession(entity);
            if (session.State is SessionState.TERMINATED or SessionState.EXPIRED)
                return SessionOk(correlationId, session.SessionId, session.State);

            session.AdvanceState(SessionState.TERMINATED, reason);
            ApplySession(session, entity);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("KoreNet.SessionTerminated", new
            {
                session.SessionId, reason, correlationId
            });

            return SessionOk(correlationId, session.SessionId, session.State);
        }
        finally { _lock.Release(); }
    }

    public async Task<KoreNetSession?> GetSessionAsync(string sessionId, CancellationToken ct = default)
    {
        var entity = await _db.KoreNetSessions.AsNoTracking()
            .FirstOrDefaultAsync(s => s.SessionId == sessionId, ct);
        return entity == null ? null : ToSession(entity);
    }

    public async Task<IReadOnlyList<KoreNetSession>> GetActiveSessionsForNodeAsync(string nodeId, CancellationToken ct = default)
    {
        var entities = await _db.KoreNetSessions.AsNoTracking()
            .Where(s => s.State == nameof(SessionState.ACTIVE) &&
                        (s.InitiatorNodeId == nodeId || s.ResponderNodeId == nodeId))
            .ToListAsync(ct);
        return entities.Select(ToSession).ToList().AsReadOnly();
    }

    private static KoreNetSession ToSession(KoreNetSessionEntity e)
    {
        var s = new KoreNetSession
        {
            InitiatorNodeId = e.InitiatorNodeId,
            ResponderNodeId = e.ResponderNodeId,
            CorrelationId   = e.CorrelationId
        };
        Backing(s, "SessionId",         e.SessionId);
        Backing(s, "State",             Enum.Parse<SessionState>(e.State));
        Backing(s, "CreatedAtUtc",      e.CreatedAtUtc);
        Backing(s, "ActiveSinceUtc",    e.ActiveSinceUtc);
        Backing(s, "TerminatedAtUtc",   e.TerminatedAtUtc);
        Backing(s, "TerminationReason", e.TerminationReason);
        return s;
    }

    private static void ApplySession(KoreNetSession s, KoreNetSessionEntity e)
    {
        e.State             = s.State.ToString();
        e.ActiveSinceUtc    = s.ActiveSinceUtc;
        e.TerminatedAtUtc   = s.TerminatedAtUtc;
        e.TerminationReason = s.TerminationReason;
    }

    private static void Backing(object obj, string prop, object? val) =>
        obj.GetType().GetField($"<{prop}>k__BackingField", BindingFlags.NonPublic | BindingFlags.Instance)
                     ?.SetValue(obj, val);

    private static SessionOperationResult SessionOk(string corrId, string? sessionId, SessionState? state) =>
        new(true, corrId, sessionId, state, null, null);

    private static SessionOperationResult SessionFail(string corrId, string code, string msg) =>
        new(false, corrId, null, null, code, msg);
}
