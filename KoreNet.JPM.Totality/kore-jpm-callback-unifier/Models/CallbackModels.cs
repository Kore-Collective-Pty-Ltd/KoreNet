using System;
using System.Collections.Generic;

namespace KoreNet.JPM.CallbackUnifier.Models
{
    public enum CallbackType
    {
        Unknown = -1,
        PaymentStatus,
        SettlementConfirmation,
        ComplianceAlert,
        SWIFTgpi,
        LedgerUpdate,
        FraudAlert,
        RegulatoryNotification,
        WebhookTest
    }

    public enum CallbackStatus
    {
        Received,
        ValidationFailed,
        Processing,
        RoutingFailed,
        Processed,
        Failed
    }

    public enum WebhookStatus
    {
        Active,
        Inactive,
        Suspended,
        Deleted
    }

    public enum NotificationType
    {
        PaymentInitiated,
        PaymentCompleted,
        PaymentFailed,
        SettlementCompleted,
        ComplianceAlert,
        FraudAlert,
        SystemAlert,
        CallbackReceived
    }

    public enum NotificationStatus
    {
        Pending,
        Delivered,
        PartiallyDelivered,
        Failed
    }

    public enum NotificationPriority
    {
        Low,
        Normal,
        High,
        Critical
    }

    public enum RetryStatus
    {
        Pending,
        Processing,
        Succeeded,
        Failed,
        Exhausted,
        Cancelled
    }

    public enum RuleStatus
    {
        Active,
        Inactive,
        Deleted
    }

