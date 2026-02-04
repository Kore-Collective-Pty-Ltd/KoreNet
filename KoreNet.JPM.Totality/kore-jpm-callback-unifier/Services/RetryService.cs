using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.CallbackUnifier.Models;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    public interface IRetryService
    {
        Task ScheduleRetryAsync(string webhookId, WebhookPayload payload, RetryPolicy policy, CancellationToken ct = default);
        Task<RetryResult> ProcessRetryAsync(string retryId, CancellationToken ct = default);
        Task<List<RetryItem>> GetPendingRetriesAsync(int limit, CancellationToken ct = default);
        Task<RetryResult> CancelRetryAsync(string retryId, CancellationToken ct = default);
        Task<DeadLetterResult> MoveToDeadLetterAsync(string retryId, string reason, CancellationToken ct = default);
        Task<List<DeadLetterItem>> GetDeadLetterItemsAsync(int limit, CancellationToken ct = default);
        Task<RetryResult> ReplayDeadLetterAsync(string deadLetterId, CancellationToken ct = default);
    }

    public class RetryService : IRetryService
    {
        private readonly ILogger<RetryService> _logger;
        private readonly IConnectionMultiplexer _redis;

        public RetryService(
            ILogger<RetryService> logger,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task ScheduleRetryAsync(string webhookId, WebhookPayload payload, RetryPolicy policy, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Scheduling retry {RetryId} for webhook {WebhookId}", retryId, webhookId);

            try
            {
                var retryItem = new RetryItem
                {
                    RetryId = retryId,
                    WebhookId = webhookId,
                    Payload = payload,
                    Policy = policy,
                    AttemptCount = 0,
                    MaxAttempts = policy.MaxRetries,
                    NextRetryAt = DateTime.UtcNow.Add(policy.InitialDelay),
                    Status = RetryStatus.Pending,
                    CreatedAt = DateTime.UtcNow
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"retry:{retryId}",
                    JsonSerializer.Serialize(retryItem),
                    TimeSpan.FromDays(7));

                await db.SortedSetAddAsync(
                    "retry:scheduled",
                    retryId,
                    retryItem.NextRetryAt.Ticks);

                await db.ListRightPushAsync($"retry:webhook:{webhookId}", retryId);

                _logger.LogInformation("Scheduled retry {RetryId} for {NextRetryAt}", retryId, retryItem.NextRetryAt);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to schedule retry for webhook {WebhookId}", webhookId);
            }
        }

        public async Task<RetryResult> ProcessRetryAsync(string retryId, CancellationToken ct = default)
        {
            _logger.LogInformation("Processing retry {RetryId}", retryId);

            try
            {
                var db = _redis.GetDatabase();
                var retryJson = await db.StringGetAsync($"retry:{retryId}");

                if (!retryJson.HasValue)
                {
                    return new RetryResult
                    {
                        Success = false,
                        RetryId = retryId,
                        ErrorMessage = "Retry item not found"
                    };
                }

                var retryItem = JsonSerializer.Deserialize<RetryItem>(retryJson!);
                if (retryItem == null)
                {
                    return new RetryResult
                    {
                        Success = false,
                        RetryId = retryId,
                        ErrorMessage = "Failed to deserialize retry item"
                    };
                }

                retryItem.AttemptCount++;
                retryItem.LastAttemptAt = DateTime.UtcNow;

                // PRODUCTION: Random data generation not allowed - requires real service integration
                // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Moving retry {RetryId} to dead letter queue as {DeadLetterId}", retryId, deadLetterId);

            try
            {
                var db = _redis.GetDatabase();
                var retryJson = await db.StringGetAsync($"retry:{retryId}");

                if (!retryJson.HasValue)
                {
                    return new DeadLetterResult
                    {
                        Success = false,
                        DeadLetterId = deadLetterId,
                        ErrorMessage = "Retry item not found"
                    };
                }

                var retryItem = JsonSerializer.Deserialize<RetryItem>(retryJson!);

                var deadLetterItem = new DeadLetterItem
                {
                    DeadLetterId = deadLetterId,
                    OriginalRetryId = retryId,
                    WebhookId = retryItem?.WebhookId ?? "",
                    Payload = retryItem?.Payload,
                    Reason = reason,
                    AttemptCount = retryItem?.AttemptCount ?? 0,
                    CreatedAt = DateTime.UtcNow
                };

                await db.StringSetAsync(
                    $"deadletter:{deadLetterId}",
                    JsonSerializer.Serialize(deadLetterItem),
                    TimeSpan.FromDays(30));

                await db.ListRightPushAsync("deadletter:all", deadLetterId);

                return new DeadLetterResult
                {
                    Success = true,
                    DeadLetterId = deadLetterId,
                    DeadLetterItem = deadLetterItem
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to move retry {RetryId} to dead letter", retryId);
                return new DeadLetterResult
                {
                    Success = false,
                    DeadLetterId = deadLetterId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<DeadLetterItem>> GetDeadLetterItemsAsync(int limit, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting dead letter items");

            try
            {
                var db = _redis.GetDatabase();
                var deadLetterIds = await db.ListRangeAsync("deadletter:all", 0, limit - 1);

                var items = new List<DeadLetterItem>();
                foreach (var deadLetterId in deadLetterIds)
                {
                    var itemJson = await db.StringGetAsync($"deadletter:{deadLetterId}");
                    if (itemJson.HasValue)
                    {
                        var item = JsonSerializer.Deserialize<DeadLetterItem>(itemJson!);
                        if (item != null)
                        {
                            items.Add(item);
                        }
                    }
                }

                return items;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get dead letter items");
                return new List<DeadLetterItem>(); // Production: empty list return
            }
        }

        public async Task<RetryResult> ReplayDeadLetterAsync(string deadLetterId, CancellationToken ct = default)
        {
            _logger.LogInformation("Replaying dead letter {DeadLetterId}", deadLetterId);

            try
            {
                var db = _redis.GetDatabase();
                var itemJson = await db.StringGetAsync($"deadletter:{deadLetterId}");

                if (!itemJson.HasValue)
                {
                    return new RetryResult
                    {
                        Success = false,
                        RetryId = deadLetterId,
                        ErrorMessage = "Dead letter item not found"
                    };
                }

                var deadLetterItem = JsonSerializer.Deserialize<DeadLetterItem>(itemJson!);
                if (deadLetterItem?.Payload != null)
                {
                    await ScheduleRetryAsync(
                        deadLetterItem.WebhookId,
                        deadLetterItem.Payload,
                        new RetryPolicy
                        {
                            MaxRetries = 3,
                            InitialDelay = TimeSpan.FromSeconds(5),
                            MaxDelay = TimeSpan.FromMinutes(5),
                            BackoffMultiplier = 2
                        },
                        ct);
                }

                await db.KeyDeleteAsync($"deadletter:{deadLetterId}");
                await db.ListRemoveAsync("deadletter:all", deadLetterId);

                return new RetryResult
                {
                    Success = true,
                    RetryId = deadLetterId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to replay dead letter {DeadLetterId}", deadLetterId);
                return new RetryResult
                {
                    Success = false,
                    RetryId = deadLetterId,
                    ErrorMessage = ex.Message
                };
            }
        }

        private TimeSpan CalculateNextDelay(RetryPolicy policy, int attemptCount)
        {
            var delay = policy.InitialDelay.TotalSeconds * Math.Pow(policy.BackoffMultiplier, attemptCount - 1);
            var maxDelay = policy.MaxDelay.TotalSeconds;

            return TimeSpan.FromSeconds(Math.Min(delay, maxDelay));
        }
    }
}
