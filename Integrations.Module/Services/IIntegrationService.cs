namespace Integrations.Module.Services;

public interface IIntegrationService
{
    Task<IEnumerable<IntegrationConfig>> GetAllIntegrationsAsync();
    Task<IntegrationConfig> GetIntegrationAsync(string integrationId);
    Task<bool> CreateIntegrationAsync(IntegrationCreateRequest request);
    Task<bool> UpdateIntegrationAsync(string integrationId, IntegrationUpdateRequest request);
    Task<bool> DeleteIntegrationAsync(string integrationId);
    Task<bool> TestConnectionAsync(string integrationId);
    Task<IntegrationStatus> GetIntegrationStatusAsync(string integrationId);
    Task<bool> EnableIntegrationAsync(string integrationId);
    Task<bool> DisableIntegrationAsync(string integrationId);
    Task<SyncResult> SyncIntegrationAsync(string integrationId);
    Task<IEnumerable<IntegrationLog>> GetIntegrationLogsAsync(string integrationId, DateTime from, DateTime to);
    Task<WebhookConfig> GetWebhookConfigAsync(string integrationId);
    Task<bool> UpdateWebhookConfigAsync(string integrationId, WebhookConfig config);
    Task<IEnumerable<IntegrationEvent>> GetPendingEventsAsync(string integrationId);
    Task<bool> RetryFailedEventsAsync(string integrationId);
}

public record IntegrationConfig(
    string IntegrationId, string Name, string Type,
    string Provider, string Endpoint, bool IsEnabled,
    Dictionary<string, string> Settings, DateTime CreatedAt,
    DateTime? LastSyncAt, string Status);

public record IntegrationCreateRequest(
    string Name, string Type, string Provider,
    string Endpoint, Dictionary<string, string> Settings,
    Dictionary<string, string>? Credentials);

public record IntegrationUpdateRequest(
    string? Name, string? Endpoint,
    Dictionary<string, string>? Settings,
    Dictionary<string, string>? Credentials);

public record IntegrationStatus(
    string IntegrationId, string Status, bool IsConnected,
    DateTime LastCheck, int PendingEvents, int FailedEvents,
    string? LastError, Dictionary<string, object> Metrics);

public record SyncResult(
    string IntegrationId, bool Success, int ItemsSynced,
    int ItemsFailed, TimeSpan Duration, string? ErrorMessage);

public record IntegrationLog(
    DateTime Timestamp, string Level, string IntegrationId,
    string Action, string Message, string? RequestId,
    int? StatusCode, TimeSpan? Duration);

public record WebhookConfig(
    string IntegrationId, string WebhookUrl, string Secret,
    string[] Events, bool IsEnabled, int RetryCount,
    TimeSpan RetryDelay);

public record IntegrationEvent(
    string EventId, string IntegrationId, string EventType,
    object Payload, DateTime CreatedAt, int RetryCount,
    string Status, string? LastError);
