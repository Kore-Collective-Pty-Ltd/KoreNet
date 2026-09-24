using Common.Fabric.Audit;
using Common.Fabric.Security;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace MessagingRail.Adapters.Module.Adapters;

/// <summary>
/// PayShap (South African low-value real-time clearing, BankservAfrica RPP) adapter.
/// Supports proxy-resolved instant payments, settlement confirmation detection,
/// UETR correlation, and artifact extraction for PayShap.
/// </summary>
public class PayShapAdapter : MessagingRailAdapterBase
{
    public override string AdapterId => "PAYSHAP";
    public override string RailName => "PayShap Instant Payments";

    private readonly string? _gatewayUrl;

    public PayShapAdapter(
        ILogger<PayShapAdapter> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
        : base(logger, auditTrail, lickSigner, httpClient)
    {
        _gatewayUrl = config["MessagingRails:PayShap:GatewayUrl"]
            ?? Environment.GetEnvironmentVariable("PAYSHAP_GATEWAY_URL");

        if (string.IsNullOrEmpty(_gatewayUrl))
        {
            _logger.LogWarning("PAYSHAP_GATEWAY_URL not configured — PayShapAdapter will report unhealthy until configured");
        }
    }

    protected override async Task<AdapterHealthResult> CheckHealthCoreAsync(CancellationToken ct)
    {
        if (string.IsNullOrEmpty(_gatewayUrl))
            return new AdapterHealthResult(false, AdapterId, RailName, DateTime.UtcNow, "PAYSHAP_GATEWAY_URL not configured");

        var response = await _httpClient.GetAsync($"{_gatewayUrl}/health", ct);
        return new AdapterHealthResult(
            response.IsSuccessStatusCode,
            AdapterId, RailName, DateTime.UtcNow,
            response.IsSuccessStatusCode ? null : $"HTTP {response.StatusCode}");
    }

    protected override async Task<MessageIngestionResult> IngestMessageCoreAsync(
        RailMessage message, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(_gatewayUrl))
            return new MessageIngestionResult(false, message.MessageId, null, null, "FAILED", "PAYSHAP_GATEWAY_URL not configured");

        var payload = JsonSerializer.Serialize(new
        {
            messageId = message.MessageId,
            messageType = message.MessageType,
            direction = message.Direction,
            uetr = message.Uetr,
            senderBic = message.SenderBic,
            receiverBic = message.ReceiverBic,
            amount = message.Amount,
            currency = message.Currency,
            valueDate = message.ValueDate,
            reference = message.Reference,
            rawContent = message.RawContent
        });

        var content = new StringContent(payload, System.Text.Encoding.UTF8, "application/json");
        var response = await _httpClient.PostAsync($"{_gatewayUrl}/api/v1/messages/ingest", content, ct);

        if (!response.IsSuccessStatusCode)
        {
            var errorBody = await response.Content.ReadAsStringAsync(ct);
            return new MessageIngestionResult(false, message.MessageId, null, null, "FAILED", errorBody);
        }

        var resultContent = await response.Content.ReadAsStringAsync(ct);
        var result = JsonSerializer.Deserialize<MessageIngestionResult>(resultContent,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return result ?? new MessageIngestionResult(true, message.MessageId, null, message.Uetr, "INGESTED");
    }

    protected override async Task<SettlementConfirmationResult> DetectSettlementConfirmationCoreAsync(
        string messageId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(_gatewayUrl))
            return new SettlementConfirmationResult(false, messageId, null, null, null, null, null, "PAYSHAP_GATEWAY_URL not configured");

        var response = await _httpClient.GetAsync(
            $"{_gatewayUrl}/api/v1/messages/{Uri.EscapeDataString(messageId)}/settlement", ct);

        if (!response.IsSuccessStatusCode)
            return new SettlementConfirmationResult(false, messageId, null, null, null, null, null, $"HTTP {response.StatusCode}");

        var content = await response.Content.ReadAsStringAsync(ct);
        var result = JsonSerializer.Deserialize<SettlementConfirmationResult>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return result ?? new SettlementConfirmationResult(false, messageId, null, null, null, null, null, "Parse failure");
    }

    protected override async Task<UetrCorrelationResult> CorrelateByUetrCoreAsync(
        string uetr, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(_gatewayUrl))
            return new UetrCorrelationResult(false, uetr, new List<CorrelatedMessage>());

        var response = await _httpClient.GetAsync(
            $"{_gatewayUrl}/api/v1/correlation/uetr/{Uri.EscapeDataString(uetr)}", ct);

        if (!response.IsSuccessStatusCode)
            return new UetrCorrelationResult(false, uetr, new List<CorrelatedMessage>());

        var content = await response.Content.ReadAsStringAsync(ct);
        var result = JsonSerializer.Deserialize<UetrCorrelationResult>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return result ?? new UetrCorrelationResult(false, uetr, new List<CorrelatedMessage>());
    }

    protected override async Task<RailArtifactResult> ExtractArtifactsCoreAsync(
        string messageId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(_gatewayUrl))
            return new RailArtifactResult(false, messageId, new List<RailArtifact>(), "PAYSHAP_GATEWAY_URL not configured");

        var response = await _httpClient.GetAsync(
            $"{_gatewayUrl}/api/v1/messages/{Uri.EscapeDataString(messageId)}/artifacts", ct);

        if (!response.IsSuccessStatusCode)
            return new RailArtifactResult(false, messageId, new List<RailArtifact>(), $"HTTP {response.StatusCode}");

        var content = await response.Content.ReadAsStringAsync(ct);
        var artifacts = JsonSerializer.Deserialize<List<RailArtifact>>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<RailArtifact>();
        return new RailArtifactResult(true, messageId, artifacts);
    }

    protected override async Task<List<RailMessage>> QueryMessagesCoreAsync(
        RailMessageQuery query, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(_gatewayUrl))
            return new List<RailMessage>();

        var queryParams = "?";
        if (!string.IsNullOrEmpty(query.MessageType)) queryParams += $"messageType={Uri.EscapeDataString(query.MessageType)}&";
        if (!string.IsNullOrEmpty(query.Uetr)) queryParams += $"uetr={Uri.EscapeDataString(query.Uetr)}&";
        if (!string.IsNullOrEmpty(query.Reference)) queryParams += $"reference={Uri.EscapeDataString(query.Reference)}&";
        if (query.FromDate.HasValue) queryParams += $"fromDate={query.FromDate:yyyy-MM-dd}&";
        if (query.ToDate.HasValue) queryParams += $"toDate={query.ToDate:yyyy-MM-dd}&";
        queryParams += $"maxResults={query.MaxResults}";

        var response = await _httpClient.GetAsync($"{_gatewayUrl}/api/v1/messages{queryParams}", ct);

        if (!response.IsSuccessStatusCode)
            return new List<RailMessage>();

        var content = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<List<RailMessage>>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<RailMessage>();
    }
}
