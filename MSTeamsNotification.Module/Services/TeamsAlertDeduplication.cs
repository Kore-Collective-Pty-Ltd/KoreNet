using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace MSTeamsNotification.Module.Services;

public enum TeamsAlertLeaseStatus
{
    Acquired,
    AlreadyDelivered,
    InProgress,
}

public sealed record TeamsAlertLease(
    TeamsAlertLeaseStatus Status,
    string Key,
    string Token);

/// <summary>
/// Durable compare-and-set dedupe lease for Teams alert delivery. Redis is the
/// module's existing production state surface; the lease prevents a second
/// replica or an at-least-once Service Bus redelivery from posting the same
/// incident card twice.
/// </summary>
public interface ITeamsAlertDeduplication
{
    Task<TeamsAlertLease> TryBeginAsync(string dedupeKey, CancellationToken cancellationToken = default);
    Task MarkDeliveredAsync(TeamsAlertLease lease, string? deliveryReceiptId, CancellationToken cancellationToken = default);
    Task AbandonLeaseAsync(TeamsAlertLease lease, CancellationToken cancellationToken = default);
}

public sealed class RedisTeamsAlertDeduplication : ITeamsAlertDeduplication
{
    private static readonly TimeSpan DeliveredRetention = TimeSpan.FromDays(30);

    private readonly IConnectionMultiplexer _redis;
    private readonly IConfiguration _configuration;
    private readonly ILogger<RedisTeamsAlertDeduplication> _logger;

    public RedisTeamsAlertDeduplication(
        IConnectionMultiplexer redis,
        IConfiguration configuration,
        ILogger<RedisTeamsAlertDeduplication> logger)
    {
        _redis = redis;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<TeamsAlertLease> TryBeginAsync(string dedupeKey, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (string.IsNullOrWhiteSpace(dedupeKey))
        {
            throw new ArgumentException("dedupeKey is required", nameof(dedupeKey));
        }

        var key = RedisKey(dedupeKey);
        var token = "processing:" + Guid.NewGuid().ToString("N");
        var processingExpiry = TimeSpan.FromSeconds(Math.Max(
            60,
            _configuration.GetValue("TeamsEventBus:DedupeProcessingLeaseSeconds", 600)));
        var database = _redis.GetDatabase();
        var acquired = await database.StringSetAsync(
            key,
            token,
            processingExpiry,
            When.NotExists,
            CommandFlags.DemandMaster).ConfigureAwait(false);
        if (acquired)
        {
            return new TeamsAlertLease(TeamsAlertLeaseStatus.Acquired, key, token);
        }

        var existing = await database.StringGetAsync(key, CommandFlags.PreferMaster).ConfigureAwait(false);
        if (existing.HasValue && existing.ToString().StartsWith("delivered:", StringComparison.Ordinal))
        {
            return new TeamsAlertLease(TeamsAlertLeaseStatus.AlreadyDelivered, key, token);
        }
        return new TeamsAlertLease(TeamsAlertLeaseStatus.InProgress, key, token);
    }

    public async Task MarkDeliveredAsync(
        TeamsAlertLease lease,
        string? deliveryReceiptId,
        CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var database = _redis.GetDatabase();
        var marker = "delivered:" + (deliveryReceiptId ?? "no-provider-id") + ":" + DateTimeOffset.UtcNow.ToString("O");
        const string script = @"
if redis.call('get', KEYS[1]) == ARGV[1] then
  redis.call('set', KEYS[1], ARGV[2], 'PX', ARGV[3])
  return 1
else
  return 0
end";
        var result = (int)(long)await database.ScriptEvaluateAsync(
            script,
            new RedisKey[] { lease.Key },
            new RedisValue[]
            {
                lease.Token,
                marker,
                (long)DeliveredRetention.TotalMilliseconds,
            },
            CommandFlags.DemandMaster).ConfigureAwait(false);
        if (result != 1)
        {
            _logger.LogWarning("Teams alert dedupe lease {Key} could not be marked delivered because the token no longer matches", lease.Key);
        }
    }

    public async Task AbandonLeaseAsync(TeamsAlertLease lease, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var database = _redis.GetDatabase();
        const string script = @"
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('del', KEYS[1])
else
  return 0
end";
        await database.ScriptEvaluateAsync(
            script,
            new RedisKey[] { lease.Key },
            new RedisValue[] { lease.Token },
            CommandFlags.DemandMaster).ConfigureAwait(false);
    }

    private static string RedisKey(string dedupeKey)
    {
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(dedupeKey))).ToLowerInvariant();
        return "teams:alert-dedupe:" + hash;
    }
}
