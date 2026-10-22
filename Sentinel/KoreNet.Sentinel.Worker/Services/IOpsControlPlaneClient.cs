using Grpc.Net.Client;
using KoreNet.Common.Security;
using Microsoft.Extensions.Options;
using Fabric.Data.Protos.Ops;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Interface for the Ops Control Plane gRPC client.
/// </summary>
public interface IOpsControlPlaneClient
{
    Task<TxnStateResponse> GetTxnStateAsync(string koreId);
    Task<TransitionStateResponse> TransitionStateAsync(string koreId, string newState, string triggerEventId, string reason);
    Task<IngestEventResponse> RecordEventAsync(string eventId, string eventType, string koreId, string correlationId, string payload);
    Task<SlaDeadlinesResponse> ComputeSlaDeadlinesAsync(string bankCode, DateTime stateEnteredAt);
    Task<BankProfileResponse> GetBankProfileAsync(string bankCode);
    Task<NotificationResponse> QueueNotificationAsync(string koreId, string notificationType, string channel, string template, Dictionary<string, string> metadata);
    Task<ApprovalRequestResponse> CreateApprovalRequestAsync(string koreId, string approvalType, string requestedBy, string reason);
    Task<EscalationResponse> RecordEscalationAsync(string koreId, int level, string reason, string triggeredBy);
    Task<SlaBreachListResponse> GetPendingSlaBreachesAsync(int limit);
    Task<NotificationListResponse> GetPendingNotificationsAsync(int limit);
    Task<StatusResponse> MarkNotificationSentAsync(Guid notificationId);
    Task<CheckEventDedupeResponse> CheckEventDedupeAsync(string eventId, string eventType, string koreId, string correlationId);
}

/// <summary>
/// Implementation of the Ops Control Plane gRPC client.
/// </summary>
public class OpsControlPlaneClient : IOpsControlPlaneClient, IDisposable
{
    private readonly GrpcChannel _channel;
    private readonly OpsControlPlaneService.OpsControlPlaneServiceClient _client;
    private readonly ILogger<OpsControlPlaneClient> _logger;
    private readonly FabricGrpcOptions _options;

    public OpsControlPlaneClient(
        IOptions<FabricGrpcOptions> options,
        ILogger<OpsControlPlaneClient> logger,
        IConfiguration configuration)
    {
        _options = options.Value;
        _logger = logger;

        // The Fabric host requires a KoreNet JWT on every call. The handler sits under the
        // channel, so the token rides as the HTTP/2 authorization header and a missing
        // signing secret fails the call rather than sending it unauthenticated.
        var tokenIssuer = new ServiceTokenIssuer(
            configuration,
            "korenet-sentinel-worker",
            new[] { FabricServiceRoles.OpsControlPlane });

        var channelOptions = new GrpcChannelOptions
        {
            HttpHandler = new ServiceTokenHandler(tokenIssuer, new SocketsHttpHandler
            {
                PooledConnectionIdleTimeout = Timeout.InfiniteTimeSpan,
                KeepAlivePingDelay = TimeSpan.FromSeconds(60),
                KeepAlivePingTimeout = TimeSpan.FromSeconds(30),
                EnableMultipleHttp2Connections = true
            })
        };

        _channel = GrpcChannel.ForAddress(_options.Endpoint, channelOptions);
        _client = new OpsControlPlaneService.OpsControlPlaneServiceClient(_channel);

        _logger.LogInformation("OpsControlPlaneClient initialized with endpoint {Endpoint}", _options.Endpoint);
    }

    public async Task<TxnStateResponse> GetTxnStateAsync(string koreId)
    {
        var request = new GetTxnStateByKoreIdRequest { KoreId = koreId };
        return await _client.GetTxnStateByKoreIdAsync(request, deadline: GetDeadline());
    }

    public async Task<TransitionStateResponse> TransitionStateAsync(string koreId, string newState, string triggerEventId, string reason)
    {
        var request = new TransitionStateRequest
        {
            KoreId = koreId,
            TargetState = newState,
            TriggerEventId = triggerEventId,
            TriggeredBySystem = "Sentinel",
            TriggeredByComponent = "SentinelWorker"
        };
        return await _client.TransitionStateAsync(request, deadline: GetDeadline());
    }

