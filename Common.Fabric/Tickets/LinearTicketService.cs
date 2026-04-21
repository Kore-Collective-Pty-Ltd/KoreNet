using System.Collections.Concurrent;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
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
/// is held in an in-memory map keyed by Linear issue id. The webhook
/// receiver looks up the thread when Linear sends an update so the reply
/// lands back in the same channel conversation.
/// </summary>
public sealed class LinearTicketService : ILinearTicketService
{
    private const string DefaultEndpoint = "https://api.linear.app/graphql";
    private const string ApiKeyEnvVar = "LINEAR_KORENET_TICKET_BOT_API_KEY";

    private readonly HttpClient _http;
    private readonly ILogger<LinearTicketService> _logger;
    private readonly IConfiguration _configuration;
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
        var apiKey = Environment.GetEnvironmentVariable(ApiKeyEnvVar);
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

        var input = new Dictionary<string, object?>
        {
            ["teamId"] = teamId,
            ["title"] = request.Title,
            ["description"] = request.Description,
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
        // Linear personal API keys (prefix "lin_api_") must be sent as the raw
        // Authorization header value with no scheme. Using the "Bearer" scheme
        // causes Linear to explicitly reject the request with:
        //   "It looks like you're trying to use an API key as a Bearer token.
        //    Remove the Bearer prefix from the Authorization header."
        // TryAddWithoutValidation bypasses .NET's auth-header parser, which
        // would otherwise treat the underscore-bearing token as an invalid
        // auth scheme when assigned via Headers.Authorization.
        httpRequest.Headers.TryAddWithoutValidation("Authorization", apiKey);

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
    public Task<TeamsThreadReference?> GetTeamsThreadForIssueAsync(
        string linearIssueId,
        CancellationToken cancellationToken = default)
    {
        _threadByIssue.TryGetValue(linearIssueId, out var thread);
        return Task.FromResult(thread);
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
}
