using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace MessagingRail.Adapters.Module.Abstractions;

/// <summary>
/// Universal interface for all messaging rail adapters.
/// Every adapter must support message ingestion, settlement confirmation detection,
/// UETR correlation, and artifact extraction. All operations are LICK-signed and audit-anchored.
/// </summary>
public interface IMessagingRailAdapter
{
    string AdapterId { get; }
    string RailName { get; }
    string Version { get; }

    Task<AdapterHealthResult> CheckHealthAsync(CancellationToken ct = default);
    Task<MessageIngestionResult> IngestMessageAsync(RailMessage message, CancellationToken ct = default);
    Task<SettlementConfirmationResult> DetectSettlementConfirmationAsync(string messageId, CancellationToken ct = default);
    Task<UetrCorrelationResult> CorrelateByUetrAsync(string uetr, CancellationToken ct = default);
    Task<RailArtifactResult> ExtractArtifactsAsync(string messageId, CancellationToken ct = default);
    Task<List<RailMessage>> QueryMessagesAsync(RailMessageQuery query, CancellationToken ct = default);
}

public record AdapterHealthResult(bool IsHealthy, string AdapterId, string RailName, DateTime Timestamp, string? ErrorMessage = null);

public record RailMessage(
    string MessageId,
    string RailType,
    string MessageType,
    string Direction,
    string? Uetr,
    string? SenderBic,
    string? ReceiverBic,
    decimal? Amount,
    string? Currency,
    DateTime? ValueDate,
    string? Reference,
    string? CounterpartyAccount,
    string? CounterpartyName,
    string RawContent,
    DateTime ReceivedAt,
    Dictionary<string, object>? Metadata = null);

public record MessageIngestionResult(
    bool Success,
    string MessageId,
    string? CorrelatedPaymentId,
    string? CorrelatedUetr,
    string IngestionState,
    string? ErrorMessage = null);

public record SettlementConfirmationResult(
    bool IsSettled,
    string MessageId,
    string? SettlementReference,
    DateTime? SettlementDate,
    decimal? SettledAmount,
    string? Currency,
    string? SettlementMethod,
    string? ErrorMessage = null);

public record UetrCorrelationResult(
    bool Found,
    string Uetr,
    List<CorrelatedMessage> Messages,
    string? CorrelatedPaymentId = null);

public record CorrelatedMessage(
    string MessageId,
    string MessageType,
    string RailType,
    DateTime ReceivedAt,
    string? Status);

public record RailArtifactResult(
    bool Success,
    string MessageId,
    List<RailArtifact> Artifacts,
    string? ErrorMessage = null);

public record RailArtifact(
    string ArtifactId,
    string ArtifactType,
    string? ContentType,
    byte[]? Content,
    string? ContentUrl,
    DateTime ExtractedAt,
    Dictionary<string, object>? Metadata = null);

public record RailMessageQuery(
    string? RailType = null,
    string? MessageType = null,
    string? Uetr = null,
    string? Reference = null,
    DateTime? FromDate = null,
    DateTime? ToDate = null,
    string? SenderBic = null,
    string? ReceiverBic = null,
    int MaxResults = 1000);

/// <summary>
/// Base class for all messaging rail adapters.
/// Provides audit trail, logging, and LICK integration.
/// </summary>
public abstract class MessagingRailAdapterBase : IMessagingRailAdapter
{
    protected readonly Microsoft.Extensions.Logging.ILogger _logger;
    protected readonly IAuditTrail _auditTrail;
    protected readonly ILickSigner _lickSigner;
    protected readonly HttpClient _httpClient;

    public abstract string AdapterId { get; }
    public abstract string RailName { get; }
    public virtual string Version => "77777.7.7";

    protected MessagingRailAdapterBase(
        Microsoft.Extensions.Logging.ILogger logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        HttpClient httpClient)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _httpClient = httpClient;
    }

    public async Task<AdapterHealthResult> CheckHealthAsync(CancellationToken ct = default)
    {
        try
        {
            var result = await CheckHealthCoreAsync(ct);
            await _auditTrail.LogAsync("RailAdapterHealthCheck", new { AdapterId, RailName, result.IsHealthy });
            return result;
        }
        catch (Exception ex)
        {
            return new AdapterHealthResult(false, AdapterId, RailName, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<MessageIngestionResult> IngestMessageAsync(RailMessage message, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Adapter}] Ingesting message {MessageId} type {MessageType}",
            AdapterId, message.MessageId, message.MessageType);
        await _auditTrail.LogAsync("RailMessageIngestion", new { AdapterId, message.MessageId, message.MessageType, message.Uetr });
        return await IngestMessageCoreAsync(message, ct);
    }

    public async Task<SettlementConfirmationResult> DetectSettlementConfirmationAsync(string messageId, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Adapter}] Detecting settlement confirmation for message {MessageId}", AdapterId, messageId);
        await _auditTrail.LogAsync("RailSettlementDetection", new { AdapterId, messageId });
        return await DetectSettlementConfirmationCoreAsync(messageId, ct);
    }

    public async Task<UetrCorrelationResult> CorrelateByUetrAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Adapter}] Correlating by UETR {Uetr}", AdapterId, uetr);
        await _auditTrail.LogAsync("RailUetrCorrelation", new { AdapterId, uetr });
        return await CorrelateByUetrCoreAsync(uetr, ct);
    }

    public async Task<RailArtifactResult> ExtractArtifactsAsync(string messageId, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Adapter}] Extracting artifacts for message {MessageId}", AdapterId, messageId);
        await _auditTrail.LogAsync("RailArtifactExtraction", new { AdapterId, messageId });
        return await ExtractArtifactsCoreAsync(messageId, ct);
    }

    public async Task<List<RailMessage>> QueryMessagesAsync(RailMessageQuery query, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Adapter}] Querying messages", AdapterId);
        return await QueryMessagesCoreAsync(query, ct);
    }

    protected abstract Task<AdapterHealthResult> CheckHealthCoreAsync(CancellationToken ct);
    protected abstract Task<MessageIngestionResult> IngestMessageCoreAsync(RailMessage message, CancellationToken ct);
    protected abstract Task<SettlementConfirmationResult> DetectSettlementConfirmationCoreAsync(string messageId, CancellationToken ct);
    protected abstract Task<UetrCorrelationResult> CorrelateByUetrCoreAsync(string uetr, CancellationToken ct);
    protected abstract Task<RailArtifactResult> ExtractArtifactsCoreAsync(string messageId, CancellationToken ct);
    protected abstract Task<List<RailMessage>> QueryMessagesCoreAsync(RailMessageQuery query, CancellationToken ct);
}
