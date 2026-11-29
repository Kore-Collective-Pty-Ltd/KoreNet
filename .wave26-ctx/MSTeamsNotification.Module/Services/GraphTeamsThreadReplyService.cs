using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text;
using Azure.Core;
using Azure.Identity;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Microsoft Graph-backed implementation of
/// <see cref="ITeamsThreadReplyService"/>. Uses a client-credentials flow
/// (<c>ClientSecretCredential</c>) to obtain an application token against
/// the <c>https://graph.microsoft.com/.default</c> scope, then POSTs the
/// reply to <c>/teams/{teamId}/channels/{channelId}/messages/{messageId}/replies</c>.
///
/// Configuration is read in this order (first non-empty wins):
/// <list type="number">
/// <item>Environment: <c>TEAMS_GRAPH_TENANT_ID</c> /
/// <c>TEAMS_GRAPH_CLIENT_ID</c> / <c>TEAMS_GRAPH_CLIENT_SECRET</c>.</item>
/// <item><c>appsettings</c> section <c>Teams:Graph:TenantId</c> /
/// <c>:ClientId</c> / <c>:ClientSecret</c>.</item>
/// <item>Generic fallback <c>AzureAd:TenantId</c> /
/// <c>AzureAd:ClientId</c> / <c>AzureAd:ClientSecret</c> so existing bot
/// credentials can be reused when operating in the same Entra app
/// registration.</item>
/// </list>
///
/// If any of the three values are missing, the service fails closed with a
/// warning — it does not attempt anonymous calls. The bot app must declare
/// <c>ChannelMessage.Send.Group</c> (application RSC) in its Teams manifest and
/// be installed in the target team so Graph accepts app-only channel replies.
/// </summary>
public sealed class GraphTeamsThreadReplyService : ITeamsThreadReplyService
{
    private const string GraphBase = "https://graph.microsoft.com/v1.0";
    private static readonly string[] GraphScopes = new[] { "https://graph.microsoft.com/.default" };

    private readonly HttpClient _http;
    private readonly IConfiguration _configuration;
    private readonly ILogger<GraphTeamsThreadReplyService> _logger;

    // Azure.Identity's ClientSecretCredential caches the application token
    // internally per instance, so it will only re-hit Azure AD when the
    // cached token is within a minute of expiry. Holding a single
    // credential across calls means subsequent PostReplyAsync invocations
    // reuse the same cache instead of forcing a fresh token request every
    // time. `_cachedTenantId/ClientId/SecretHash` track which tuple the
    // cached credential was built for so a config change (including secret
    // rotation) mid-flight still refreshes it.
    private readonly object _credentialLock = new();
    private ClientSecretCredential? _cachedCredential;
    private string? _cachedTenantId;
    private string? _cachedClientId;
    private int _cachedSecretHash;

    public GraphTeamsThreadReplyService(
        HttpClient http,
        IConfiguration configuration,
        ILogger<GraphTeamsThreadReplyService> logger)
    {
        _http = http;
        _configuration = configuration;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<bool> PostReplyAsync(
        string teamId,
        string channelId,
        string rootMessageId,
        string title,
        string body,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(teamId)
            || string.IsNullOrWhiteSpace(channelId)
            || string.IsNullOrWhiteSpace(rootMessageId))
        {
            _logger.LogWarning(
                "Teams thread reply skipped: missing teamId/channelId/rootMessageId");
            return false;
        }

        var tenantId = ResolveSetting("TEAMS_GRAPH_TENANT_ID", "Teams:Graph:TenantId", "AzureAd:TenantId");
        var clientId = ResolveSetting("TEAMS_GRAPH_CLIENT_ID", "Teams:Graph:ClientId", "AzureAd:ClientId");
        var clientSecret = ResolveSetting("TEAMS_GRAPH_CLIENT_SECRET", "Teams:Graph:ClientSecret", "AzureAd:ClientSecret");
        if (string.IsNullOrWhiteSpace(tenantId)
            || string.IsNullOrWhiteSpace(clientId)
            || string.IsNullOrWhiteSpace(clientSecret))
        {
            _logger.LogWarning(
                "Teams thread reply skipped: Graph client credentials not configured "
                + "(TEAMS_GRAPH_TENANT_ID / TEAMS_GRAPH_CLIENT_ID / TEAMS_GRAPH_CLIENT_SECRET)");
            return false;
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
            _logger.LogError(ex, "Teams thread reply failed: could not acquire Graph token");
            return false;
        }

        var url =
            $"{GraphBase}/teams/{Uri.EscapeDataString(teamId)}" +
            $"/channels/{Uri.EscapeDataString(channelId)}" +
            $"/messages/{Uri.EscapeDataString(rootMessageId)}/replies";

        var payload = new
        {
            body = new
            {
                contentType = "html",
                content = BuildHtmlBody(title, body),
            },
        };

        using var httpRequest = new HttpRequestMessage(HttpMethod.Post, url)
        {
            Content = JsonContent.Create(payload),
        };
        httpRequest.Headers.Authorization =
            new AuthenticationHeaderValue("Bearer", token.Token);

        try
        {
            using var response = await _http
                .SendAsync(httpRequest, cancellationToken)
                .ConfigureAwait(false);

            if (response.StatusCode is HttpStatusCode.OK
                or HttpStatusCode.Created
                or HttpStatusCode.Accepted)
            {
                _logger.LogInformation(
                    "Posted Teams thread reply to team {TeamId} channel {ChannelId} root {RootMessageId}",
                    teamId, channelId, rootMessageId);
                return true;
            }

            var detail = await response.Content
                .ReadAsStringAsync(cancellationToken)
                .ConfigureAwait(false);
            _logger.LogError(
                "Teams thread reply failed: {Status} {Reason} — {Detail}",
                (int)response.StatusCode, response.ReasonPhrase, detail);
            return false;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            _logger.LogError(
                ex,
                "Teams thread reply errored for team {TeamId} channel {ChannelId}",
                teamId, channelId);
            return false;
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

    private static string BuildHtmlBody(string title, string body)
    {
        var sb = new StringBuilder();
        if (!string.IsNullOrWhiteSpace(title))
        {
            sb.Append("<p><strong>")
              .Append(WebUtility.HtmlEncode(title))
              .Append("</strong></p>");
        }
        if (!string.IsNullOrWhiteSpace(body))
        {
            sb.Append("<p>")
              .Append(WebUtility.HtmlEncode(body).Replace("\n", "<br/>"))
              .Append("</p>");
        }
        return sb.ToString();
    }
}
