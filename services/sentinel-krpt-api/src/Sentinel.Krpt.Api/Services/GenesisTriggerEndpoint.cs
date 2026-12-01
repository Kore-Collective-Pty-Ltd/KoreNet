using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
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

    // Phase -> Service Bus dispatch target per genesis-krpt-triggers ConfigMap.
    // RECONCILE is dispatched over HTTP to the genesis-reconcile planner webhook;
    // the remaining phases queue on their topic for the phase worker
    // (sentinel.genesis.{phase}.worker subscription).
    private static readonly Dictionary<string, string> PhaseTopics = new(StringComparer.Ordinal)
    {
        ["REPAIR"] = "korenet.genesis.repair",
        ["RESEND"] = "korenet.genesis.resend",
        ["REBROADCAST"] = "korenet.genesis.rebroadcast",
        ["CONFIRM_ACKS"] = "korenet.genesis.confirm"
    };

    private static readonly Dictionary<string, string> PhaseMessageTypes = new(StringComparer.Ordinal)
    {
        ["REPAIR"] = "KRPT.Sentinel.GenesisRepair.v1",
        ["RESEND"] = "KRPT.Sentinel.GenesisResend.v1",
        ["REBROADCAST"] = "KRPT.Sentinel.GenesisRebroadcast.v1",
        ["CONFIRM_ACKS"] = "KRPT.Sentinel.GenesisConfirmAcks.v1"
    };

    private static ServiceBusClient? _serviceBusClient;
    private static readonly object ServiceBusLock = new();

    private static ServiceBusClient? GetServiceBusClient()
    {
        var connectionString =
            Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING") ??
            Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING") ??
            Environment.GetEnvironmentVariable("ConnectionStrings__ServiceBus");
        if (string.IsNullOrEmpty(connectionString))
        {
            return null;
        }
        lock (ServiceBusLock)
        {
            return _serviceBusClient ??= new ServiceBusClient(connectionString);
        }
    }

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
                return await DispatchPhaseToTopic(
                    trigger, runId, phase, rawBody, webhookSecret, logger, ct);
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

    /// <summary>
    /// Publishes the signed phase trigger envelope to the phase's Service Bus
    /// topic. The message queues on the phase worker subscription; execution
    /// stays behind that pipeline's kill-switch / ack gates — this endpoint
    /// never moves money.
    /// </summary>
    private static async Task<IResult> DispatchPhaseToTopic(
        GenesisTriggerRequest trigger,
        string runId,
        string phase,
        string rawBody,
        string webhookSecret,
        ILogger logger,
        CancellationToken ct)
    {
        if (!PhaseTopics.TryGetValue(phase, out var topic))
        {
            return Results.Json(new
            {
                error = $"Phase '{phase}' has no live dispatcher",
                code = "PHASE_DISPATCH_UNAVAILABLE",
                supportedPhases = new[] { "RECONCILE" }.Concat(PhaseTopics.Keys).ToArray()
            }, statusCode: StatusCodes.Status501NotImplemented);
        }

        var busClient = GetServiceBusClient();
        if (busClient is null)
        {
            logger.LogError("Service Bus connection string not configured; cannot dispatch phase {Phase}", phase);
            return Results.Json(new
            {
                error = "Service Bus dispatch not configured",
                code = "DISPATCH_NOT_CONFIGURED",
                runId,
                phase
            }, statusCode: StatusCodes.Status503ServiceUnavailable);
        }

        var envelope = JsonSerializer.Serialize(new
        {
            triggerId = trigger.TriggerId ?? $"KRPT-GENESIS-{runId}",
            type = PhaseMessageTypes[phase],
            runId,
            phase,
            actor = trigger.Actor,
            dryRun = trigger.DryRun,
            execute = trigger.Execute,
            timestamp = trigger.Timestamp ?? DateTime.UtcNow,
            signature = ComputeSignature(rawBody, webhookSecret)
        }, JsonOptions);

        var message = new ServiceBusMessage(envelope)
        {
            MessageId = $"{runId}-{phase}",
            Subject = PhaseMessageTypes[phase],
            CorrelationId = runId
        };
        message.ApplicationProperties["phase"] = phase;
        message.ApplicationProperties["actor"] = trigger.Actor ?? string.Empty;

        try
        {
            await using var sender = busClient.CreateSender(topic);
            await sender.SendMessageAsync(message, ct);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Genesis phase dispatch failed for run {RunId} phase {Phase}", runId, phase);
            return Results.Json(new
            {
                error = "Genesis phase dispatch failed",
                code = "DISPATCH_FAILED",
                runId,
                phase
            }, statusCode: StatusCodes.Status502BadGateway);
        }

        logger.LogInformation(
            "Genesis phase queued: run {RunId}, phase {Phase}, actor {Actor}, topic {Topic}",
            runId, phase, trigger.Actor, topic);

        return Results.Json(new
        {
            status = "QUEUED",
            runId,
            phase,
            triggerId = trigger.TriggerId,
            actor = trigger.Actor,
            mode = trigger.Execute && !trigger.DryRun ? "EXECUTE" : "DRY_RUN",
            dispatchedTo = topic,
            dispatchedAt = DateTime.UtcNow
        }, statusCode: StatusCodes.Status202Accepted);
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
