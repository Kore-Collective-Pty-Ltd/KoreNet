namespace EscrowWebhook.Module.Services;

public interface IEscrowWebhookService
{
    Task<CreateSubscriptionResultDto> CreateSubscriptionAsync(CreateSubscriptionRequestDto request, CancellationToken ct = default);
    Task<UpdateSubscriptionResultDto> UpdateSubscriptionAsync(UpdateSubscriptionRequestDto request, CancellationToken ct = default);
    Task<DeleteSubscriptionResultDto> DeleteSubscriptionAsync(string subscriptionId, string correlationId, CancellationToken ct = default);
    Task<SubscriptionDto> GetSubscriptionAsync(string subscriptionId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<SubscriptionDto>> ListSubscriptionsAsync(string? eventType = null, string? correlationId = null, CancellationToken ct = default);
    Task<DeliverWebhookResultDto> DeliverWebhookAsync(DeliverWebhookRequestDto request, CancellationToken ct = default);
    Task<RetryDeliveryResultDto> RetryDeliveryAsync(string deliveryId, string correlationId, CancellationToken ct = default);
    Task<DeliveryStatusDto> GetDeliveryStatusAsync(string deliveryId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<DeliveryStatusDto>> GetDeliveryHistoryAsync(string subscriptionId, DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
    Task<VerifySignatureResultDto> VerifySignatureAsync(VerifySignatureRequestDto request, CancellationToken ct = default);
    Task<RotateSecretResultDto> RotateWebhookSecretAsync(string subscriptionId, string operatorId, string correlationId, CancellationToken ct = default);
    Task<WebhookPayloadDto> GetPayloadAsync(string deliveryId, string correlationId, CancellationToken ct = default);
    Task<WebhookMetricsDto> GetMetricsAsync(string? subscriptionId, DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
}

public record CreateSubscriptionRequestDto(string EventType, string Endpoint, string? Secret, IReadOnlyList<string>? FilterFields, int MaxRetries, TimeSpan RetryBackoff, string CreatedBy, string CorrelationId);
public record CreateSubscriptionResultDto(bool Success, string SubscriptionId, string EventType, string Endpoint, DateTime CreatedAt, string? ErrorMessage);
public record UpdateSubscriptionRequestDto(string SubscriptionId, string? Endpoint, bool? IsActive, int? MaxRetries, string OperatorId, string CorrelationId);
public record UpdateSubscriptionResultDto(bool Success, string SubscriptionId, DateTime UpdatedAt, string? ErrorMessage);
public record DeleteSubscriptionResultDto(bool Success, string SubscriptionId, DateTime DeletedAt, string? ErrorMessage);
public record SubscriptionDto(string SubscriptionId, string EventType, string Endpoint, bool IsActive, int MaxRetries, int DeliveryCount, int FailureCount, DateTime CreatedAt, DateTime? LastDeliveredAt);
public record DeliverWebhookRequestDto(string SubscriptionId, string EventType, IDictionary<string, object> Payload, string? IdempotencyKey, string CorrelationId);
public record DeliverWebhookResultDto(bool Success, string DeliveryId, string Status, int AttemptCount, DateTime DeliveredAt, int? HttpStatusCode, string? ErrorMessage);
public record RetryDeliveryResultDto(bool Success, string DeliveryId, int AttemptCount, string Status, DateTime RetryAt, string? ErrorMessage);
public record DeliveryStatusDto(string DeliveryId, string SubscriptionId, string EventType, string Status, int AttemptCount, int MaxRetries, DateTime FirstAttemptAt, DateTime? LastAttemptAt, DateTime? NextRetryAt, int? LastHttpStatus);
public record VerifySignatureRequestDto(string SubscriptionId, string Payload, string Signature, string Timestamp, string CorrelationId);
public record VerifySignatureResultDto(bool IsValid, string SubscriptionId, string? FailureReason);
public record RotateSecretResultDto(bool Success, string SubscriptionId, string NewSecretHint, DateTime RotatedAt, string? ErrorMessage);
public record WebhookPayloadDto(string DeliveryId, string EventType, IDictionary<string, object> Payload, DateTime EventTime, string Signature);
public record WebhookMetricsDto(string? SubscriptionId, int TotalDeliveries, int SuccessfulDeliveries, int FailedDeliveries, decimal SuccessRatePct, decimal AvgDeliveryMs, int RetryCount, DateTime From, DateTime To);
