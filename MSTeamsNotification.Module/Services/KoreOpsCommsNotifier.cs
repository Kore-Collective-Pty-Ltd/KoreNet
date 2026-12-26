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
/// Bot Framework Connector implementation of <see cref="IKoreOpsCommsNotifier"/>.
///
/// Acquires an application token via a client-credentials flow
/// (<c>ClientSecretCredential</c>) against the Bot Framework tenant and POSTs
/// a proactive Adaptive Card activity to the Teams channel conversation.
///
/// Credentials resolve from the dedicated dispatcher configuration:
/// <list type="number">
/// <item><c>TeamsEventBus:BotAppId</c>.</item>
/// <item><c>TeamsEventBus:BotAppPassword</c>.</item>
/// <item><c>TeamsEventBus:BotServiceUrl</c>.</item>
/// </list>
///
/// Fails closed (returns a <see cref="KoreOpsCommsSendResult.Failure"/>, never
/// throws) when credentials are missing or Connector rejects the call. Every
/// successful post is mirrored to Sentinel via
/// <see cref="SentinelCardAuditPublisher"/> (best-effort).
/// </summary>
public sealed class KoreOpsCommsNotifier : IKoreOpsCommsNotifier
{
    private const string AdaptiveCardContentType = "application/vnd.microsoft.card.adaptive";
    private const string AuditActionKind = "koreops.comms.channelPost";
    private static readonly string[] BotFrameworkScopes = { "https://api.botframework.com/.default" };

    private readonly HttpClient _http;
    private readonly IConfiguration _configuration;
    private readonly ILogger<KoreOpsCommsNotifier> _logger;
    private readonly SentinelCardAuditPublisher? _sentinelAudit;
    private readonly TokenCredential? _tokenCredential;

    // ClientSecretCredential caches its token internally; hold one per
    // credential tuple so repeated posts reuse the cache and a mid-flight
    // secret rotation still refreshes it.
    private readonly object _credentialLock = new();
    private ClientSecretCredential? _cachedCredential;
    private string? _cachedTenantId;
    private string? _cachedClientId;
    private int _cachedSecretHash;

    public KoreOpsCommsNotifier(
        HttpClient http,
        IConfiguration configuration,
        ILogger<KoreOpsCommsNotifier> logger,
        SentinelCardAuditPublisher? sentinelAudit = null,
        TokenCredential? tokenCredential = null)
    {
        _http = http;
        _configuration = configuration;
        _logger = logger;
        _sentinelAudit = sentinelAudit;
        _tokenCredential = tokenCredential;
    }

