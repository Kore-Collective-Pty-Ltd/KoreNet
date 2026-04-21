using System.Collections.Concurrent;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Tickets;

/// <summary>
/// Linear-backed implementation of <see cref="ILinearTicketService"/>.
///
/// Configuration (bound from <c>Linear</c> section of application config
/// plus environment):
/// <list type="bullet">
/// <item><c>LINEAR_KORENET_TICKET_BOT_API_KEY</c> — API key for the bot identity
/// that creates issues on behalf of korenet. Required.</item>
/// <item><c>Linear:TeamIds:gbcc</c>, <c>:ops</c>, <c>:treasury-ops</c> — Linear
/// team UUIDs. Required for each audience the service will post to.</item>
/// <item><c>Linear:Endpoint</c> — defaults to
/// <c>https://api.linear.app/graphql</c>.</item>
/// </list>
///
/// The correlation between a Linear issue and its originating Teams thread
/// is persisted inside the Linear issue description itself as a hidden
/// HTML-comment block (<c>korenet:teamsThread</c>). This keeps the mapping
/// durable across process restarts and — critically — across processes:
/// tickets are created by the Teams bot process but webhooks arrive in
/// <c>KoreNet.API</c>, which has a separate DI container and memory space.
/// An in-memory cache is retained as a fast-path optimization; on miss the
/// service fetches the issue from Linear and re-parses the block.
/// </summary>
public sealed class LinearTicketService : ILinearTicketService
{
    private const string DefaultEndpoint = "https://api.linear.app/graphql";
    private const string ApiKeyEnvVar = "LINEAR_KORENET_TICKET_BOT_API_KEY";

    // Sentinel markers used to embed the Teams thread correlation inside
    // the Linear issue description. HTML comments survive Linear's
    // markdown renderer untouched and are invisible to human readers.
    internal const string ThreadBlockOpen = "<!-- korenet:teamsThread v=1";
    internal const string ThreadBlockClose = "-->";

    private static readonly Regex ThreadBlockRegex = new(
        @"<!--\s*korenet:teamsThread\s+v=1\s+teamId=(?<teamId>[^\s]+)\s+channelId=(?<channelId>[^\s]+)\s+rootMessageId=(?<rootMessageId>[^\s]+)\s*-->",
        RegexOptions.Compiled | RegexOptions.IgnoreCase);

    private readonly HttpClient _http;
    private readonly ILogger<LinearTicketService> _logger;
    private readonly IConfiguration _configuration;

    // In-memory fast-path cache. Not the source of truth — the Linear
    // issue description is. This only accelerates the common case where
    // the webhook handler happens to hit the same process instance.
    private readonly ConcurrentDictionary<string, TeamsThreadReference> _threadByIssue = new();

    public LinearTicketService(
        HttpClient http,
        IConfiguration configuration,
        ILogger<LinearTicketService> logger)
    {
        _http = http;
        _logger = logger;
        _configuration = configuration;
    }

    /// <inheritdoc />
    public async Task<LinearTicketOutcome> CreateNcdIssuanceTicketAsync(
        LinearTicketRequest request,
        CancellationToken cancellationToken = default)
    {
        var apiKey = ResolveApiKey();
        if (string.IsNullOrWhiteSpace(apiKey))
        {
            _logger.LogWarning(
                "Linear ticket creation skipped: {Env} not set", ApiKeyEnvVar);
            return new LinearTicketOutcome(
                false, null, null, null,
                $"{ApiKeyEnvVar} not configured");
        }

        var teamId = _configuration[$"Linear:TeamIds:{request.Team}"]
                     ?? _configuration["Linear:TeamIds:Default"];
        if (string.IsNullOrWhiteSpace(teamId))
        {
            _logger.LogWarning(
                "Linear ticket creation skipped: no team id configured for {Team} "
                + "and no Linear:TeamIds:Default fallback", request.Team);
            return new LinearTicketOutcome(
                false, null, null, null,
                $"No Linear team id configured for audience '{request.Team}'");
        }

        var labels = new List<string>(request.Labels ?? Array.Empty<string>());
        var audienceLabelId = _configuration[$"Linear:LabelIds:{request.Team}"];
        if (!string.IsNullOrWhiteSpace(audienceLabelId)
            && !labels.Contains(audienceLabelId))
        {
            labels.Add(audienceLabelId);
        }

        var endpoint = _configuration["Linear:Endpoint"] ?? DefaultEndpoint;
        const string mutation = """
            mutation CreateIssue($input: IssueCreateInput!) {
              issueCreate(input: $input) {
                success
                issue { id identifier url }
              }
            }
            """;

        var descriptionWithThread = EncodeThread(request.Description, request.TeamsThread);
        var input = new Dictionary<string, object?>
        {
            ["teamId"] = teamId,
            ["title"] = request.Title,
            ["description"] = descriptionWithThread,
        };
        if (labels.Count > 0)
        {
            input["labelIds"] = labels;
        }

        using var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint)
        {
            Content = JsonContent.Create(new
            {
                query = mutation,
                variables = new { input },
            }),
        };
        ApplyAuth(httpRequest, apiKey);

