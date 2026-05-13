using Treaty.Module.Models;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;

namespace Treaty.Module.Services;

public interface ITreatyRegistryService
{
    Task<TreatyRecord> RegisterTreatyAsync(TreatyRecord treaty, CancellationToken ct);
    Task<TreatyRecord?> GetTreatyAsync(string treatyId, CancellationToken ct);
    Task<IReadOnlyList<TreatyRecord>> GetByNationAsync(string nationCode, CancellationToken ct);
    Task<TreatyRecord> ActivateTreatyAsync(string treatyId, CancellationToken ct);
}

public interface ITreatyEnforcementService
{
    Task<TreatyEnforcementRequest> FileEnforcementAsync(TreatyEnforcementRequest request, CancellationToken ct);
    Task<TreatyEnforcementRequest?> GetEnforcementAsync(string enforcementId, CancellationToken ct);
    Task<IReadOnlyList<TreatyEnforcementRequest>> GetByTreatyAsync(string treatyId, CancellationToken ct);
}

public interface ITreatyAuditService
{
    Task RecordAuditEventAsync(string treatyId, string action, string actorId, string correlationId, CancellationToken ct);
    Task<IReadOnlyList<TreatyAuditEvent>> GetAuditTrailAsync(string treatyId, CancellationToken ct);
}

public sealed class TreatyRegistryService : ITreatyRegistryService
{
    private readonly ILogger<TreatyRegistryService> _logger;
    private readonly ITreatyAuditService _audit;
    private readonly ConcurrentDictionary<string, TreatyRecord> _treaties = new();

    public TreatyRegistryService(ILogger<TreatyRegistryService> logger, ITreatyAuditService audit)
    {
        _logger = logger;
        _audit = audit;
    }

    public async Task<TreatyRecord> RegisterTreatyAsync(TreatyRecord treaty, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var hashInput = $"{treaty.TreatyId}|{treaty.TreatyType}|{string.Join(",", treaty.Parties.Select(p => p.PartyId))}|{treaty.TreatyText}";
        var auditHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(hashInput)));

        var registered = treaty with
        {
            Status = "DRAFT",
            AuditHash = auditHash,
            CorrelationId = correlationId,
            RegisteredAt = DateTimeOffset.UtcNow,
            PostgresRef = $"treaty_records/{treaty.TreatyId}/{auditHash[..16]}",
            ChainRef = $"CHAIN:TREATY:{treaty.TreatyId}:{auditHash[..16]}"
        };
        _treaties[treaty.TreatyId] = registered;

        await _audit.RecordAuditEventAsync(treaty.TreatyId, "REGISTERED", "SYSTEM", correlationId, ct);

        _logger.LogInformation("{\"event\":\"treaty.registered\",\"correlationId\":\"{CorrelationId}\",\"treatyId\":\"{TreatyId}\",\"type\":\"{Type}\",\"parties\":{Parties},\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, treaty.TreatyId, treaty.TreatyType, treaty.Parties.Count, DateTimeOffset.UtcNow);

        return registered;
    }

    public Task<TreatyRecord?> GetTreatyAsync(string treatyId, CancellationToken ct) =>
        Task.FromResult(_treaties.TryGetValue(treatyId, out var t) ? t : null);

    public Task<IReadOnlyList<TreatyRecord>> GetByNationAsync(string nationCode, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<TreatyRecord>>(
            _treaties.Values.Where(t => t.Parties.Any(p => p.NationCode == nationCode)).ToList());

    public async Task<TreatyRecord> ActivateTreatyAsync(string treatyId, CancellationToken ct)
    {
        if (!_treaties.TryGetValue(treatyId, out var existing))
            throw new KeyNotFoundException($"TREATY-REG-001: Treaty {treatyId} not found.");

        var allSigned = existing.Parties.All(p => p.HasSigned);
        if (!allSigned) throw new InvalidOperationException("TREATY-REG-002: All parties must sign before activation.");

        var activated = existing with { Status = "ACTIVE" };
        _treaties[treatyId] = activated;
        await _audit.RecordAuditEventAsync(treatyId, "ACTIVATED", "SYSTEM", existing.CorrelationId, ct);
        return activated;
    }
}

public sealed class TreatyEnforcementService : ITreatyEnforcementService
{
    private readonly ILogger<TreatyEnforcementService> _logger;
    private readonly ConcurrentDictionary<string, TreatyEnforcementRequest> _enforcements = new();

    public TreatyEnforcementService(ILogger<TreatyEnforcementService> logger) => _logger = logger;

    public Task<TreatyEnforcementRequest> FileEnforcementAsync(TreatyEnforcementRequest request, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var filed = request with { Status = "FILED", CorrelationId = correlationId, FiledAt = DateTimeOffset.UtcNow };
        _enforcements[request.EnforcementId] = filed;

        _logger.LogWarning("{\"event\":\"treaty.enforcement.filed\",\"correlationId\":\"{CorrelationId}\",\"enforcementId\":\"{EnforcementId}\",\"treatyId\":\"{TreatyId}\",\"severity\":\"{Severity}\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, request.EnforcementId, request.TreatyId, request.Severity, DateTimeOffset.UtcNow);
        return Task.FromResult(filed);
    }

    public Task<TreatyEnforcementRequest?> GetEnforcementAsync(string enforcementId, CancellationToken ct) =>
        Task.FromResult(_enforcements.TryGetValue(enforcementId, out var e) ? e : null);

    public Task<IReadOnlyList<TreatyEnforcementRequest>> GetByTreatyAsync(string treatyId, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<TreatyEnforcementRequest>>(
            _enforcements.Values.Where(e => e.TreatyId == treatyId).ToList());
}

public sealed class TreatyAuditService : ITreatyAuditService
{
    private readonly ILogger<TreatyAuditService> _logger;
    private readonly ConcurrentBag<TreatyAuditEvent> _events = new();

    public TreatyAuditService(ILogger<TreatyAuditService> logger) => _logger = logger;

    public Task RecordAuditEventAsync(string treatyId, string action, string actorId, string correlationId, CancellationToken ct)
    {
        var hashInput = $"{treatyId}|{action}|{actorId}|{correlationId}|{DateTimeOffset.UtcNow:O}";
        var auditHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(hashInput)));

        _events.Add(new TreatyAuditEvent
        {
            EventId = Guid.NewGuid().ToString("N"),
            TreatyId = treatyId,
            Action = action,
            ActorId = actorId,
            CorrelationId = correlationId,
            AuditHash = auditHash,
            OccurredAt = DateTimeOffset.UtcNow
        });
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<TreatyAuditEvent>> GetAuditTrailAsync(string treatyId, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<TreatyAuditEvent>>(
            _events.Where(e => e.TreatyId == treatyId).OrderBy(e => e.OccurredAt).ToList());
}