    public async Task<IngestEventResponse> RecordEventAsync(string eventId, string eventType, string koreId, string correlationId, string payload)
    {
        var request = new IngestEventRequest
        {
            EventId = eventId,
            EventType = eventType,
            KoreId = koreId,
            CorrelationId = correlationId,
            PayloadJson = payload,
            TimestampUtc = DateTime.UtcNow.ToString("o"),
            SourceSystem = "Sentinel",
            SourceComponent = "SentinelWorker"
        };
        return await _client.IngestEventAsync(request, deadline: GetDeadline());
    }

    public async Task<SlaDeadlinesResponse> ComputeSlaDeadlinesAsync(string bankCode, DateTime stateEnteredAt)
    {
        var request = new ComputeSlaDeadlinesRequest
        {
            BankCode = bankCode,
            StateEnteredAt = stateEnteredAt.ToString("o")
        };
        return await _client.ComputeSlaDeadlinesAsync(request, deadline: GetDeadline());
    }

    public async Task<BankProfileResponse> GetBankProfileAsync(string bankCode)
    {
        var request = new GetBankProfileRequest { BankCode = bankCode };
        return await _client.GetBankProfileAsync(request, deadline: GetDeadline());
    }

    public async Task<NotificationResponse> QueueNotificationAsync(string koreId, string notificationType, string channel, string template, Dictionary<string, string> metadata)
    {
        var request = new QueueNotificationRequest
        {
            KoreId = koreId,
            NotificationType = notificationType,
            Channel = channel,
            TemplateId = template,
            TemplateDataJson = System.Text.Json.JsonSerializer.Serialize(metadata)
        };
        return await _client.QueueNotificationAsync(request, deadline: GetDeadline());
    }

    public async Task<ApprovalRequestResponse> CreateApprovalRequestAsync(string koreId, string approvalType, string requestedBy, string reason)
    {
        var request = new CreateApprovalRequestRequest
        {
            KoreId = koreId,
            ApprovalType = approvalType,
            RequestedByUserName = requestedBy,
            ApprovalReason = reason
        };
        return await _client.CreateApprovalRequestAsync(request, deadline: GetDeadline());
    }

    public async Task<EscalationResponse> RecordEscalationAsync(string koreId, int level, string reason, string triggeredBy)
    {
        var request = new CreateEscalationRequest
        {
            KoreId = koreId,
            NewLevel = level,
            EscalationReason = reason,
            EscalatedBySystem = triggeredBy
        };
        return await _client.CreateEscalationAsync(request, deadline: GetDeadline());
    }

    public async Task<SlaBreachListResponse> GetPendingSlaBreachesAsync(int limit)
    {
        var request = new ListSlaBreachesRequest { Limit = limit };
        return await _client.ListSlaBreachesAsync(request, deadline: GetDeadline());
    }

    public async Task<NotificationListResponse> GetPendingNotificationsAsync(int limit)
    {
        var request = new ListPendingNotificationsRequest { Limit = limit };
        return await _client.ListPendingNotificationsAsync(request, deadline: GetDeadline());
    }

    public async Task<StatusResponse> MarkNotificationSentAsync(Guid notificationId)
    {
        var request = new MarkNotificationSentRequest { NotificationId = notificationId.ToString() };
        return await _client.MarkNotificationSentAsync(request, deadline: GetDeadline());
    }

    public async Task<CheckEventDedupeResponse> CheckEventDedupeAsync(string eventId, string eventType, string koreId, string correlationId)
    {
        var request = new CheckEventDedupeRequest
        {
            EventId = eventId,
            EventType = eventType,
            KoreId = koreId,
            CorrelationId = correlationId
        };
        return await _client.CheckEventDedupeAsync(request, deadline: GetDeadline());
    }

    private DateTime GetDeadline() => DateTime.UtcNow.AddSeconds(_options.TimeoutSeconds);

    public void Dispose()
    {
        _channel?.Dispose();
    }
}