    public class Callback
    {
        public string CallbackId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public CallbackType CallbackType { get; set; }
        public string Source { get; set; } = string.Empty;
        public CallbackStatus Status { get; set; }
        public Dictionary<string, object>? Payload { get; set; }
        public DateTime ReceivedAt { get; set; }
        public DateTime? ProcessedAt { get; set; }
        public List<string>? RoutedTo { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class CallbackRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public CallbackType CallbackType { get; set; }
        public string Source { get; set; } = string.Empty;
        public Dictionary<string, object>? Payload { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class CallbackResult
    {
        public bool Success { get; set; }
        public string CallbackId { get; set; } = string.Empty;
        public Callback? Callback { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CallbackSummary
    {
        public string CallbackId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public CallbackType CallbackType { get; set; }
        public CallbackStatus Status { get; set; }
        public DateTime ReceivedAt { get; set; }
        public DateTime? ProcessedAt { get; set; }
    }

    public class CallbackStats
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public int TotalCallbacks { get; set; }
        public int ProcessedCallbacks { get; set; }
        public int FailedCallbacks { get; set; }
        public int PendingCallbacks { get; set; }
        public TimeSpan AverageProcessingTime { get; set; }
        public Dictionary<CallbackType, int> CallbacksByType { get; set; } = new();
        public Dictionary<string, int> CallbacksBySource { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class CallbackStatsResult
    {
        public bool Success { get; set; }
        public CallbackStats? Stats { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class Webhook
    {
        public string WebhookId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
        public List<string> Events { get; set; } = new();
        public string Secret { get; set; } = string.Empty;
        public WebhookStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public Dictionary<string, string> Headers { get; set; } = new();
        public RetryPolicy? RetryPolicy { get; set; }
    }

    public class WebhookRegistration
    {
        public string EntityId { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
        public List<string>? Events { get; set; }
        public Dictionary<string, string>? Headers { get; set; }
        public RetryPolicy? RetryPolicy { get; set; }
    }

    public class WebhookUpdate
    {
        public string? Url { get; set; }
        public List<string>? Events { get; set; }
        public Dictionary<string, string>? Headers { get; set; }
        public WebhookStatus? Status { get; set; }
        public RetryPolicy? RetryPolicy { get; set; }
    }

    public class WebhookResult
    {
        public bool Success { get; set; }
        public string WebhookId { get; set; } = string.Empty;
        public Webhook? Webhook { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class WebhookSummary
    {
        public string WebhookId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
        public WebhookStatus Status { get; set; }
        public int EventCount { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class WebhookPayload
    {
        public string Event { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object>? Data { get; set; }
    }

    public class WebhookDelivery
    {
        public string DeliveryId { get; set; } = string.Empty;
        public string WebhookId { get; set; } = string.Empty;
        public WebhookPayload? Payload { get; set; }
        public int StatusCode { get; set; }
        public bool Success { get; set; }
        public TimeSpan Duration { get; set; }
        public DateTime DeliveredAt { get; set; }
        public string? ResponseBody { get; set; }
    }

    public class WebhookDeliveryResult
    {
        public bool Success { get; set; }
        public string DeliveryId { get; set; } = string.Empty;
        public int StatusCode { get; set; }
        public TimeSpan Duration { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class WebhookTestResult
    {
        public bool Success { get; set; }
        public string WebhookId { get; set; } = string.Empty;
        public string DeliveryId { get; set; } = string.Empty;
        public int StatusCode { get; set; }
        public TimeSpan Duration { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RetryPolicy
    {
        public int MaxRetries { get; set; } = 5;
        public TimeSpan InitialDelay { get; set; } = TimeSpan.FromSeconds(5);
        public TimeSpan MaxDelay { get; set; } = TimeSpan.FromMinutes(30);
        public double BackoffMultiplier { get; set; } = 2;
    }

    public class Notification
    {
        public string NotificationId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public NotificationType NotificationType { get; set; }
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public NotificationPriority Priority { get; set; }
        public string[] Channels { get; set; } = Array.Empty<string>();
        public NotificationStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? DeliveredAt { get; set; }
        public List<ChannelDeliveryResult>? DeliveryResults { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class NotificationRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public NotificationType NotificationType { get; set; }
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public NotificationPriority? Priority { get; set; }
        public string[]? Channels { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class NotificationResult
    {
        public bool Success { get; set; }
        public string NotificationId { get; set; } = string.Empty;
        public Notification? Notification { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class NotificationSummary
    {
        public string NotificationId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public NotificationType NotificationType { get; set; }
        public string Title { get; set; } = string.Empty;
        public NotificationStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class ChannelDeliveryResult
    {
        public string Channel { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime? DeliveredAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class NotificationPreferences
    {
        public string EntityId { get; set; } = string.Empty;
        public string[] EnabledChannels { get; set; } = Array.Empty<string>();
        public NotificationType[] EnabledTypes { get; set; } = Array.Empty<NotificationType>();
        public bool QuietHoursEnabled { get; set; }
        public TimeSpan? QuietHoursStart { get; set; }
        public TimeSpan? QuietHoursEnd { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
    }

    public class NotificationPreferencesResult
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public NotificationPreferences? Preferences { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RoutingResult
    {
        public bool Success { get; set; }
        public string CallbackId { get; set; } = string.Empty;
        public List<string>? RoutedTo { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RoutingRule
    {
        public string RuleId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string? Description { get; set; }
        public List<RoutingCondition>? Conditions { get; set; }
        public List<string> Destinations { get; set; } = new();
        public int Priority { get; set; }
        public RuleStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class RoutingCondition
    {
        public string Field { get; set; } = string.Empty;
        public string Operator { get; set; } = "equals";
        public string? Value { get; set; }
    }

    public class RoutingRuleResult
    {
        public bool Success { get; set; }
        public string RuleId { get; set; } = string.Empty;
        public RoutingRule? Rule { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RetryItem
    {
        public string RetryId { get; set; } = string.Empty;
        public string WebhookId { get; set; } = string.Empty;
        public WebhookPayload? Payload { get; set; }
        public RetryPolicy Policy { get; set; } = new();
        public int AttemptCount { get; set; }
        public int MaxAttempts { get; set; }
        public DateTime NextRetryAt { get; set; }
        public DateTime? LastAttemptAt { get; set; }
        public DateTime? CancelledAt { get; set; }
        public RetryStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class RetryResult
    {
        public bool Success { get; set; }
        public string RetryId { get; set; } = string.Empty;
        public int AttemptCount { get; set; }
        public RetryStatus Status { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime NextRetryAt { get; set; }
    }

    public class DeadLetterItem
    {
        public string DeadLetterId { get; set; } = string.Empty;
        public string OriginalRetryId { get; set; } = string.Empty;
        public string WebhookId { get; set; } = string.Empty;
        public WebhookPayload? Payload { get; set; }
        public string Reason { get; set; } = string.Empty;
        public int AttemptCount { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class DeadLetterResult
    {
        public bool Success { get; set; }
        public string DeadLetterId { get; set; } = string.Empty;
        public DeadLetterItem? DeadLetterItem { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
