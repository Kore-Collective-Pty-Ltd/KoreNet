using Common.Fabric.Audit;
using Common.Fabric.Security;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace MessagingRail.Adapters.Module.Adapters;

/// <summary>
/// PASA (Payments Association of South Africa) v2 adapter for the National Payment System.
/// Supports dual-format (ISO 20022 + legacy MT) message ingestion, settlement confirmation
/// detection, UETR correlation, artifact extraction, and the v2 NPS surface: SAMOS
/// settlement windows, participant positions/limits, and per-PCH stream routing
/// (EFT, RTC, DebiCheck, card).
/// </summary>
public class PASAv2Adapter : MessagingRailAdapterBase
{
    public override string AdapterId => "PASA_NPS_V2";
    public override string RailName => "PASA NPS Universal Settlement v2";

    private readonly string _gatewayUrl;

    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    public PASAv2Adapter(
        ILogger<PASAv2Adapter> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
        : base(logger, auditTrail, lickSigner, httpClient)
    {
        _gatewayUrl = config["MessagingRails:PASA_V2:GatewayUrl"]
            ?? Environment.GetEnvironmentVariable("PASA_V2_GATEWAY_URL")
            ?? throw new InvalidOperationException("PASA_V2_GATEWAY_URL not configured");
    }

    protected override async Task<AdapterHealthResult> CheckHealthCoreAsync(CancellationToken ct)
    {
        var response = await _httpClient.GetAsync($"{_gatewayUrl}/api/v2/health", ct);
        return new AdapterHealthResult(
            response.IsSuccessStatusCode,
            AdapterId, RailName, DateTime.UtcNow,
            response.IsSuccessStatusCode ? null : $"HTTP {response.StatusCode}");
    }

    protected override async Task<MessageIngestionResult> IngestMessageCoreAsync(
        RailMessage message, CancellationToken ct)
    {
        var payload = JsonSerializer.Serialize(new
        {
            messageId = message.MessageId,
            messageType = message.MessageType,
            messageFormat = DetectMessageFormat(message),
            direction = message.Direction,
            uetr = message.Uetr,
            senderBic = message.SenderBic,
            receiverBic = message.ReceiverBic,
            amount = message.Amount,
            currency = message.Currency,
            valueDate = message.ValueDate,
            reference = message.Reference,
            pchStream = ResolvePchStream(message),
            rawContent = message.RawContent
        });

        var content = new StringContent(payload, System.Text.Encoding.UTF8, "application/json");
        var response = await _httpClient.PostAsync($"{_gatewayUrl}/api/v2/messages/ingest", content, ct);

        if (!response.IsSuccessStatusCode)
        {
            var errorBody = await response.Content.ReadAsStringAsync(ct);
            return new MessageIngestionResult(false, message.MessageId, null, null, "FAILED", errorBody);
        }

        var resultContent = await response.Content.ReadAsStringAsync(ct);
        var result = JsonSerializer.Deserialize<MessageIngestionResult>(resultContent, JsonOptions);
        return result ?? new MessageIngestionResult(true, message.MessageId, null, message.Uetr, "INGESTED");
    }

    protected override async Task<SettlementConfirmationResult> DetectSettlementConfirmationCoreAsync(
        string messageId, CancellationToken ct)
    {
        var response = await _httpClient.GetAsync(
            $"{_gatewayUrl}/api/v2/messages/{Uri.EscapeDataString(messageId)}/settlement", ct);

        if (!response.IsSuccessStatusCode)
            return new SettlementConfirmationResult(false, messageId, null, null, null, null, null, $"HTTP {response.StatusCode}");

        var content = await response.Content.ReadAsStringAsync(ct);
        var result = JsonSerializer.Deserialize<SettlementConfirmationResult>(content, JsonOptions);
        return result ?? new SettlementConfirmationResult(false, messageId, null, null, null, null, null, "Parse failure");
    }

    protected override async Task<UetrCorrelationResult> CorrelateByUetrCoreAsync(
        string uetr, CancellationToken ct)
    {
        using var response = await _httpClient.GetAsync(
            $"{_gatewayUrl}/api/v2/correlation/uetr/{Uri.EscapeDataString(uetr)}?includeAllFormats=true", ct);

        response.EnsureSuccessStatusCode();

        var content = await response.Content.ReadAsStringAsync(ct);
        var result = JsonSerializer.Deserialize<UetrCorrelationResult>(content, JsonOptions);
        if (result is null || result.Messages is null || result.Uetr != uetr || result.Found != (result.Messages.Count > 0))
            throw new JsonException("Invalid PASA v2 correlation response");
        return result;
    }

    protected override async Task<RailArtifactResult> ExtractArtifactsCoreAsync(
        string messageId, CancellationToken ct)
    {
        var response = await _httpClient.GetAsync(
            $"{_gatewayUrl}/api/v2/messages/{Uri.EscapeDataString(messageId)}/artifacts", ct);

        if (!response.IsSuccessStatusCode)
            return new RailArtifactResult(false, messageId, new List<RailArtifact>(), $"HTTP {response.StatusCode}");

        var content = await response.Content.ReadAsStringAsync(ct);
        var artifacts = JsonSerializer.Deserialize<List<RailArtifact>>(content, JsonOptions) ?? new List<RailArtifact>();
        return new RailArtifactResult(true, messageId, artifacts);
    }

    protected override async Task<List<RailMessage>> QueryMessagesCoreAsync(
        RailMessageQuery query, CancellationToken ct)
    {
        var queryParams = "?";
        if (!string.IsNullOrEmpty(query.MessageType)) queryParams += $"messageType={Uri.EscapeDataString(query.MessageType)}&";
        if (!string.IsNullOrEmpty(query.Uetr)) queryParams += $"uetr={Uri.EscapeDataString(query.Uetr)}&";
        if (!string.IsNullOrEmpty(query.Reference)) queryParams += $"reference={Uri.EscapeDataString(query.Reference)}&";
        if (!string.IsNullOrEmpty(query.SenderBic)) queryParams += $"senderBic={Uri.EscapeDataString(query.SenderBic)}&";
        if (!string.IsNullOrEmpty(query.ReceiverBic)) queryParams += $"receiverBic={Uri.EscapeDataString(query.ReceiverBic)}&";
        if (query.FromDate.HasValue) queryParams += $"fromDate={query.FromDate:yyyy-MM-dd}&";
        if (query.ToDate.HasValue) queryParams += $"toDate={query.ToDate:yyyy-MM-dd}&";
        queryParams += $"maxResults={query.MaxResults}";

        using var response = await _httpClient.GetAsync($"{_gatewayUrl}/api/v2/messages{queryParams}", ct);
        response.EnsureSuccessStatusCode();

        var content = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<List<RailMessage>>(content, JsonOptions)
            ?? throw new JsonException("Missing PASA v2 message list");
    }

    // ---- NPS v2 surface: settlement windows, positions/limits, PCH streams ----

    /// <summary>
    /// Queries SAMOS settlement windows for a settlement date (defaults to today).
    /// </summary>
    public async Task<List<NpsSettlementWindow>> GetSettlementWindowsAsync(DateTime? settlementDate = null, CancellationToken ct = default)
    {
        var date = settlementDate ?? DateTime.UtcNow.Date;
        await _auditTrail.LogAsync("NpsSettlementWindowQuery", new { AdapterId, SettlementDate = date });

        using var response = await _httpClient.GetAsync(
            $"{_gatewayUrl}/api/v2/nps/settlement-windows?date={date:yyyy-MM-dd}", ct);
        response.EnsureSuccessStatusCode();

        var content = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<List<NpsSettlementWindow>>(content, JsonOptions) ?? new List<NpsSettlementWindow>();
    }

    /// <summary>
    /// Reads the current settlement position and limits for an NPS participant.
    /// </summary>
    public async Task<NpsParticipantPosition?> GetParticipantPositionAsync(string participantBic, CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("NpsParticipantPositionQuery", new { AdapterId, ParticipantBic = participantBic });

        var response = await _httpClient.GetAsync(
            $"{_gatewayUrl}/api/v2/nps/positions/{Uri.EscapeDataString(participantBic)}", ct);
        if (!response.IsSuccessStatusCode)
            return null;

        var content = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<NpsParticipantPosition>(content, JsonOptions);
    }

    /// <summary>
    /// Lists the PCH streams (EFT, RTC, DebiCheck, card) with their current processing state.
    /// </summary>
    public async Task<List<NpsPchStreamStatus>> GetPchStreamsAsync(CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("NpsPchStreamQuery", new { AdapterId });

        using var response = await _httpClient.GetAsync($"{_gatewayUrl}/api/v2/nps/pch-streams", ct);
        response.EnsureSuccessStatusCode();

        var content = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<List<NpsPchStreamStatus>>(content, JsonOptions) ?? new List<NpsPchStreamStatus>();
    }

    /// <summary>
    /// Queries messages routed through a specific PCH stream.
    /// </summary>
    public async Task<List<RailMessage>> QueryMessagesByPchStreamAsync(
        string pchStream, DateTime? fromDate = null, DateTime? toDate = null, int maxResults = 1000, CancellationToken ct = default)
    {
        var queryParams = $"?pchStream={Uri.EscapeDataString(pchStream)}";
        if (fromDate.HasValue) queryParams += $"&fromDate={fromDate:yyyy-MM-dd}";
        if (toDate.HasValue) queryParams += $"&toDate={toDate:yyyy-MM-dd}";
        queryParams += $"&maxResults={maxResults}";

        using var response = await _httpClient.GetAsync($"{_gatewayUrl}/api/v2/messages{queryParams}", ct);
        response.EnsureSuccessStatusCode();

        var content = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<List<RailMessage>>(content, JsonOptions)
            ?? throw new JsonException("Missing PASA v2 PCH stream message list");
    }

    private static string DetectMessageFormat(RailMessage message)
    {
        if (message.Metadata is not null
            && message.Metadata.TryGetValue("messageFormat", out var format)
            && format is string formatString
            && !string.IsNullOrWhiteSpace(formatString))
        {
            return formatString;
        }

        // ISO 20022 payloads are XML documents whose root carries a pacs./pain./camt. namespace;
        // legacy MT payloads are block-structured text starting with the basic header block.
        var content = message.RawContent?.TrimStart() ?? string.Empty;
        if (content.StartsWith("{1:") || content.StartsWith("{1"))
            return "MT";
        if (content.StartsWith("<") && (content.Contains("pacs.") || content.Contains("pain.") || content.Contains("camt.")))
            return "ISO20022";
        if (!string.IsNullOrEmpty(message.MessageType)
            && (message.MessageType.StartsWith("pacs.") || message.MessageType.StartsWith("pain.") || message.MessageType.StartsWith("camt.")))
            return "ISO20022";
        return "UNKNOWN";
    }

    private static string? ResolvePchStream(RailMessage message)
    {
        if (message.Metadata is not null
            && message.Metadata.TryGetValue("pchStream", out var stream)
            && stream is string streamString
            && !string.IsNullOrWhiteSpace(streamString))
        {
            return streamString;
        }
        return null;
    }
}

/// <summary>
/// A SAMOS settlement window in the NPS — the period during which a PCH stream's
/// obligations are settled across participant accounts at the central bank.
/// </summary>
public record NpsSettlementWindow(
    string WindowId,
    string? PchStream,
    DateTime SettlementDate,
    DateTime OpensAt,
    DateTime ClosesAt,
    string State,
    int? PendingObligations,
    Dictionary<string, object>? Metadata = null);

/// <summary>
/// A participant's settlement position and limits in the NPS.
/// </summary>
public record NpsParticipantPosition(
    string ParticipantBic,
    decimal? NetPosition,
    string? Currency,
    decimal? SettlementLimit,
    decimal? AvailableLiquidity,
    DateTime AsAt,
    Dictionary<string, object>? Metadata = null);

/// <summary>
/// Processing state of a payment clearing house (PCH) stream.
/// </summary>
public record NpsPchStreamStatus(
    string PchStream,
    string State,
    int? MessagesInFlight,
    DateTime? LastMessageAt,
    Dictionary<string, object>? Metadata = null);