        try
        {
            using var response = await _http.SendAsync(
                httpRequest, cancellationToken).ConfigureAwait(false);
            var payload = await response.Content
                .ReadFromJsonAsync<LinearGraphQlResponse>(cancellationToken: cancellationToken)
                .ConfigureAwait(false);

            if (!response.IsSuccessStatusCode ||
                payload?.Data?.IssueCreate?.Success != true ||
                payload.Data.IssueCreate.Issue is null)
            {
                var reason = payload?.Errors is { Count: > 0 }
                    ? string.Join("; ", payload.Errors.Select(e => e.Message))
                    : $"Linear API returned {(int)response.StatusCode}";
                _logger.LogError(
                    "Linear issue creation failed for correlation {CorrelationId}: {Reason}",
                    request.CorrelationId, reason);
                return new LinearTicketOutcome(false, null, null, null, reason);
            }

            var issue = payload.Data.IssueCreate.Issue;
            if (request.TeamsThread is not null)
            {
                _threadByIssue[issue.Id] = request.TeamsThread;
            }

            _logger.LogInformation(
                "Linear issue {Identifier} created for correlation {CorrelationId} ({Team})",
                issue.Identifier, request.CorrelationId, request.Team);

            return new LinearTicketOutcome(
                true, issue.Id, issue.Identifier, issue.Url, null);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _logger.LogError(
                ex,
                "Linear issue creation errored for correlation {CorrelationId}",
                request.CorrelationId);
            return new LinearTicketOutcome(false, null, null, null, ex.Message);
        }
    }

    /// <inheritdoc />
    public async Task<TeamsThreadReference?> GetTeamsThreadForIssueAsync(
        string linearIssueId,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(linearIssueId))
        {
            return null;
        }

        // Fast path: in-process cache. Survives for the life of this
        // service instance and is populated by CreateNcdIssuanceTicketAsync.
        if (_threadByIssue.TryGetValue(linearIssueId, out var cached))
        {
            return cached;
        }

        // Slow path / cross-process path: fetch the issue description from
        // Linear and parse the hidden thread block. This is the only
        // mechanism available when the webhook arrives in a different
        // process (or a different instance of the same process) from the
        // one that created the ticket.
        var apiKey = ResolveApiKey();
        if (string.IsNullOrWhiteSpace(apiKey))
        {
            _logger.LogDebug(
                "Linear thread lookup for {IssueId}: {Env} not set, returning null",
                linearIssueId, ApiKeyEnvVar);
            return null;
        }

        var endpoint = _configuration["Linear:Endpoint"] ?? DefaultEndpoint;
        const string query = """
            query GetIssueDescription($id: String!) {
              issue(id: $id) { id description }
            }
            """;

        using var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint)
        {
            Content = JsonContent.Create(new
            {
                query,
                variables = new { id = linearIssueId },
            }),
        };
        ApplyAuth(httpRequest, apiKey);

        try
        {
            using var response = await _http
                .SendAsync(httpRequest, cancellationToken)
                .ConfigureAwait(false);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogDebug(
                    "Linear thread lookup for {IssueId} returned {Status}",
                    linearIssueId, (int)response.StatusCode);
                return null;
            }

            var payload = await response.Content
                .ReadFromJsonAsync<LinearIssueLookupResponse>(cancellationToken: cancellationToken)
                .ConfigureAwait(false);
            var description = payload?.Data?.Issue?.Description;
            if (string.IsNullOrWhiteSpace(description))
            {
                return null;
            }

            var parsed = ParseThread(description);
            if (parsed is not null)
            {
                _threadByIssue[linearIssueId] = parsed;
            }
            return parsed;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _logger.LogDebug(ex,
                "Linear thread lookup for {IssueId} errored", linearIssueId);
            return null;
        }
    }

    private string? ResolveApiKey()
        => Environment.GetEnvironmentVariable(ApiKeyEnvVar)
           ?? _configuration[$"Linear:{ApiKeyEnvVar}"]
           ?? _configuration["Linear:ApiKey"];

    private static void ApplyAuth(HttpRequestMessage request, string apiKey)
    {
        // Linear personal API keys (prefix "lin_api_") must be sent as the raw
        // Authorization header value with no scheme. Using the "Bearer" scheme
        // causes Linear to explicitly reject the request with:
        //   "It looks like you're trying to use an API key as a Bearer token.
        //    Remove the Bearer prefix from the Authorization header."
        // TryAddWithoutValidation bypasses .NET's auth-header parser, which
        // would otherwise treat the underscore-bearing token as an invalid
        // auth scheme when assigned via Headers.Authorization.
        request.Headers.TryAddWithoutValidation("Authorization", apiKey);
    }

    internal static string EncodeThread(string description, TeamsThreadReference? thread)
    {
        if (thread is null
            || string.IsNullOrWhiteSpace(thread.TeamId)
            || string.IsNullOrWhiteSpace(thread.ChannelId)
            || string.IsNullOrWhiteSpace(thread.RootMessageId))
        {
            return description;
        }

        // HTML comments survive Linear's markdown renderer and are
        // invisible to human readers but trivially parseable by the
        // webhook handler. We intentionally keep the format terse and
        // regex-addressable rather than embedding JSON, which would be
        // re-escaped by Linear's rich-text pipeline.
        var marker = $"<!-- korenet:teamsThread v=1 "
                     + $"teamId={thread.TeamId} "
                     + $"channelId={thread.ChannelId} "
                     + $"rootMessageId={thread.RootMessageId} -->";
        return description + "\n\n" + marker;
    }

    internal static TeamsThreadReference? ParseThread(string description)
    {
        var match = ThreadBlockRegex.Match(description);
        if (!match.Success)
        {
            return null;
        }
        return new TeamsThreadReference(
            TeamId: match.Groups["teamId"].Value,
            ChannelId: match.Groups["channelId"].Value,
            RootMessageId: match.Groups["rootMessageId"].Value);
    }

    private sealed record LinearGraphQlResponse(
        [property: JsonPropertyName("data")] LinearGraphQlData? Data,
        [property: JsonPropertyName("errors")] List<LinearGraphQlError>? Errors);

    private sealed record LinearGraphQlData(
        [property: JsonPropertyName("issueCreate")] LinearIssueCreatePayload? IssueCreate);

    private sealed record LinearIssueCreatePayload(
        [property: JsonPropertyName("success")] bool Success,
        [property: JsonPropertyName("issue")] LinearIssue? Issue);

    private sealed record LinearIssue(
        [property: JsonPropertyName("id")] string Id,
        [property: JsonPropertyName("identifier")] string Identifier,
        [property: JsonPropertyName("url")] string Url);

    private sealed record LinearGraphQlError(
        [property: JsonPropertyName("message")] string Message);

    private sealed record LinearIssueLookupResponse(
        [property: JsonPropertyName("data")] LinearIssueLookupData? Data);

    private sealed record LinearIssueLookupData(
        [property: JsonPropertyName("issue")] LinearIssueDescription? Issue);

    private sealed record LinearIssueDescription(
        [property: JsonPropertyName("id")] string Id,
        [property: JsonPropertyName("description")] string? Description);
}
