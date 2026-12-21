using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using System.Net.Http.Json;
using System.Text.Json;

namespace KoreNet.Common.Eventing;

public sealed class TeamsNotifierOptions
{
    public string WebhookUrl { get; set; } = string.Empty;
    /// <summary>Map error-code prefix -> Teams channel webhook URL override.</summary>
    public Dictionary<string, string> ChannelOverrides { get; set; } = [];
}

/// <summary>
/// Routes ErrorEvents to correct Teams channel via incoming webhook (Graph or Power Automate).
/// Teams notification failures are logged but never re-thrown — they must not cascade.
/// </summary>
public sealed class TeamsNotifier : ITeamsNotifier
{
    private readonly HttpClient _http;
    private readonly TeamsNotifierOptions _opts;
    private readonly ILogger<TeamsNotifier> _log;
    private static readonly JsonSerializerOptions _json = new(JsonSerializerDefaults.Web);

    public TeamsNotifier(
        HttpClient http,
        IOptions<TeamsNotifierOptions> opts,
        ILogger<TeamsNotifier> log)
    {
        _http = http;
        _opts = opts.Value;
        _log  = log;
    }

    public async Task NotifyAsync(ErrorEvent error, CancellationToken ct = default)
    {
        var url = ResolveWebhookUrl(error.ErrorCode);
        if (string.IsNullOrEmpty(url))
        {
            _log.LogWarning("No Teams webhook configured for error {ErrorCode}", error.ErrorCode);
            return;
        }

        var card = BuildAdaptiveCard(error);
        try
        {
            var response = await _http.PostAsJsonAsync(url, card, _json, ct);
            if (!response.IsSuccessStatusCode)
            {
                _log.LogWarning(
                    "Teams notification returned {StatusCode} for error {ErrorCode}",
                    (int)response.StatusCode, error.ErrorCode);
            }
        }
        catch (Exception ex)
        {
            // Notification failure must never propagate
            _log.LogWarning(ex, "Teams notification failed for error {ErrorCode}", error.ErrorCode);
        }
    }

    private string ResolveWebhookUrl(string errorCode)
    {
        // Check channel overrides by prefix
        foreach (var (prefix, url) in _opts.ChannelOverrides)
        {
            if (errorCode.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
                return url;
        }
        return _opts.WebhookUrl;
    }

    private static object BuildAdaptiveCard(ErrorEvent error) => new
    {
        type = "message",
        attachments = new[]
        {
            new
            {
                contentType = "application/vnd.microsoft.card.adaptive",
                content = new
                {
                    type    = "AdaptiveCard",
                    version = "1.4",
                    body    = new object[]
                    {
                        new { type = "TextBlock", text = $"🚨 KoreNet Error: {error.ErrorCode}", weight = "Bolder", size = "Large", color = "Attention" },
                        new { type = "FactSet", facts = new[]
                            {
                                new { title = "Component",     value = error.Component },
                                new { title = "Severity",      value = error.Severity.ToString() },
                                new { title = "CorrelationId", value = error.CorrelationId ?? "—" },
                                new { title = "TxId",          value = error.TxId          ?? "—" },
                                new { title = "RouteId",       value = error.RouteDecisionId ?? "—" },
                                new { title = "OccurredAt",    value = error.OccurredAt.ToString("O") },
                            }
                        },
                        new { type = "TextBlock", text = error.Message, wrap = true }
                    }
                }
            }
        }
    };
}
