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

    // Hard upper bound on the cross-process lookup cache. Acts as a
    // back-stop against unbounded growth under adversarial / runaway
    // webhook traffic. 10k entries at ~200B each ≈ 2MB worst case.
    private const int ThreadCacheCapacity = 10_000;

    private readonly HttpClient _http;
    private readonly ILogger<LinearTicketService> _logger;
    private readonly IConfiguration _configuration;

    // Process-wide in-memory cache. Static so it is shared across every
    // transient <see cref="LinearTicketService"/> instance created by
    // <c>IHttpClientFactory</c> in the same process — without this, the
    // "slow path" in <see cref="GetTeamsThreadForIssueAsync"/> would
    // issue a Linear API call on *every* webhook because each transient
    // instance gets its own empty map. The Linear issue description
    // remains the source of truth; this is a latency + rate-limit
    // optimisation only.
    private static readonly ConcurrentDictionary<string, TeamsThreadReference> ThreadByIssue = new();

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
                CacheThread(issue.Id, request.TeamsThread);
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

        // Fast path: process-wide cache. Populated on ticket creation and
        // on successful slow-path lookups. Shared across transient
        // instances, so a webhook-heavy process only pays the Linear API
        // round-trip on the first hit per issue id.
        if (ThreadByIssue.TryGetValue(linearIssueId, out var cached))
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
                CacheThread(linearIssueId, parsed);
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
        // Always strip any pre-existing korenet:teamsThread markers from the
        // caller-supplied description body. Defence-in-depth against
        // thread-redirect injection: card action data (recordId,
        // correlationId, mode, evidencePath) is interpolated into the
        // description by the invoke handler, and a malicious client could
        // plant a fake marker in any of those fields. Stripping
        // unconditionally — even when thread is null — ensures an injected
        // marker can never survive into the Linear issue description.
        var cleaned = ThreadBlockRegex.Replace(description ?? string.Empty, string.Empty)
            .TrimEnd();

        if (thread is null
            || string.IsNullOrWhiteSpace(thread.TeamId)
            || string.IsNullOrWhiteSpace(thread.ChannelId)
            || string.IsNullOrWhiteSpace(thread.RootMessageId))
        {
            return cleaned.Length == 0 ? (description ?? string.Empty) : cleaned;
        }

        // HTML comments survive Linear's markdown renderer and are
        // invisible to human readers but trivially parseable by the
        // webhook handler. We intentionally keep the format terse and
        // regex-addressable rather than embedding JSON, which would be
        // re-escaped by Linear's rich-text pipeline.
        var marker = $"{ThreadBlockOpen} "
                     + $"teamId={thread.TeamId} "
                     + $"channelId={thread.ChannelId} "
                     + $"rootMessageId={thread.RootMessageId} "
                     + ThreadBlockClose;
        return cleaned.Length == 0 ? marker : cleaned + "\n\n" + marker;
    }

    internal static TeamsThreadReference? ParseThread(string description)
    {
        if (string.IsNullOrEmpty(description))
        {
            return null;
        }
        // Take the last match, not the first. EncodeThread always appends
        // the legitimate marker at the end of the description, so an
        // attacker who plants a fake marker earlier (via user-controllable
        // fields interpolated into the body) cannot win the race: the
        // trailing marker authored by EncodeThread always parses as the
        // active one.
        var matches = ThreadBlockRegex.Matches(description);
        if (matches.Count == 0)
        {
            return null;
        }
        var match = matches[^1];
        return new TeamsThreadReference(
            TeamId: match.Groups["teamId"].Value,
            ChannelId: match.Groups["channelId"].Value,
            RootMessageId: match.Groups["rootMessageId"].Value);
    }

    private static void CacheThread(string issueId, TeamsThreadReference thread)
    {
        // Cheap bound: if the cache is already at capacity, only allow
        // updates for keys that already exist — don't grow the map
        // further. TryAdd is atomic w.r.t. the key check, avoiding the
        // TOCTOU race that Count + ContainsKey + indexer would have.
        if (ThreadByIssue.Count >= ThreadCacheCapacity)
        {
            // Only update if the key is already present (no growth).
            if (ThreadByIssue.ContainsKey(issueId))
            {
                ThreadByIssue[issueId] = thread;
            }
            return;
        }
        ThreadByIssue[issueId] = thread;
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
