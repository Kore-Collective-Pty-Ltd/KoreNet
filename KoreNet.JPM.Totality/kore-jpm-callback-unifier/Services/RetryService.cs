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
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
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
                _logger.LogError("PRODUCTION: Random data generation not allowed in production");
                throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");

                if (success)
                {
                    retryItem.Status = RetryStatus.Succeeded;
                    await db.SortedSetRemoveAsync("retry:scheduled", retryId);

                    _logger.LogInformation("Retry {RetryId} succeeded on attempt {Attempt}", retryId, retryItem.AttemptCount);
                }
                else if (retryItem.AttemptCount >= retryItem.MaxAttempts)
                {
                    retryItem.Status = RetryStatus.Exhausted;
                    await db.SortedSetRemoveAsync("retry:scheduled", retryId);

                    await MoveToDeadLetterAsync(retryId, "Max retries exhausted", ct);

                    _logger.LogWarning("Retry {RetryId} exhausted after {Attempts} attempts", retryId, retryItem.AttemptCount);
                }
                else
                {
                    var delay = CalculateNextDelay(retryItem.Policy, retryItem.AttemptCount);
                    retryItem.NextRetryAt = DateTime.UtcNow.Add(delay);
                    retryItem.Status = RetryStatus.Pending;

                    await db.SortedSetAddAsync("retry:scheduled", retryId, retryItem.NextRetryAt.Ticks);

                    _logger.LogInformation("Retry {RetryId} failed, next attempt at {NextRetryAt}", retryId, retryItem.NextRetryAt);
                }

                await db.StringSetAsync($"retry:{retryId}", JsonSerializer.Serialize(retryItem));

                return new RetryResult
                {
                    Success = success,
                    RetryId = retryId,
                    AttemptCount = retryItem.AttemptCount,
                    Status = retryItem.Status
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process retry {RetryId}", retryId);
                return new RetryResult
                {
                    Success = false,
                    RetryId = retryId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<RetryItem>> GetPendingRetriesAsync(int limit, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting pending retries");

            try
            {
                var db = _redis.GetDatabase();
                var now = DateTime.UtcNow.Ticks;

                var retryIds = await db.SortedSetRangeByScoreAsync(
                    "retry:scheduled",
                    0,
                    now,
                    take: limit);

                var retries = new List<RetryItem>();
                foreach (var retryId in retryIds)
                {
                    var retryJson = await db.StringGetAsync($"retry:{retryId}");
                    if (retryJson.HasValue)
                    {
                        var retry = JsonSerializer.Deserialize<RetryItem>(retryJson!);
                        if (retry != null)
                        {
                            retries.Add(retry);
                        }
                    }
                }

                return retries;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get pending retries");
                return new List<RetryItem>();
            }
        }

        public async Task<RetryResult> CancelRetryAsync(string retryId, CancellationToken ct = default)
        {
            _logger.LogInformation("Cancelling retry {RetryId}", retryId);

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
                if (retryItem != null)
                {
                    retryItem.Status = RetryStatus.Cancelled;
                    retryItem.CancelledAt = DateTime.UtcNow;

                    await db.StringSetAsync($"retry:{retryId}", JsonSerializer.Serialize(retryItem));
                    await db.SortedSetRemoveAsync("retry:scheduled", retryId);
                }

                return new RetryResult
                {
                    Success = true,
                    RetryId = retryId,
                    Status = RetryStatus.Cancelled
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cancel retry {RetryId}", retryId);
                return new RetryResult
                {
                    Success = false,
                    RetryId = retryId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<DeadLetterResult> MoveToDeadLetterAsync(string retryId, string reason, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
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
                return new List<DeadLetterItem>();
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
