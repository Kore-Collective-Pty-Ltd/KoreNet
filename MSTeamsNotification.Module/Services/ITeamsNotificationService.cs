namespace MSTeamsNotification.Module.Services;

public interface ITeamsNotificationService
{
    Task<bool> SendNotificationAsync(TeamsNotification notification);
    Task<bool> SendAdaptiveCardAsync(AdaptiveCardNotification notification);
    Task<bool> SendAlertAsync(TeamsAlert alert);
    Task<IEnumerable<NotificationChannel>> GetChannelsAsync();
    Task<bool> RegisterChannelAsync(ChannelRegistration registration);
    Task<bool> RemoveChannelAsync(string channelId);
    Task<bool> TestChannelAsync(string channelId);
    Task<IEnumerable<NotificationTemplate>> GetTemplatesAsync();
    Task<bool> CreateTemplateAsync(NotificationTemplate template);
    Task<bool> UpdateTemplateAsync(NotificationTemplate template);
    Task<bool> DeleteTemplateAsync(string templateId);
    Task<NotificationHistory> GetNotificationHistoryAsync(DateTime from, DateTime to);
    Task<NotificationStats> GetNotificationStatsAsync(DateTime from, DateTime to);
    Task<bool> SendBatchNotificationsAsync(IEnumerable<TeamsNotification> notifications);
}

public record TeamsNotification(
    string ChannelId, string Title, string Message,
    string? Color, string? ImageUrl, Dictionary<string, string>? Facts,
    string? ActionUrl, string? ActionTitle);

public record AdaptiveCardNotification(
    string ChannelId, string CardJson, string? FallbackText);

public record TeamsAlert(
    string ChannelId, string AlertType, string Severity,
    string Title, string Description, string Source,
    DateTime Timestamp, Dictionary<string, string>? AdditionalInfo);

public record NotificationChannel(
    string ChannelId, string Name, string WebhookUrl,
    string TeamName, string ChannelName, bool IsEnabled,
    DateTime CreatedAt, DateTime? LastUsedAt);

public record ChannelRegistration(
    string Name, string WebhookUrl, string TeamName,
    string ChannelName, bool IsEnabled);

public record NotificationTemplate(
    string TemplateId, string Name, string Type,
    string TitleTemplate, string MessageTemplate,
    string? Color, Dictionary<string, string>? DefaultFacts);

public record NotificationHistory(
    DateTime FromDate, DateTime ToDate,
    int TotalNotifications, int SuccessfulNotifications,
    int FailedNotifications, IEnumerable<NotificationRecord> Records);

public record NotificationRecord(
    string NotificationId, string ChannelId, string Title,
    DateTime SentAt, bool Success, string? ErrorMessage);

public record NotificationStats(
    DateTime FromDate, DateTime ToDate,
    int TotalSent, int SuccessRate, int FailureRate,
    Dictionary<string, int> NotificationsByChannel,
    Dictionary<string, int> NotificationsByType);