    /// <inheritdoc />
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
            return Task.FromResult(
                KoreOpsCommsSendResult.Failure(0, "adaptiveCard was null"));
        }

        var cardJson = JsonSerializer.Serialize(adaptiveCard);
        return SendAdaptiveCardJsonToChannelAsync(
            teamId, channelId, cardJson, summary, correlationId, cancellationToken);
    }

    /// <inheritdoc />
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
            _logger.LogWarning(
                "KoreOps Comms post skipped: missing teamId/channelId (corr={CorrelationId})",
                correlationId);
            return KoreOpsCommsSendResult.Failure(0, "missing teamId/channelId");
        }

        if (string.IsNullOrWhiteSpace(adaptiveCardJson) || !IsValidJson(adaptiveCardJson))
        {
            _logger.LogWarning(
                "KoreOps Comms post skipped: adaptiveCardJson empty or not valid JSON (corr={CorrelationId})",
                correlationId);
            return KoreOpsCommsSendResult.Failure(0, "adaptiveCardJson empty or invalid");
        }

        var clientId = ResolveSetting("TEAMS_EVENTBUS_BOT_APP_ID", "TeamsEventBus:BotAppId");
        var clientSecret = ResolveSetting(
            "TEAMS_EVENTBUS_BOT_APP_PASSWORD", "TeamsEventBus:BotAppPassword");
        var tenantId = ResolveSetting(
            "TEAMS_EVENTBUS_BOT_TENANT_ID", "TeamsEventBus:BotTenantId");
        var serviceUrl = ResolveSetting(
            "TEAMS_EVENTBUS_BOT_SERVICE_URL", "TeamsEventBus:BotServiceUrl");

        if (string.IsNullOrWhiteSpace(clientId)
            || string.IsNullOrWhiteSpace(clientSecret)
            || string.IsNullOrWhiteSpace(tenantId)
            || !Uri.TryCreate(serviceUrl, UriKind.Absolute, out var connectorBase))
        {
            _logger.LogWarning(
                "KoreOps Comms post skipped: Bot Framework sender is not fully configured");
            return KoreOpsCommsSendResult.Failure(0, "credentials not configured");
        }

        AccessToken token;
        try
        {
            var credential = _tokenCredential
                ?? GetOrCreateCredential(tenantId, clientId, clientSecret);
            token = await credential
                .GetTokenAsync(new TokenRequestContext(BotFrameworkScopes), cancellationToken)
                .ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOps Comms post failed: could not acquire Bot Framework token");
            return KoreOpsCommsSendResult.Failure(0, "token acquisition failed");
        }

        var url = new Uri(
            connectorBase,
            $"v3/conversations/{Uri.EscapeDataString(channelId)}/activities");
        var payload = new Dictionary<string, object?>
        {
            ["type"] = "message",
            ["channelId"] = "msteams",
            ["serviceUrl"] = connectorBase.ToString(),
            ["from"] = new { id = $"28:{clientId}" },
            ["conversation"] = new
            {
                id = channelId,
                isGroup = true,
                conversationType = "channel",
                tenantId,
            },
            ["summary"] = summary,
            ["attachments"] = new[]
            {
                new Dictionary<string, object?>
                {
                    ["contentType"] = AdaptiveCardContentType,
                    ["content"] = JsonSerializer.Deserialize<JsonElement>(adaptiveCardJson),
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
                ["deliveryReceiptStatus"] = result.DeliveryReceiptStatus,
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
        // One retry on 429 / 503 honoring Retry-After; Graph channel messages
        // are throttled per-app.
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
                _logger.LogError(ex, "KoreOps Comms post errored (corr={CorrelationId})", correlationId);
                return KoreOpsCommsSendResult.Failure(0, ex.Message);
            }

            using (response)
            {
                var statusCode = (int)response.StatusCode;

                if (response.StatusCode is HttpStatusCode.OK
                    or HttpStatusCode.Created
                    or HttpStatusCode.Accepted)
                {
                    var messageId = await TryReadMessageIdAsync(response, cancellationToken)
                        .ConfigureAwait(false);
                    _logger.LogInformation(
                        "KoreOps Comms card posted through Bot Connector (status={Status}, messageId={MessageId}, corr={CorrelationId})",
                        statusCode, messageId, correlationId);
                    return KoreOpsCommsSendResult.Success(statusCode, messageId) with
                    {
                        DeliveryProvider = "BotConnector",
                        DeliveryReceiptId = messageId,
                        DeliveryReceiptStatus = "BOT_CONNECTOR_ACCEPTED",
                        DeliveryRequestId = correlationId,
                    };
                }

                var throttled = response.StatusCode is HttpStatusCode.TooManyRequests
                    or HttpStatusCode.ServiceUnavailable;
                if (throttled && attempt == 0)
                {
                    var delay = response.Headers.RetryAfter?.Delta ?? TimeSpan.FromSeconds(2);
                    _logger.LogWarning(
                        "KoreOps Comms post throttled ({Status}); retrying after {Delay}s (corr={CorrelationId})",
                        statusCode, delay.TotalSeconds, correlationId);
                    await Task.Delay(delay, cancellationToken).ConfigureAwait(false);
                    continue;
                }

                var detail = await response.Content
                    .ReadAsStringAsync(cancellationToken)
                    .ConfigureAwait(false);
                _logger.LogError(
                    "KoreOps Comms post failed: {Status} {Reason} — {Detail} (corr={CorrelationId})",
                    statusCode, response.ReasonPhrase, Truncate(detail, 500), correlationId);
                return KoreOpsCommsSendResult.Failure(statusCode, Truncate(detail, 500));
            }
        }

        return KoreOpsCommsSendResult.Failure(0, "exhausted retries");
    }

    private static async Task<string?> TryReadMessageIdAsync(
        HttpResponseMessage response, CancellationToken cancellationToken)
    {
        try
        {
            var json = await response.Content.ReadAsStringAsync(cancellationToken).ConfigureAwait(false);
            if (string.IsNullOrWhiteSpace(json))
            {
                return null;
            }
            using var doc = JsonDocument.Parse(json);
            return doc.RootElement.TryGetProperty("id", out var idProp)
                ? idProp.GetString()
                : null;
        }
        catch
        {
            return null;
        }
    }

    private ClientSecretCredential GetOrCreateCredential(
        string tenantId, string clientId, string clientSecret)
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

    private string? ResolveSetting(params string[] keys)
    {
        foreach (var key in keys)
        {
            // Keys without a ':' are treated as environment-variable names;
            // keys with ':' are configuration paths.
            var value = key.Contains(':', StringComparison.Ordinal)
                ? _configuration[key]
                : Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value;
            }
        }
        return null;
    }

    private static bool IsValidJson(string json)
    {
        try
        {
            using var _ = JsonDocument.Parse(json);
            return true;
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static string Truncate(string? value, int max) =>
        string.IsNullOrEmpty(value) || value.Length <= max
            ? value ?? string.Empty
            : value[..max];
}
