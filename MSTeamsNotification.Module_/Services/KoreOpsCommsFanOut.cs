using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>A single Teams channel target for a KoreOps Comms fan-out.</summary>
public sealed record KoreOpsCommsChannelTarget(
    [property: JsonPropertyName("teamId")] string TeamId,
    [property: JsonPropertyName("channelId")] string ChannelId);

/// <summary>
/// Inbound webhook payload. Supply the Adaptive Card either as a JSON object
/// (<see cref="Card"/>) or a raw JSON string (<see cref="CardJson"/>). Targets
/// may be given explicitly, by named <see cref="Group"/>, or omitted to fall
/// back to the configured default channel.
/// </summary>
public sealed record KoreOpsCommsWebhookRequest
{
    [JsonPropertyName("card")]
    public JsonElement? Card { get; init; }

    [JsonPropertyName("cardJson")]
    public string? CardJson { get; init; }

    [JsonPropertyName("summary")]
    public string? Summary { get; init; }

    [JsonPropertyName("correlationId")]
    public string? CorrelationId { get; init; }

    [JsonPropertyName("targets")]
    public List<KoreOpsCommsChannelTarget>? Targets { get; init; }

    [JsonPropertyName("group")]
    public string? Group { get; init; }
}

/// <summary>Per-target outcome returned from a fan-out.</summary>
public sealed record KoreOpsCommsFanOutItem(
    string TeamId,
    string ChannelId,
    bool Sent,
    int StatusCode,
    string? MessageId,
    string? Detail);

/// <summary>
/// Resolves the effective set of Teams channel targets for a fan-out from the
/// request plus configuration. Named groups are read from config
/// <c>KoreOpsComms:FanOut:Groups:{group}</c> (a JSON array of
/// <c>{ "teamId": "..", "channelId": ".." }</c>) or env
/// <c>KOREOPS_COMMS_FANOUT_{GROUP}</c>. When neither explicit targets nor a
/// group is supplied, the configured default channel is used.
/// </summary>
public sealed class KoreOpsCommsFanOutResolver
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
    };

    private readonly IConfiguration _configuration;
    private readonly ILogger<KoreOpsCommsFanOutResolver> _logger;

    public KoreOpsCommsFanOutResolver(
        IConfiguration configuration,
        ILogger<KoreOpsCommsFanOutResolver> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public IReadOnlyList<KoreOpsCommsChannelTarget> Resolve(KoreOpsCommsWebhookRequest request)
    {
        var targets = new List<KoreOpsCommsChannelTarget>();

        if (request.Targets is { Count: > 0 })
        {
            targets.AddRange(request.Targets);
        }

        if (!string.IsNullOrWhiteSpace(request.Group))
        {
            targets.AddRange(ResolveGroup(request.Group));
        }

        if (targets.Count == 0)
        {
            var defaultTarget = ResolveDefault();
            if (defaultTarget is not null)
            {
                targets.Add(defaultTarget);
            }
        }

        // De-duplicate identical team/channel pairs so a channel present in
        // both the explicit list and a group is only posted to once.
        return targets
            .Where(t => !string.IsNullOrWhiteSpace(t.TeamId) && !string.IsNullOrWhiteSpace(t.ChannelId))
            .GroupBy(t => $"{t.TeamId}|{t.ChannelId}", StringComparer.OrdinalIgnoreCase)
            .Select(g => g.First())
            .ToList();
    }

    private IReadOnlyList<KoreOpsCommsChannelTarget> ResolveGroup(string group)
    {
        var raw = _configuration[$"KoreOpsComms:FanOut:Groups:{group}"]
            ?? Environment.GetEnvironmentVariable(
                $"KOREOPS_COMMS_FANOUT_{group.ToUpperInvariant().Replace('-', '_')}");
        if (string.IsNullOrWhiteSpace(raw))
        {
            _logger.LogWarning("KoreOps Comms fan-out group '{Group}' is not configured", group);
            return Array.Empty<KoreOpsCommsChannelTarget>();
        }

        try
        {
            return JsonSerializer.Deserialize<List<KoreOpsCommsChannelTarget>>(raw, JsonOptions)
                ?? new List<KoreOpsCommsChannelTarget>();
        }
        catch (JsonException ex)
        {
            _logger.LogError(ex, "KoreOps Comms fan-out group '{Group}' has invalid JSON", group);
            return Array.Empty<KoreOpsCommsChannelTarget>();
        }
    }

    private KoreOpsCommsChannelTarget? ResolveDefault()
    {
        var teamId = _configuration["KoreOpsComms:DefaultTeamId"]
            ?? Environment.GetEnvironmentVariable("KOREOPS_COMMS_DEFAULT_TEAM_ID")
            ?? _configuration["Teams:TeamId"]
            ?? Environment.GetEnvironmentVariable("TEAMS_TEAM_ID");
        var channelId = _configuration["KoreOpsComms:DefaultChannelId"]
            ?? Environment.GetEnvironmentVariable("KOREOPS_COMMS_DEFAULT_CHANNEL_ID")
            ?? _configuration["Teams:ChannelId"]
            ?? Environment.GetEnvironmentVariable("TEAMS_CHANNEL_ID");

        return !string.IsNullOrWhiteSpace(teamId) && !string.IsNullOrWhiteSpace(channelId)
            ? new KoreOpsCommsChannelTarget(teamId, channelId)
            : null;
    }
}
