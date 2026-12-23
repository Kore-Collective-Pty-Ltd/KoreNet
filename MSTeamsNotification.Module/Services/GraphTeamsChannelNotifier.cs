using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Azure.Core;
using Azure.Identity;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Microsoft Graph implementation of <see cref="IKoreOpsCommsNotifier"/>.
///
/// Posts a root channel message to
/// <c>/teams/{teamId}/channels/{channelId}/messages</c> using an application
/// token for <c>https://graph.microsoft.com/.default</c>. A successful Graph
/// response is treated as the delivery receipt only when it carries the created
/// chatMessage resource id; the id, created timestamp, webUrl and request id
/// are returned on <see cref="KoreOpsCommsSendResult"/> and mirrored into the
/// Sentinel audit context. A missing id is an unverified delivery and fails
/// closed.
///
/// Configuration resolves from TEAMS_GRAPH_TENANT_ID / CLIENT_ID /
/// CLIENT_SECRET, then TeamsEventBus:Graph*, then Teams:Graph*, then AzureAd*.
/// The Teams app registration must be installed in the target team with the
/// required resource-specific consent for app-only channel messages.
/// </summary>
public sealed class GraphTeamsChannelNotifier : IKoreOpsCommsNotifier
{
    private const string AdaptiveCardContentType = "application/vnd.microsoft.card.adaptive";
    private const string GraphBase = "https://graph.microsoft.com/v1.0";
    private const string AuditActionKind = "koreops.comms.channelPost";
    private static readonly string[] GraphScopes = { "https://graph.microsoft.com/.default" };

    private readonly HttpClient _http;
    private readonly IConfiguration _configuration;
    private readonly ILogger<GraphTeamsChannelNotifier> _logger;
    private readonly SentinelCardAuditPublisher? _sentinelAudit;
    private readonly TokenCredential? _tokenCredential;

    private readonly object _credentialLock = new();
    private ClientSecretCredential? _cachedCredential;
    private string? _cachedTenantId;
    private string? _cachedClientId;
    private int _cachedSecretHash;

    public GraphTeamsChannelNotifier(
        HttpClient http,
        IConfiguration configuration,
        ILogger<GraphTeamsChannelNotifier> logger,
        SentinelCardAuditPublisher? sentinelAudit = null,
        TokenCredential? tokenCredential = null)
    {
        _http = http;
        _configuration = configuration;
        _logger = logger;
        _sentinelAudit = sentinelAudit;
        _tokenCredential = tokenCredential;
    }

    public Task<KoreOpsCommsSendResult> SendAdaptiveCardToChannelAsync(
        string teamId,
        string channelId,
        object adaptiveCard,
        string? summary = null,
        string? correlationId = null,
        CancellationToken cancellationToken = default)
    {
        if (adaptiveCard is null)
        {
            return Task.FromResult(KoreOpsCommsSendResult.Failure(0, "adaptiveCard was null"));
        }

        return SendAdaptiveCardJsonToChannelAsync(
            teamId,
            channelId,
            JsonSerializer.Serialize(adaptiveCard),
            summary,
            correlationId,
            cancellationToken);
    }

    public async Task<KoreOpsCommsSendResult> SendAdaptiveCardJsonToChannelAsync(
        string teamId,
        string channelId,
        string adaptiveCardJson,
        string? summary = null,
        string? correlationId = null,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(teamId) || string.IsNullOrWhiteSpace(channelId))
        {
            return KoreOpsCommsSendResult.Failure(0, "missing teamId/channelId");
        }
        if (string.IsNullOrWhiteSpace(adaptiveCardJson) || !IsValidJson(adaptiveCardJson))
        {
            return KoreOpsCommsSendResult.Failure(0, "adaptiveCardJson empty or invalid");
        }

        var tenantId = ResolveSetting("TEAMS_GRAPH_TENANT_ID", "TeamsEventBus:GraphTenantId", "Teams:Graph:TenantId", "MicrosoftGraph:TenantId", "AzureAd:TenantId");
        var clientId = ResolveSetting("TEAMS_GRAPH_CLIENT_ID", "TeamsEventBus:GraphClientId", "Teams:Graph:ClientId", "MicrosoftGraph:ClientId", "AzureAd:ClientId");
        var clientSecret = ResolveSetting("TEAMS_GRAPH_CLIENT_SECRET", "TeamsEventBus:GraphClientSecret", "Teams:Graph:ClientSecret", "MicrosoftGraph:ClientSecret", "AzureAd:ClientSecret");
        if (string.IsNullOrWhiteSpace(tenantId)
            || string.IsNullOrWhiteSpace(clientId)
            || string.IsNullOrWhiteSpace(clientSecret))
        {
            _logger.LogWarning("Graph Teams channel post skipped: Graph client credentials not configured");
            return KoreOpsCommsSendResult.Failure(0, "Graph credentials not configured");
        }

