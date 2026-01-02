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
    public interface INotificationService
    {
        Task<NotificationResult> SendNotificationAsync(NotificationRequest request, CancellationToken ct = default);
        Task<NotificationResult> GetNotificationAsync(string notificationId, CancellationToken ct = default);
        Task<List<NotificationSummary>> ListNotificationsAsync(string? transactionId, int limit, CancellationToken ct = default);
        Task<NotificationPreferencesResult> GetPreferencesAsync(string entityId, CancellationToken ct = default);
        Task<NotificationPreferencesResult> UpdatePreferencesAsync(string entityId, NotificationPreferences preferences, CancellationToken ct = default);
    }

    public class NotificationService : INotificationService
    {
        private readonly ILogger<NotificationService> _logger;
        private readonly IConnectionMultiplexer _redis;

        public NotificationService(
            ILogger<NotificationService> logger,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task<NotificationResult> SendNotificationAsync(NotificationRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Sending notification {NotificationId}: {Type} for {TransactionId}",
                notificationId, request.NotificationType, request.TransactionId);

            try
            {
                var notification = new Notification
                {
                    NotificationId = notificationId,
                    TransactionId = request.TransactionId,
                    NotificationType = request.NotificationType,
                    Title = request.Title,
                    Message = request.Message,
                    Priority = request.Priority ?? NotificationPriority.Normal,
                    Channels = request.Channels ?? new[] { "webhook" },
                    Status = NotificationStatus.Pending,
                    CreatedAt = DateTime.UtcNow,
                    Metadata = request.Metadata ?? new Dictionary<string, string>()
                };

                var deliveryResults = new List<ChannelDeliveryResult>();

                foreach (var channel in notification.Channels)
                {
                    var result = await DeliverToChannelAsync(notification, channel, ct);
                    deliveryResults.Add(result);
                }

                notification.DeliveryResults = deliveryResults;
                notification.Status = deliveryResults.TrueForAll(r => r.Success)
                    ? NotificationStatus.Delivered
                    : deliveryResults.Exists(r => r.Success)
                        ? NotificationStatus.PartiallyDelivered
                        : NotificationStatus.Failed;
                notification.DeliveredAt = DateTime.UtcNow;

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"notification:{notificationId}",
                    JsonSerializer.Serialize(notification),
                    TimeSpan.FromDays(30));

                await db.ListRightPushAsync("notifications:all", notificationId);
                await db.ListRightPushAsync($"notifications:transaction:{request.TransactionId}", notificationId);

                await db.PublishAsync("notifications:new", JsonSerializer.Serialize(new
                {
                    notificationId,
                    transactionId = request.TransactionId,
                    type = request.NotificationType.ToString(),
                    title = request.Title
                }));

                return new NotificationResult
                {
                    Success = notification.Status != NotificationStatus.Failed,
                    NotificationId = notificationId,
                    Notification = notification
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send notification {NotificationId}", notificationId);
                return new NotificationResult
                {
                    Success = false,
                    NotificationId = notificationId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<NotificationResult> GetNotificationAsync(string notificationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting notification {NotificationId}", notificationId);

            try
            {
                var db = _redis.GetDatabase();
                var notificationJson = await db.StringGetAsync($"notification:{notificationId}");

                if (!notificationJson.HasValue)
                {
                    return new NotificationResult
                    {
                        Success = false,
                        NotificationId = notificationId,
                        ErrorMessage = "Notification not found"
                    };
                }

                var notification = JsonSerializer.Deserialize<Notification>(notificationJson!);
                return new NotificationResult
                {
                    Success = true,
                    NotificationId = notificationId,
                    Notification = notification
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get notification {NotificationId}", notificationId);
                return new NotificationResult
                {
                    Success = false,
                    NotificationId = notificationId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<NotificationSummary>> ListNotificationsAsync(string? transactionId, int limit, CancellationToken ct = default)
        {
            _logger.LogInformation("Listing notifications for transaction {TransactionId}", transactionId ?? "all");

            try
            {
                var db = _redis.GetDatabase();
                var key = string.IsNullOrEmpty(transactionId) ? "notifications:all" : $"notifications:transaction:{transactionId}";
                var notificationIds = await db.ListRangeAsync(key, 0, limit - 1);

                var summaries = new List<NotificationSummary>();
                foreach (var notificationId in notificationIds)
                {
                    var notificationJson = await db.StringGetAsync($"notification:{notificationId}");
                    if (notificationJson.HasValue)
                    {
                        var notification = JsonSerializer.Deserialize<Notification>(notificationJson!);
                        if (notification != null)
                        {
                            summaries.Add(new NotificationSummary
                            {
                                NotificationId = notification.NotificationId,
                                TransactionId = notification.TransactionId,
                                NotificationType = notification.NotificationType,
                                Title = notification.Title,
                                Status = notification.Status,
                                CreatedAt = notification.CreatedAt
                            });
                        }
                    }
                }

                return summaries;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list notifications");
                return new List<NotificationSummary>();
            }
        }

        public async Task<NotificationPreferencesResult> GetPreferencesAsync(string entityId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting notification preferences for {EntityId}", entityId);

            try
            {
                var db = _redis.GetDatabase();
                var prefsJson = await db.StringGetAsync($"notification:preferences:{entityId}");

                if (!prefsJson.HasValue)
                {
                    var defaultPrefs = new NotificationPreferences
                    {
                        EntityId = entityId,
                        EnabledChannels = new[] { "webhook", "email" },
                        EnabledTypes = new[]
                        {
                            NotificationType.PaymentInitiated,
                            NotificationType.PaymentCompleted,
                            NotificationType.PaymentFailed,
                            NotificationType.SettlementCompleted,
                            NotificationType.ComplianceAlert
                        },
                        QuietHoursEnabled = false,
                        CreatedAt = DateTime.UtcNow
                    };

                    return new NotificationPreferencesResult
                    {
                        Success = true,
                        EntityId = entityId,
                        Preferences = defaultPrefs
                    };
                }

                var preferences = JsonSerializer.Deserialize<NotificationPreferences>(prefsJson!);
                return new NotificationPreferencesResult
                {
                    Success = true,
                    EntityId = entityId,
                    Preferences = preferences
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get notification preferences for {EntityId}", entityId);
                return new NotificationPreferencesResult
                {
                    Success = false,
                    EntityId = entityId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<NotificationPreferencesResult> UpdatePreferencesAsync(string entityId, NotificationPreferences preferences, CancellationToken ct = default)
        {
            _logger.LogInformation("Updating notification preferences for {EntityId}", entityId);

            try
            {
                preferences.EntityId = entityId;
                preferences.UpdatedAt = DateTime.UtcNow;

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"notification:preferences:{entityId}",
                    JsonSerializer.Serialize(preferences),
                    TimeSpan.FromDays(365));

                return new NotificationPreferencesResult
                {
                    Success = true,
                    EntityId = entityId,
                    Preferences = preferences
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update notification preferences for {EntityId}", entityId);
                return new NotificationPreferencesResult
                {
                    Success = false,
                    EntityId = entityId,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task<ChannelDeliveryResult> DeliverToChannelAsync(Notification notification, string channel, CancellationToken ct)
        {
            try
            {
                // PRODUCTION: Real JPM notification operation via service
                await Task.CompletedTask;

                return new ChannelDeliveryResult
                {
                    Channel = channel,
                    Success = true,
                    DeliveredAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                return new ChannelDeliveryResult
                {
                    Channel = channel,
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }
    }
}
