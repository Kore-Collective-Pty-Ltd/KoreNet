namespace AzureEventGrid.Integration.Module.Services;

public interface IAzureEventGridIntegrationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Event Publishing
    Task<PublishResult> PublishEventAsync(PublishEventRequest request);
    Task<PublishResult> PublishEventsAsync(IEnumerable<PublishEventRequest> events);
    Task<PublishResult> PublishCloudEventAsync(CloudEventRequest request);
    Task<PublishResult> PublishCloudEventsAsync(IEnumerable<CloudEventRequest> events);
    
    // Topic Management
    Task<TopicResult> CreateTopicAsync(CreateTopicRequest request);
    Task<TopicInfo> GetTopicAsync(string topicName);
    Task<IEnumerable<TopicInfo>> ListTopicsAsync(string? resourceGroup = null);
    Task<bool> DeleteTopicAsync(string topicName);
    Task<TopicKeys> GetTopicKeysAsync(string topicName);
    Task<TopicKeys> RegenerateTopicKeyAsync(string topicName, string keyName);
    
    // Domain Management
    Task<DomainResult> CreateDomainAsync(CreateDomainRequest request);
    Task<DomainInfo> GetDomainAsync(string domainName);
    Task<IEnumerable<DomainInfo>> ListDomainsAsync(string? resourceGroup = null);
    Task<bool> DeleteDomainAsync(string domainName);
    Task<DomainKeys> GetDomainKeysAsync(string domainName);
    
    // Subscription Management
    Task<SubscriptionResult> CreateSubscriptionAsync(CreateSubscriptionRequest request);
    Task<SubscriptionInfo> GetSubscriptionAsync(string topicName, string subscriptionName);
    Task<IEnumerable<SubscriptionInfo>> ListSubscriptionsAsync(string topicName);
    Task<bool> UpdateSubscriptionAsync(string topicName, string subscriptionName, SubscriptionUpdate update);
    Task<bool> DeleteSubscriptionAsync(string topicName, string subscriptionName);
    
    // Event Delivery
    Task<DeliveryStatus> GetDeliveryStatusAsync(string topicName, string subscriptionName);
    Task<IEnumerable<FailedEvent>> GetFailedEventsAsync(string topicName, string subscriptionName, int limit = 100);
    Task<bool> RedeliverEventAsync(string topicName, string subscriptionName, string eventId);
    Task<bool> DeadLetterEventAsync(string topicName, string subscriptionName, string eventId, string reason);
    
    // Schema Registry
    Task<SchemaResult> RegisterSchemaAsync(RegisterSchemaRequest request);
    Task<SchemaInfo> GetSchemaAsync(string schemaId);
    Task<IEnumerable<SchemaInfo>> ListSchemasAsync(string? schemaGroup = null);
    Task<bool> ValidateEventAgainstSchemaAsync(string schemaId, object eventData);
    
    // Metrics & Monitoring
    Task<EventGridMetrics> GetMetricsAsync(MetricsRequest request);
    Task<IEnumerable<EventGridAlert>> GetAlertsAsync(AlertQueryRequest query);
    Task<bool> AcknowledgeAlertAsync(string alertId);
}

// Event Publishing Types
public record PublishEventRequest(string TopicName, string EventType, string Subject, object Data, string? DataVersion = "1.0", string? Id = null, DateTime? EventTime = null);
public record CloudEventRequest(string TopicName, string Type, string Source, object Data, string? Subject = null, string? Id = null, DateTime? Time = null, string? DataContentType = "application/json");
public record PublishResult(bool Success, string? EventId, string? ErrorMessage);

// Topic Types
public record CreateTopicRequest(string TopicName, string ResourceGroup, string Location, string InputSchema = "EventGridSchema", Dictionary<string, string>? Tags = null);
public record TopicResult(bool Success, string? TopicId, string? Endpoint, string? ErrorMessage);
public record TopicInfo(string TopicId, string TopicName, string Endpoint, string InputSchema, string ProvisioningState, DateTime CreatedAt, Dictionary<string, string> Tags);
public record TopicKeys(string Key1, string Key2);

// Domain Types
public record CreateDomainRequest(string DomainName, string ResourceGroup, string Location, string InputSchema = "EventGridSchema", Dictionary<string, string>? Tags = null);
public record DomainResult(bool Success, string? DomainId, string? Endpoint, string? ErrorMessage);
public record DomainInfo(string DomainId, string DomainName, string Endpoint, string InputSchema, string ProvisioningState, int TopicCount, DateTime CreatedAt);
public record DomainKeys(string Key1, string Key2);

// Subscription Types
public record CreateSubscriptionRequest(string TopicName, string SubscriptionName, string EndpointType, string Endpoint, EventFilter? Filter = null, RetryPolicy? RetryPolicy = null, DeadLetterDestination? DeadLetterDestination = null);
public record SubscriptionResult(bool Success, string? SubscriptionId, string? ErrorMessage);
public record SubscriptionInfo(string SubscriptionId, string SubscriptionName, string TopicName, string EndpointType, string Endpoint, string ProvisioningState, EventFilter? Filter, DateTime CreatedAt);
public record SubscriptionUpdate(string? Endpoint = null, EventFilter? Filter = null, RetryPolicy? RetryPolicy = null);
public record EventFilter(IEnumerable<string>? IncludedEventTypes = null, string? SubjectBeginsWith = null, string? SubjectEndsWith = null, bool? IsSubjectCaseSensitive = null, IEnumerable<AdvancedFilter>? AdvancedFilters = null);
public record AdvancedFilter(string Key, string OperatorType, object Value);
public record RetryPolicy(int MaxDeliveryAttempts = 30, int EventTimeToLiveInMinutes = 1440);
public record DeadLetterDestination(string StorageAccountId, string BlobContainerName);

// Delivery Types
public record DeliveryStatus(string TopicName, string SubscriptionName, long DeliveredCount, long FailedCount, long PendingCount, DateTime LastDeliveryAt, double SuccessRate);
public record FailedEvent(string EventId, string EventType, string Subject, string FailureReason, int DeliveryAttempts, DateTime LastAttemptAt, object EventData);

// Schema Types
public record RegisterSchemaRequest(string SchemaGroup, string SchemaName, string SchemaType, string SchemaContent, string? Description = null);
public record SchemaResult(bool Success, string? SchemaId, string? ErrorMessage);
public record SchemaInfo(string SchemaId, string SchemaName, string SchemaGroup, string SchemaType, string Version, DateTime CreatedAt);

// Metrics Types
public record MetricsRequest(string? TopicName = null, string? SubscriptionName = null, DateTime? From = null, DateTime? To = null, string Granularity = "PT1H");
public record EventGridMetrics(long PublishedEvents, long DeliveredEvents, long FailedEvents, long DroppedEvents, double AvgDeliveryLatencyMs, DateTime From, DateTime To);
public record AlertQueryRequest(string? TopicName = null, string? Severity = null, bool? Acknowledged = null, int Limit = 50);
public record EventGridAlert(string AlertId, string TopicName, string AlertType, string Severity, string Message, DateTime CreatedAt, bool IsAcknowledged);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveTopics, int ActiveSubscriptions);