        AccessToken token;
        try
        {
            var credential = _tokenCredential ?? GetOrCreateCredential(tenantId, clientId, clientSecret);
            token = await credential
                .GetTokenAsync(new TokenRequestContext(GraphScopes), cancellationToken)
                .ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Graph Teams channel post failed: could not acquire Graph token");
            return KoreOpsCommsSendResult.Failure(0, "Graph token acquisition failed");
        }

        var attachmentId = correlationId is { Length: > 0 }
            ? "alert-" + StableSuffix(correlationId)
            : "alert-" + Guid.NewGuid().ToString("N");
        var url = new Uri(
            $"{GraphBase}/teams/{Uri.EscapeDataString(teamId)}/channels/{Uri.EscapeDataString(channelId)}/messages");
        var payload = new Dictionary<string, object?>
        {
            ["body"] = new Dictionary<string, object?>
            {
                ["contentType"] = "html",
                ["content"] = $"<attachment id=\"{attachmentId}\"></attachment>",
            },
            ["attachments"] = new[]
            {
                new Dictionary<string, object?>
                {
                    ["id"] = attachmentId,
                    ["contentType"] = AdaptiveCardContentType,
                    ["content"] = adaptiveCardJson,
                },
            },
        };

        var result = await PostWithRetryAsync(url, payload, token.Token, correlationId, cancellationToken)
            .ConfigureAwait(false);

        if (result.Sent && _sentinelAudit is not null)
        {
            var context = new Dictionary<string, string?>
            {
                ["teamId"] = teamId,
                ["channelId"] = channelId,
                ["messageId"] = result.MessageId,
                ["deliveryProvider"] = result.DeliveryProvider,
                ["deliveryReceiptId"] = result.DeliveryReceiptId,
                ["deliveryReceiptStatus"] = result.DeliveryReceiptStatus,
                ["deliveryReceiptTimestampUtc"] = result.DeliveryReceiptTimestampUtc,
                ["deliveryReceiptWebUrl"] = result.DeliveryReceiptWebUrl,
                ["deliveryRequestId"] = result.DeliveryRequestId,
                ["summary"] = summary,
            };
            await _sentinelAudit
                .PublishCardActionAsync(AuditActionKind, correlationId, context, cancellationToken)
                .ConfigureAwait(false);
        }

