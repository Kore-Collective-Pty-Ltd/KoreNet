namespace CardCorrespondence.Module.Models;

public class CardNotification
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string UserId { get; set; } = string.Empty;
    public string CardId { get; set; } = string.Empty;
    public NotificationType Type { get; set; }
    public NotificationChannel Channel { get; set; }
    public string Subject { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, string> Data { get; set; } = new();
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? SentAt { get; set; }
    public NotificationStatus Status { get; set; } = NotificationStatus.Pending;
}

public enum NotificationType
{
    TransactionAlert,
    CardActivation,
    CardBlocked,
    CardExpiring,
    LimitExceeded,
    FraudAlert,
    PaymentDeclined
}

public enum NotificationChannel
{
    Email,
    SMS,
    Push
}

public enum NotificationStatus
{
    Pending,
    Sent,
    Failed,
    Delivered
}

public class SendNotificationRequest
{
    public string UserId { get; set; } = string.Empty;
    public string CardId { get; set; } = string.Empty;
    public NotificationType Type { get; set; }
    public List<NotificationChannel> Channels { get; set; } = new();
    public Dictionary<string, string> Data { get; set; } = new();
}

public class SendNotificationResponse
{
    public bool Success { get; set; }
    public string NotificationId { get; set; } = string.Empty;
    public Dictionary<NotificationChannel, bool> ChannelResults { get; set; } = new();
    public string Message { get; set; } = string.Empty;
}
