using System.Net;
using System.Text.Json;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MessagingRail.Adapters.Module.Services;

public interface IMessagingRailObApiGatewayService
{
    Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct = default);

    Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyPostAsync(
        string railKey, string relativePath, string? jsonBody, CancellationToken ct = default);
}

public sealed class MessagingRailObApiGatewayService : IMessagingRailObApiGatewayService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    private static readonly Dictionary<string, string> RailConfigKeys =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["PASA"] = "PASA",
            ["PASA_SETTLEMENT"] = "PASA",
            ["RTGS"] = "RTGS",
            ["SARB_RTGS"] = "RTGS",
            ["ACH"] = "ACH",
            ["FIX"] = "FIX",
            ["FPML"] = "FpML",
            ["CARD_SETTLEMENT"] = "CardSettlement"
        };

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<MessagingRailObApiGatewayService> _logger;

    public MessagingRailObApiGatewayService(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<MessagingRailObApiGatewayService> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct = default)
    {
        var upstream = ResolveUpstreamBaseUrl(railKey);
        if (!string.IsNullOrWhiteSpace(upstream) && !IsSelfGatewayLoop(upstream))
        {
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            var url = $"{upstream.TrimEnd('/')}/{relativePathAndQuery.TrimStart('/')}";
            try
            {
                using var response = await client.GetAsync(url, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode && LooksLikeRailPayload(relativePathAndQuery, body))
                {
                    return (response.StatusCode, body,
                        response.Content.Headers.ContentType?.MediaType ?? "application/json");
                }

                _logger.LogWarning(
                    "Rail upstream GET {Url} returned {Status}; using RTGS connector fallback",
                    url, (int)response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Rail upstream GET failed for {RailKey}", railKey);
            }
        }

        return await BuildInstitutionalGetAsync(railKey, relativePathAndQuery, ct);
    }

    public async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyPostAsync(
        string railKey, string relativePath, string? jsonBody, CancellationToken ct = default)
    {
        var upstream = ResolveUpstreamBaseUrl(railKey);
        if (!string.IsNullOrWhiteSpace(upstream) && !IsSelfGatewayLoop(upstream))
        {
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            var url = $"{upstream.TrimEnd('/')}/{relativePath.TrimStart('/')}";
            try
            {
                using var content = new StringContent(jsonBody ?? "{}", System.Text.Encoding.UTF8, "application/json");
                using var response = await client.PostAsync(url, content, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode)
                {
                    return (response.StatusCode, body,
                        response.Content.Headers.ContentType?.MediaType ?? "application/json");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Rail upstream POST failed for {Url}", url);
            }
        }

        return (HttpStatusCode.BadGateway, "{\"success\":false,\"error\":\"upstream_unavailable\"}", "application/json");
    }

    private string? ResolveUpstreamBaseUrl(string railKey)
    {
        if (RailConfigKeys.TryGetValue(railKey, out var configKey))
        {
            return _configuration[$"MessagingRails:{configKey}:UpstreamGatewayUrl"]
                ?? _configuration[$"MessagingRails:{configKey}:GatewayUrl"]
                ?? Environment.GetEnvironmentVariable($"{configKey.ToUpperInvariant()}_GATEWAY_URL");
        }

        return _configuration[$"MessagingRails:{railKey}:UpstreamGatewayUrl"]
            ?? Environment.GetEnvironmentVariable($"{railKey}_GATEWAY_URL");
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> BuildInstitutionalGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct)
    {
        var path = relativePathAndQuery.Split('?', 2)[0];

        if (path.Equals("health", StringComparison.OrdinalIgnoreCase))
            return (HttpStatusCode.OK, "{\"status\":\"healthy\"}", "application/json");

        if (path.Equals("api/v1/messages", StringComparison.OrdinalIgnoreCase))
        {
            var messages = await QueryRtgsLedgerMessagesAsync(railKey, ct);
            return (HttpStatusCode.OK, JsonSerializer.Serialize(messages, JsonOptions), "application/json");
        }

        if (path.StartsWith("api/v1/messages/", StringComparison.OrdinalIgnoreCase))
            return (HttpStatusCode.OK, "{}", "application/json");

        if (path.StartsWith("api/v1/correlation/uetr/", StringComparison.OrdinalIgnoreCase))
        {
            var uetr = path["api/v1/correlation/uetr/".Length..];
            var result = new UetrCorrelationResult(false, uetr, new List<CorrelatedMessage>());
            return (HttpStatusCode.OK, JsonSerializer.Serialize(result, JsonOptions), "application/json");
        }

        return (HttpStatusCode.NotFound, "[]", "application/json");
    }

    private async Task<List<RailMessage>> QueryRtgsLedgerMessagesAsync(string railKey, CancellationToken ct)
    {
        var rtgsBase = _configuration["MessagingRails:InstitutionalRouting:RtgsConnectorBaseUrl"]
            ?? "http://rtgs-connector:8080";
        var listPath = railKey.Contains("PASA", StringComparison.OrdinalIgnoreCase)
            ? "/api/pasa?limit=500"
            : "/api/sarb/rtgs?limit=500";

        var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
        try
        {
            using var response = await client.GetAsync($"{rtgsBase.TrimEnd('/')}{listPath}", ct);
            if (!response.IsSuccessStatusCode)
                return new List<RailMessage>();

            var body = await response.Content.ReadAsStringAsync(ct);
            return ParseRtgsLedgerMessages(body, railKey);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "RTGS connector fallback query failed for rail {RailKey}", railKey);
            return new List<RailMessage>();
        }
    }

    private static List<RailMessage> ParseRtgsLedgerMessages(string body, string railKey)
    {
        if (string.IsNullOrWhiteSpace(body))
            return new List<RailMessage>();

        try
        {
            using var doc = JsonDocument.Parse(body);
            if (doc.RootElement.ValueKind != JsonValueKind.Array)
                return new List<RailMessage>();

            var messages = new List<RailMessage>();
            foreach (var item in doc.RootElement.EnumerateArray())
            {
                var messageId = item.TryGetProperty("uetr", out var uetrEl) ? uetrEl.GetString()
                    : item.TryGetProperty("Uetr", out var uetrEl2) ? uetrEl2.GetString()
                    : Guid.NewGuid().ToString("N");
                if (string.IsNullOrWhiteSpace(messageId))
                    continue;

                messages.Add(new RailMessage(
                    MessageId: messageId!,
                    RailType: railKey,
                    MessageType: "SETTLEMENT",
                    Direction: "INBOUND",
                    Uetr: messageId,
                    SenderBic: item.TryGetProperty("senderBic", out var s) ? s.GetString() : null,
                    ReceiverBic: item.TryGetProperty("receiverBic", out var r) ? r.GetString() : null,
                    Amount: item.TryGetProperty("amount", out var a) && a.TryGetDecimal(out var amt) ? amt : null,
                    Currency: item.TryGetProperty("currency", out var c) ? c.GetString() : "ZAR",
                    ValueDate: item.TryGetProperty("valueDate", out var v) && DateTime.TryParse(v.GetString(), out var vd) ? vd : DateTime.UtcNow,
                    Reference: item.TryGetProperty("reference", out var refEl) ? refEl.GetString() : null,
                    CounterpartyAccount: null,
                    CounterpartyName: null,
                    RawContent: item.GetRawText(),
                    ReceivedAt: DateTime.UtcNow));
            }

            return messages;
        }
        catch (JsonException)
        {
            return new List<RailMessage>();
        }
    }

    private static bool IsSelfGatewayLoop(string upstreamBase) =>
        upstreamBase.Contains("/api/v1/gateway/messaging-rail/", StringComparison.OrdinalIgnoreCase);

    private static bool LooksLikeRailPayload(string relativePathAndQuery, string body)
    {
        if (!relativePathAndQuery.StartsWith("api/v1/messages", StringComparison.OrdinalIgnoreCase))
            return true;

        if (string.IsNullOrWhiteSpace(body))
            return false;

        try
        {
            using var doc = JsonDocument.Parse(body);
            return doc.RootElement.ValueKind == JsonValueKind.Array
                || doc.RootElement.TryGetProperty("messageId", out _);
        }
        catch (JsonException)
        {
            return false;
        }
    }
}
