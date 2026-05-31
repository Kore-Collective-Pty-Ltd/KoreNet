using KoreNet.Common.Eventing;
using KoreNet.Liquidity.Reservations.Models;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using System.Text.Json;

namespace KoreNet.Liquidity.Reservations.Services;

/// <summary>
/// Atomic reservation/hold/release with Redis-backed idempotency.
/// TxId dedup: first writer wins; duplicate requests return the existing reservation.
/// </summary>
public sealed class ReservationService
{
    private readonly IDatabase _redis;
    private readonly IEventPublisher _publisher;
    private readonly ILogger<ReservationService> _log;
    private static readonly JsonSerializerOptions _json = new(JsonSerializerDefaults.Web);

    private const string IdxByTxId = "reservations:txid:";
    private const string IdxById   = "reservations:id:";

    public ReservationService(
        IConnectionMultiplexer redis,
        IEventPublisher publisher,
        ILogger<ReservationService> log)
    {
        _redis     = redis.GetDatabase();
        _publisher = publisher;
        _log       = log;
    }

    public async Task<(Reservation reservation, bool created)> ReserveAsync(
        ReserveRequest req, CancellationToken ct = default)
    {
        // Idempotency: check existing by TxId
        var idempotencyKey = $"{IdxByTxId}{req.TxId}";
        var existing       = await _redis.StringGetAsync(idempotencyKey);
        if (existing.HasValue)
        {
            var r = JsonSerializer.Deserialize<Reservation>((string)existing!, _json)!;
            _log.LogInformation("Reservation idempotent hit TxId={TxId} -> {Id}", req.TxId, r.Id);
            return (r, false);
        }

        var now   = DateTimeOffset.UtcNow;
        var resId = $"RES-{Guid.NewGuid():N}";
        var res   = new Reservation
        {
            Id            = resId,
            Asset         = req.Asset,
            Net           = req.Net,
            Amount        = req.Amount,
            TxId          = req.TxId,
            CorrelationId = req.CorrelationId,
            Status        = ReservationStatus.Active,
            CreatedAt     = now,
            ExpiresAt     = now.AddSeconds(req.TtlSeconds)
        };

        var serialized = JsonSerializer.Serialize(res, _json);
        var ttl        = TimeSpan.FromSeconds(req.TtlSeconds + 60); // +60s grace

        // Atomic: set id-key and txid-key together
        var tx = _redis.CreateTransaction();
        _ = tx.StringSetAsync($"{IdxById}{resId}", serialized, ttl);
        _ = tx.StringSetAsync(idempotencyKey, serialized, ttl);
        var committed = await tx.ExecuteAsync();

        if (!committed)
        {
            var err = new ErrorEvent
            {
                ErrorCode     = ErrorCodes.ReservationConflict,
                Message       = $"Redis tx failed for TxId={req.TxId}",
                Component     = "Liquidity.Reservations",
                CorrelationId = req.CorrelationId
            };
            await _publisher.PublishErrorAsync(err, ServiceBusTopics.SettlementErrors, ct);
            throw new InvalidOperationException($"Reservation transaction failed for TxId={req.TxId}");
        }

        var env = EventEnvelope.Create("liquidity.reservation.created", res, correlationId: req.CorrelationId);
        await _publisher.PublishAsync(env, ServiceBusTopics.SettlementErrors, ct);

        _log.LogInformation("Reservation created {Id} for TxId={TxId}", resId, req.TxId);
        return (res, true);
    }

    public async Task<Reservation> ReleaseAsync(ReleaseRequest req, CancellationToken ct = default)
    {
        var key      = $"{IdxById}{req.ReservationId}";
        var existing = await _redis.StringGetAsync(key);
        if (!existing.HasValue)
            throw new KeyNotFoundException($"Reservation {req.ReservationId} not found");

        var res = JsonSerializer.Deserialize<Reservation>((string)existing!, _json)!;
        if (res.Status != ReservationStatus.Active)
        {
            _log.LogWarning("Reservation {Id} already {Status}", res.Id, res.Status);
            return res;
        }

        var released = res with { Status = ReservationStatus.Released };
        await _redis.StringSetAsync(key, JsonSerializer.Serialize(released, _json), TimeSpan.FromHours(24));

        var env = EventEnvelope.Create("liquidity.reservation.released", released, correlationId: req.CorrelationId);
        await _publisher.PublishAsync(env, ServiceBusTopics.SettlementErrors, ct);

        _log.LogInformation("Reservation released {Id}", req.ReservationId);
        return released;
    }

    public async Task<Reservation> ExtendAsync(ExtendRequest req, CancellationToken ct = default)
    {
        var key      = $"{IdxById}{req.ReservationId}";
        var existing = await _redis.StringGetAsync(key);
        if (!existing.HasValue)
            throw new KeyNotFoundException($"Reservation {req.ReservationId} not found");

        var res      = JsonSerializer.Deserialize<Reservation>((string)existing!, _json)!;
        var extended = res with { ExpiresAt = DateTimeOffset.UtcNow.AddSeconds(req.TtlSeconds) };
        var ttl      = TimeSpan.FromSeconds(req.TtlSeconds + 60);

        await _redis.StringSetAsync(key, JsonSerializer.Serialize(extended, _json), ttl);
        _log.LogInformation("Reservation extended {Id} to {ExpiresAt}", extended.Id, extended.ExpiresAt);
        return extended;
    }
}
