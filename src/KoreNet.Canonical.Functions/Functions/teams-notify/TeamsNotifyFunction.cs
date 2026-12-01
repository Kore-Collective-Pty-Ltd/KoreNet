using System.Text;
using System.Text.Json;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Teams;

/// <summary>
/// Posts a structured alert to the configured Teams workflows webhook. With no webhook
/// configured the function refuses rather than pretending the alert was delivered.
/// </summary>
public sealed class TeamsNotifyFunction(
    ICanonicalEventSink events, ICanonicalRecordStore store, IHttpClientFactory http)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "teams-notify";

    private static readonly string[] Severities = ["info", "low", "medium", "high", "critical"];

    [Function("teams-notify")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/teams-notify")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var severity = (Str(body, "severity") ?? "info").ToLowerInvariant();
            if (!Severities.Contains(severity))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_SEVERITY", new { severity, declared = Severities });
            }

            var title = Require(body, "title");
            var message = Require(body, "message");

            var webhook = Environment.GetEnvironmentVariable("TEAMS_OPS_WEBHOOK_URL");
            if (string.IsNullOrWhiteSpace(webhook))
            {
                return CanonicalOutcome.Refuse("TEAMS_WEBHOOK_NOT_CONFIGURED",
                    new { title, severity, delivered = false });
            }

            var card = JsonSerializer.Serialize(new
            {
                type = "message",
                attachments = new[]
                {
                    new
                    {
                        contentType = "application/vnd.microsoft.card.adaptive",
                        content = new
                        {
                            type = "AdaptiveCard",
                            version = "1.5",
                            body = new object[]
                            {
                                new { type = "TextBlock", text = title, weight = "Bolder", size = "Medium" },
                                new { type = "TextBlock", text = message, wrap = true },
                                new
                                {
                                    type = "FactSet",
                                    facts = new[]
                                    {
                                        new { title = "severity", value = severity },
                                        new { title = "correlationId", value = ctx.CorrelationId },
                                    },
                                },
                            },
                        },
                    },
                },
            });

            using var request = new HttpRequestMessage(HttpMethod.Post, webhook)
            {
                Content = new StringContent(card, Encoding.UTF8, "application/json"),
            };
            using var response = await http.CreateClient("teams").SendAsync(request, ct);
            if (!response.IsSuccessStatusCode)
            {
                return CanonicalOutcome.Refuse("TEAMS_DELIVERY_FAILED",
                    new { statusCode = (int)response.StatusCode, delivered = false });
            }

            return CanonicalOutcome.Ok("TEAMS_NOTIFIED", new { title, severity, delivered = true });
        }, ct);
}
