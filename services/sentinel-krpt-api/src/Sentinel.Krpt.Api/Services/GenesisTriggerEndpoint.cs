using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Sentinel.Krpt.Api.Models;

namespace Sentinel.Krpt.Api.Services;

/// <summary>
/// POST /api/genesis/trigger — KRPT genesis trigger ingress for the
/// korenet-genesis-execute Logic App. Validates the shared
/// X-Webhook-Signature HMAC (fail-closed), audits the trigger as a KRPT
/// event, and dispatches the RECONCILE phase to the genesis-reconcile
/// planner webhook. Execution itself stays behind that pipeline's own
/// kill-switch / human-ack gates — this endpoint never moves money.
/// </summary>
public static class GenesisTriggerEndpoint
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        PropertyNameCaseInsensitive = true
    };

    public static void Map(WebApplication app)
    {
        app.MapPost("/api/genesis/trigger", async (
            HttpRequest httpRequest,
            IKrptIngestStore store,
            IHttpClientFactory httpClientFactory,
            ILogger<Program> logger,
            CancellationToken ct) =>
        {
            var webhookSecret = Environment.GetEnvironmentVariable("GENESIS_WEBHOOK_SECRET");
            if (string.IsNullOrEmpty(webhookSecret))
            {
                logger.LogError("GENESIS_WEBHOOK_SECRET is not configured; rejecting genesis trigger");
                return Results.Json(
                    new { error = "Webhook signature secret not configured", code = "SIGNATURE_NOT_CONFIGURED" },
                    statusCode: StatusCodes.Status401Unauthorized);
            }

            httpRequest.EnableBuffering();
            string rawBody;
            using (var reader = new StreamReader(httpRequest.Body, leaveOpen: true))
            {
                rawBody = await reader.ReadToEndAsync(ct);
            }
            httpRequest.Body.Position = 0;

            var signature = httpRequest.Headers["X-Webhook-Signature"].ToString();
            if (string.IsNullOrWhiteSpace(signature))
            {
                return Results.Json(
                    new { error = "Missing X-Webhook-Signature header", code = "MISSING_SIGNATURE" },
                    statusCode: StatusCodes.Status401Unauthorized);
            }

            if (!VerifySignature(rawBody, signature, webhookSecret))
            {
                logger.LogWarning("Rejected genesis trigger with invalid webhook signature");
                return Results.Json(
                    new { error = "Invalid webhook signature", code = "INVALID_SIGNATURE" },
                    statusCode: StatusCodes.Status401Unauthorized);
            }

            GenesisTriggerRequest? trigger;
            try
            {
                trigger = JsonSerializer.Deserialize<GenesisTriggerRequest>(rawBody, JsonOptions);
            }
            catch (JsonException)
            {
                return Results.BadRequest(new { error = "Invalid JSON payload", code = "JSON_PARSE_ERROR" });
            }

            if (trigger is null)
            {
                return Results.BadRequest(new { error = "Invalid payload", code = "INVALID_PAYLOAD" });
            }

            var runId = string.IsNullOrWhiteSpace(trigger.RunId)
                ? $"GENESIS-{DateTime.UtcNow:yyyyMMddHHmmss}"
                : trigger.RunId!;
            var phase = string.IsNullOrWhiteSpace(trigger.Phase)
                ? "RECONCILE"
                : trigger.Phase!.Trim().ToUpperInvariant();

            try
            {
                await store.AddAsync(new KrptEvent
                {
                    Id = Guid.Empty,
                    Name = $"KRPT.GENESIS.TRIGGER.{phase}",
                    Severity = "critical",
                    RaisedAtUtc = trigger.Timestamp ?? DateTime.UtcNow,
                    SourceSystem = "korenet-genesis-execute-la",
                    PayloadJson = rawBody,
                    IngestedAtUtc = DateTime.UtcNow
                }, ct);
            }
            catch (Exception ex)
            {
                logger.LogWarning(ex, "KRPT audit ingest failed for genesis trigger {RunId}", runId);
            }

            if (!string.Equals(phase, "RECONCILE", StringComparison.Ordinal))
            {
                return Results.Json(new
                {
                    error = $"Phase '{phase}' has no live dispatcher",
                    code = "PHASE_DISPATCH_UNAVAILABLE",
                    supportedPhases = new[] { "RECONCILE" }
                }, statusCode: StatusCodes.Status501NotImplemented);
            }

            var isExecute = trigger.Execute && !trigger.DryRun;
            var downstreamBody = JsonSerializer.Serialize(new
            {
                webhookId = trigger.TriggerId ?? $"KRPT-GENESIS-{runId}",
                timestamp = trigger.Timestamp ?? DateTime.UtcNow,
                request = new
                {
                    environment = "prod",
                    targetScope = new { type = 0 },
                    mode = isExecute ? 1 : 0,
                    requireHumanAck = isExecute,
                    notifyOps = true,
                    maxBatchSize = 250,
                    correlationId = runId
                },
                callbackUrl = (string?)null
            }, JsonOptions);

            var downstreamBase = (Environment.GetEnvironmentVariable("GENESIS_RECONCILE_URL")
                ?? "http://genesis-reconcile").TrimEnd('/');

            var client = httpClientFactory.CreateClient();
            using var forward = new HttpRequestMessage(
                HttpMethod.Post,
                $"{downstreamBase}/api/genesis/reconcile/webhook");
            forward.Content = new StringContent(downstreamBody, Encoding.UTF8, "application/json");
            forward.Headers.TryAddWithoutValidation(
                "X-Webhook-Signature", ComputeSignature(downstreamBody, webhookSecret));

            HttpResponseMessage downstream;
            try
            {
                downstream = await client.SendAsync(forward, ct);
            }
            catch (Exception ex)
            {
                logger.LogError(ex, "Genesis reconcile dispatch failed for run {RunId}", runId);
                return Results.Json(
                    new { error = "Genesis reconcile dispatch failed", code = "DISPATCH_FAILED", runId },
                    statusCode: StatusCodes.Status502BadGateway);
            }

            var downstreamText = await downstream.Content.ReadAsStringAsync(ct);
            if (!downstream.IsSuccessStatusCode)
            {
                logger.LogWarning(
                    "Genesis reconcile dispatch rejected for run {RunId}: {Status} {Body}",
                    runId, (int)downstream.StatusCode, downstreamText);
                return Results.Json(new
                {
                    error = "Genesis reconcile dispatch rejected",
                    code = "DISPATCH_REJECTED",
                    runId,
                    downstreamStatus = (int)downstream.StatusCode,
                    downstream = downstreamText
                }, statusCode: StatusCodes.Status502BadGateway);
            }

            logger.LogInformation(
                "Genesis trigger dispatched: run {RunId}, phase {Phase}, actor {Actor}, execute {Execute}",
                runId, phase, trigger.Actor, isExecute);

            return Results.Json(new
            {
                status = "EXECUTION_STARTED",
                runId,
                phase,
                triggerId = trigger.TriggerId,
                actor = trigger.Actor,
                mode = isExecute ? "EXECUTE" : "DRY_RUN",
                dispatchedTo = "genesis-reconcile",
                dispatchedAt = DateTime.UtcNow
            }, statusCode: StatusCodes.Status202Accepted);
        });
    }

    internal static string ComputeSignature(string payload, string secret)
    {
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        return $"sha256={Convert.ToHexString(hash).ToLowerInvariant()}";
    }

    internal static bool VerifySignature(string payload, string signature, string secret)
    {
        var expected = ComputeSignature(payload, secret);
        var provided = signature.StartsWith("sha256=", StringComparison.OrdinalIgnoreCase)
            ? $"sha256={signature["sha256=".Length..].ToLowerInvariant()}"
            : $"sha256={signature.ToLowerInvariant()}";
        return expected.Length == provided.Length &&
               CryptographicOperations.FixedTimeEquals(
                   Encoding.ASCII.GetBytes(expected),
                   Encoding.ASCII.GetBytes(provided));
    }
}
