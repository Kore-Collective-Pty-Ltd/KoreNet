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
/// Microsoft Graph app-only implementation of <see cref="IKoreOpsCommsNotifier"/>.
///
/// Acquires an application token via a client-credentials flow
/// (<c>ClientSecretCredential</c>) against <c>https://graph.microsoft.com/.default</c>
/// and POSTs a new Adaptive Card message to
/// <c>/teams/{teamId}/channels/{channelId}/messages</c>. Graph requires the
/// card to be delivered as an <c>attachment</c> whose <c>content</c> is the
/// card serialized to a JSON <b>string</b>, referenced from the message body
/// via an <c>&lt;attachment id="..."&gt;</c> placeholder.
///
/// Credentials resolve in this order (first non-empty wins), letting the
/// KoreOps Comms Entra app (<c>806affba-91cf-427b-b5bd-2442e24b4961</c>) use
/// its own registration while gracefully reusing shared Teams/Graph creds:
/// <list type="number">
/// <item>Env <c>KOREOPS_COMMS_TENANT_ID</c> / <c>_CLIENT_ID</c> / <c>_CLIENT_SECRET</c>.</item>
/// <item>Config <c>KoreOpsComms:Graph:TenantId</c> / <c>:ClientId</c> / <c>:ClientSecret</c>.</item>
/// <item>Env <c>TEAMS_GRAPH_TENANT_ID</c> / <c>_CLIENT_ID</c> / <c>_CLIENT_SECRET</c>.</item>
/// <item>Config <c>Teams:Graph:*</c> then <c>AzureAd:*</c>.</item>
/// </list>
///
/// Fails closed (returns a <see cref="KoreOpsCommsSendResult.Failure"/>, never
/// throws) when credentials are missing or Graph rejects the call. Every
/// successful post is mirrored to Sentinel via
/// <see cref="SentinelCardAuditPublisher"/> (best-effort).
/// </summary>
public sealed class KoreOpsCommsNotifier : IKoreOpsCommsNotifier
{
    private const string GraphBase = "https://graph.microsoft.com/v1.0";
    private const string AdaptiveCardContentType = "application/vnd.microsoft.card.adaptive";
    private const string AuditActionKind = "koreops.comms.channelPost";
    private const string SourceAppId = "806affba-91cf-427b-b5bd-2442e24b4961";
    private static readonly string[] GraphScopes = { "https://graph.microsoft.com/.default" };

    private readonly HttpClient _http;
    private readonly IConfiguration _configuration;
    private readonly ILogger<KoreOpsCommsNotifier> _logger;
    private readonly SentinelCardAuditPublisher? _sentinelAudit;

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
        SentinelCardAuditPublisher? sentinelAudit = null)
    {
        _http = http;
        _configuration = configuration;
        _logger = logger;
        _sentinelAudit = sentinelAudit;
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

        var tenantId = ResolveSetting(
            "KOREOPS_COMMS_TENANT_ID", "TEAMS_GRAPH_TENANT_ID",
            "KoreOpsComms:Graph:TenantId", "Teams:Graph:TenantId",
            "MicrosoftGraph:TenantId", "AzureAd:TenantId");
        var clientId = ResolveSetting(
            "KOREOPS_COMMS_CLIENT_ID", "TEAMS_GRAPH_CLIENT_ID",
            "KoreOpsComms:Graph:ClientId", "Teams:Graph:ClientId",
            "MicrosoftGraph:ClientId", "AzureAd:ClientId");
        var clientSecret = ResolveSetting(
            "KOREOPS_COMMS_CLIENT_SECRET", "TEAMS_GRAPH_CLIENT_SECRET",
            "KoreOpsComms:Graph:ClientSecret", "Teams:Graph:ClientSecret",
            "MicrosoftGraph:ClientSecret", "AzureAd:ClientSecret");

        if (string.IsNullOrWhiteSpace(tenantId)
            || string.IsNullOrWhiteSpace(clientId)
            || string.IsNullOrWhiteSpace(clientSecret))
        {
            _logger.LogWarning(
                "KoreOps Comms post skipped: Graph client credentials not configured "
                + "(KOREOPS_COMMS_TENANT_ID / _CLIENT_ID / _CLIENT_SECRET)");
            return KoreOpsCommsSendResult.Failure(0, "credentials not configured");
        }

        AccessToken token;
        try
        {
            var credential = GetOrCreateCredential(tenantId, clientId, clientSecret);
            token = await credential
                .GetTokenAsync(new TokenRequestContext(GraphScopes), cancellationToken)
                .ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOps Comms post failed: could not acquire Graph token");
            return KoreOpsCommsSendResult.Failure(0, "token acquisition failed");
        }

        var attachmentId = Guid.NewGuid().ToString();
        var url =
            $"{GraphBase}/teams/{Uri.EscapeDataString(teamId)}" +
            $"/channels/{Uri.EscapeDataString(channelId)}/messages";

        // Graph channelMessage: attachment content is the card serialized as a
        // STRING; the body references it via <attachment id="...">.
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
                    ["contentUrl"] = null,
                    ["content"] = adaptiveCardJson,
                    ["name"] = null,
                    ["thumbnailUrl"] = null,
                },
            },
        };
        if (!string.IsNullOrWhiteSpace(summary))
        {
            payload["subject"] = summary;
        }

        var result = await PostWithRetryAsync(url, payload, token.Token, correlationId, cancellationToken)
            .ConfigureAwait(false);

        if (result.Sent && _sentinelAudit is not null)
        {
            var context = new Dictionary<string, string?>
            {
                ["teamId"] = teamId,
                ["channelId"] = channelId,
                ["messageId"] = result.MessageId,
                ["summary"] = summary,
            };
            await _sentinelAudit
                .PublishCardActionAsync(AuditActionKind, correlationId, context, cancellationToken)
                .ConfigureAwait(false);
        }

        return result;
    }

    private async Task<KoreOpsCommsSendResult> PostWithRetryAsync(
        string url,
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
                        "KoreOps Comms card posted (status={Status}, messageId={MessageId}, corr={CorrelationId})",
                        statusCode, messageId, correlationId);
                    return KoreOpsCommsSendResult.Success(statusCode, messageId);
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