        return result;
    }

    private async Task<KoreOpsCommsSendResult> PostWithRetryAsync(
        Uri url,
        IReadOnlyDictionary<string, object?> payload,
        string bearerToken,
        string? correlationId,
        CancellationToken cancellationToken)
    {
        for (var attempt = 0; attempt < 2; attempt++)
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, url)
            {
                Content = JsonContent.Create(payload),
            };
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", bearerToken);
            if (!string.IsNullOrWhiteSpace(correlationId))
            {
                request.Headers.TryAddWithoutValidation("client-request-id", correlationId);
            }

            HttpResponseMessage response;
            try
            {
                response = await _http.SendAsync(request, cancellationToken).ConfigureAwait(false);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogError(ex, "Graph Teams channel post errored (corr={CorrelationId})", correlationId);
                return KoreOpsCommsSendResult.Failure(0, ex.Message);
            }

            using (response)
            {
                var statusCode = (int)response.StatusCode;
                if (response.StatusCode is HttpStatusCode.OK or HttpStatusCode.Created or HttpStatusCode.Accepted)
                {
                    var receipt = await TryReadGraphReceiptAsync(response, cancellationToken).ConfigureAwait(false);
                    if (receipt.MessageId is null)
                    {
                        // A 2xx without the created chatMessage id is not a verifiable delivery receipt.
                        _logger.LogError(
                            "Graph Teams channel post returned {Status} without a chatMessage id (corr={CorrelationId})",
                            statusCode,
                            correlationId);
                        return KoreOpsCommsSendResult.Failure(statusCode, "Graph response did not include a chatMessage delivery receipt id");
                    }

                    _logger.LogInformation(
                        "Graph Teams channel message accepted (status={Status}, messageId={MessageId}, requestId={RequestId}, corr={CorrelationId})",
                        statusCode,
                        receipt.MessageId,
                        receipt.RequestId,
                        correlationId);
                    return KoreOpsCommsSendResult.Success(statusCode, receipt.MessageId) with
                    {
                        DeliveryProvider = "MicrosoftGraph",
                        DeliveryReceiptId = receipt.MessageId,
                        DeliveryReceiptStatus = "GRAPH_ACCEPTED",
                        DeliveryReceiptTimestampUtc = receipt.CreatedDateTime,
                        DeliveryReceiptWebUrl = receipt.WebUrl,
                        DeliveryRequestId = receipt.RequestId ?? correlationId,
                    };
                }

                var throttled = response.StatusCode is HttpStatusCode.TooManyRequests or HttpStatusCode.ServiceUnavailable;
                if (throttled && attempt == 0)
                {
                    var delay = response.Headers.RetryAfter?.Delta ?? TimeSpan.FromSeconds(2);
                    _logger.LogWarning(
                        "Graph Teams channel post throttled ({Status}); retrying after {Delay}s (corr={CorrelationId})",
                        statusCode,
                        delay.TotalSeconds,
                        correlationId);
                    await Task.Delay(delay, cancellationToken).ConfigureAwait(false);
                    continue;
                }

                var detail = await response.Content.ReadAsStringAsync(cancellationToken).ConfigureAwait(false);
                _logger.LogError(
                    "Graph Teams channel post failed: {Status} {Reason} — {Detail} (corr={CorrelationId})",
                    statusCode,
                    response.ReasonPhrase,
                    Truncate(detail, 500),
                    correlationId);
                return KoreOpsCommsSendResult.Failure(statusCode, Truncate(detail, 500));
            }
        }

        return KoreOpsCommsSendResult.Failure(0, "exhausted retries");
    }

    private static async Task<(string? MessageId, string? CreatedDateTime, string? WebUrl, string? RequestId)> TryReadGraphReceiptAsync(
        HttpResponseMessage response,
        CancellationToken cancellationToken)
    {
        string? requestId = null;
        if (response.Headers.TryGetValues("request-id", out var requestIds))
        {
            requestId = requestIds.FirstOrDefault();
        }
        else if (response.Headers.TryGetValues("client-request-id", out var clientRequestIds))
        {
            requestId = clientRequestIds.FirstOrDefault();
        }

        try
        {
            var json = await response.Content.ReadAsStringAsync(cancellationToken).ConfigureAwait(false);
            if (string.IsNullOrWhiteSpace(json))
            {
                return (null, null, null, requestId);
            }
            using var doc = JsonDocument.Parse(json);
            var root = doc.RootElement;
            string? read(string name) =>
                root.TryGetProperty(name, out var property) && property.ValueKind == JsonValueKind.String
                    ? property.GetString()
                    : null;
            return (read("id"), read("createdDateTime"), read("webUrl"), requestId);
        }
        catch (JsonException)
        {
            return (null, null, null, requestId);
        }
    }

    private ClientSecretCredential GetOrCreateCredential(string tenantId, string clientId, string clientSecret)
    {
        var secretHash = clientSecret.GetHashCode(StringComparison.Ordinal);
        lock (_credentialLock)
        {
            if (_cachedCredential is not null
                && string.Equals(_cachedTenantId, tenantId, StringComparison.Ordinal)
                && string.Equals(_cachedClientId, clientId, StringComparison.Ordinal)
                && _cachedSecretHash == secretHash)
            {
                return _cachedCredential;
            }

            _cachedCredential = new ClientSecretCredential(tenantId, clientId, clientSecret);
            _cachedTenantId = tenantId;
            _cachedClientId = clientId;
            _cachedSecretHash = secretHash;
            return _cachedCredential;
        }
    }

    private string? ResolveSetting(string envVar, params string[] configKeys)
    {
        var env = Environment.GetEnvironmentVariable(envVar);
        if (!string.IsNullOrWhiteSpace(env))
        {
            return env;
        }
        foreach (var key in configKeys)
        {
            var value = _configuration[key];
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value;
            }
        }
        return null;
    }

    private static bool IsValidJson(string value)
    {
        try
        {
            using var _ = JsonDocument.Parse(value);
            return true;
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static string StableSuffix(string value)
    {
        var bytes = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(value));
        return Convert.ToHexString(bytes)[..16].ToLowerInvariant();
    }

    private static string Truncate(string value, int maximumLength) =>
        value.Length <= maximumLength ? value : value[..maximumLength];
}
