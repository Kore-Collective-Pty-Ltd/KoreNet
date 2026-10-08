using System.Text.Json;
using Sentinel.Krpt.Api.Models;

namespace Sentinel.Krpt.Api.Services;

/// <summary>
/// POST /api/v1/krpt/events — public KRPT event ingress on api.korenet.cloud.
/// Callers (e.g. treasury-genesis-enforcer Logic App) authenticate with the
/// shared X-Webhook-Signature HMAC; events land in the KRPT ingest store.
/// Fail-closed: missing/invalid signature -> 401, missing secret -> 401.
/// </summary>
public static class KrptEventsEndpoint
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true
    };

    public static void Map(WebApplication app)
    {
        app.MapPost("/api/v1/krpt/events", async (
            HttpRequest httpRequest,
            IKrptIngestStore store,
            ILogger<Program> logger,
            CancellationToken ct) =>
        {
            var webhookSecret = Environment.GetEnvironmentVariable("GENESIS_WEBHOOK_SECRET");
            if (string.IsNullOrEmpty(webhookSecret))
            {
                logger.LogError("GENESIS_WEBHOOK_SECRET is not configured; rejecting krpt event");
                return Results.Json(
                    new { error = "Webhook signature secret not configured", code = "SIGNATURE_NOT_CONFIGURED" },
                    statusCode: StatusCodes.Status401Unauthorized);
            }

            string rawBody;
            using (var reader = new StreamReader(httpRequest.Body, leaveOpen: true))
            {
                rawBody = await reader.ReadToEndAsync(ct);
            }

            var signature = httpRequest.Headers["X-Webhook-Signature"].ToString();
            if (string.IsNullOrWhiteSpace(signature))
            {
                return Results.Json(
                    new { error = "Missing X-Webhook-Signature header", code = "MISSING_SIGNATURE" },
                    statusCode: StatusCodes.Status401Unauthorized);
            }

            if (!GenesisTriggerEndpoint.VerifySignature(rawBody, signature, webhookSecret))
            {
                logger.LogWarning("Rejected krpt event with invalid webhook signature");
                return Results.Json(
                    new { error = "Invalid webhook signature", code = "INVALID_SIGNATURE" },
                    statusCode: StatusCodes.Status401Unauthorized);
            }

            using var doc = JsonDocument.Parse(rawBody.Length > 0 ? rawBody : "{}");
            var root = doc.RootElement;

            string GetString(params string[] names)
            {
                foreach (var name in names)
                {
                    if (root.TryGetProperty(name, out var el) && el.ValueKind == JsonValueKind.String)
                    {
                        return el.GetString() ?? string.Empty;
                    }
                }
                return string.Empty;
            }

            DateTime raisedAt = DateTime.UtcNow;
            var ts = GetString("timestamp", "raisedAtUtc");
            if (!string.IsNullOrEmpty(ts) && DateTimeOffset.TryParse(ts, out var parsed))
            {
                raisedAt = parsed.UtcDateTime;
            }

            var name = GetString("eventType", "name", "eventName");
            if (string.IsNullOrEmpty(name))
            {
                return Results.BadRequest(new { error = "Missing eventType/name", code = "INVALID_PAYLOAD" });
            }

            var severity = GetString("severity");
            if (string.IsNullOrEmpty(severity))
            {
                severity = "info";
            }

            var evt = new KrptEvent
            {
                Id = Guid.Empty,
                Name = name,
                Severity = severity,
                RaisedAtUtc = raisedAt,
                SourceSystem = GetString("sourceSystem", "source") is { Length: > 0 } s ? s : "api.korenet.cloud/krpt-events",
                PayloadJson = rawBody,
                IngestedAtUtc = DateTime.UtcNow
            };

            try
            {
                await store.AddAsync(evt, ct);
            }
            catch (Exception ex)
            {
                logger.LogError(ex, "KRPT ingest failed for event {Name}", name);
                return Results.Json(
                    new { error = "Ingest store failure", code = "INGEST_FAILED" },
                    statusCode: StatusCodes.Status500InternalServerError);
            }

            return Results.Json(new
            {
                status = "ingested",
                eventType = evt.Name,
                correlationId = GetString("correlationId", "correlation_id"),
                receivedAt = evt.IngestedAtUtc
            }, statusCode: StatusCodes.Status202Accepted);
        });
    }
}
