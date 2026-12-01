using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Shared;

/// <summary>Outcome of a canonical function. Accepted=false is a refusal, not an error.</summary>
public sealed record CanonicalOutcome(bool Accepted, string Status, object? Detail = null)
{
    public static CanonicalOutcome Ok(string status, object? detail = null) => new(true, status, detail);

    public static CanonicalOutcome Refuse(string status, object? detail = null) => new(false, status, detail);
}

/// <summary>Fail-closed refusal thrown by function logic; becomes a refused outcome + event.</summary>
public sealed class CanonicalRefusalException(string status) : Exception(status)
{
    public string Status { get; } = status;
}

public sealed record CanonicalContext(
    string Function, string CorrelationId, string CausationId, DateTimeOffset ReceivedUtc);

/// <summary>
/// Shared envelope for every canonical function family. Reads the JSON body, derives
/// correlation/causation, invokes the family logic, emits a completed/refused event and
/// returns the structured response. No function performs financial execution, deployment,
/// signing or channel mutation - they record, validate, route and propose.
/// </summary>
public abstract class CanonicalFunctionBase(ICanonicalEventSink events, ICanonicalRecordStore store)
{
    /// <summary>Canonical hyphenated family name, e.g. "agent-command-router".</summary>
    protected abstract string Family { get; }

    protected ICanonicalRecordStore Store => store;

    protected ICanonicalEventSink Events => events;

    protected async Task<HttpResponseData> RunAsync(
        HttpRequestData req,
        Func<JsonObject, CanonicalContext, Task<CanonicalOutcome>> logic,
        CancellationToken ct = default)
    {
        var correlationId = req.Headers.TryGetValues("X-Correlation-Id", out var corr)
            && corr.FirstOrDefault() is { Length: > 0 } supplied
                ? supplied
                : Guid.NewGuid().ToString();
        var causationId = req.Headers.TryGetValues("X-Causation-Id", out var caus)
            && caus.FirstOrDefault() is { Length: > 0 } caused
                ? caused
                : correlationId;
        var ctx = new CanonicalContext(Family, correlationId, causationId, DateTimeOffset.UtcNow);

        JsonObject body;
        try
        {
            body = await JsonSerializer.DeserializeAsync<JsonObject>(req.Body, cancellationToken: ct)
                ?? new JsonObject();
        }
        catch (JsonException)
        {
            return await RespondAsync(req, ctx, CanonicalOutcome.Refuse("INVALID_JSON"), HttpStatusCode.BadRequest, ct);
        }

        CanonicalOutcome outcome;
        try
        {
            outcome = await logic(body, ctx);
        }
        catch (CanonicalRefusalException refusal)
        {
            outcome = CanonicalOutcome.Refuse(refusal.Status);
        }

        await PublishOutcomeAsync(ctx, outcome, ct);
        return await RespondAsync(req, ctx, outcome, outcome.Accepted ? HttpStatusCode.OK : HttpStatusCode.UnprocessableEntity, ct);
    }

    private async Task PublishOutcomeAsync(CanonicalContext ctx, CanonicalOutcome outcome, CancellationToken ct)
    {
        var eventType = $"korenet.canonical.{ctx.Function}.{(outcome.Accepted ? "completed" : "refused")}";
        try
        {
            await events.PublishAsync(eventType, new
            {
                eventType,
                correlationId = ctx.CorrelationId,
                causationId = ctx.CausationId,
                function = ctx.Function,
                status = outcome.Status,
                detail = outcome.Detail,
                timestampUtc = ctx.ReceivedUtc,
                executionByHandler = false,
            }, ct).WaitAsync(TimeSpan.FromSeconds(45), ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception ex)
        {
            // Audit delivery uncertainty is itself an error: fail closed rather than let a
            // decision exist with no event on the bus.
            throw new InvalidOperationException(
                $"Canonical event delivery unconfirmed for '{ctx.Function}'.", ex);
        }
    }

    private static async Task<HttpResponseData> RespondAsync(
        HttpRequestData req, CanonicalContext ctx, CanonicalOutcome outcome, HttpStatusCode code, CancellationToken ct)
    {
        var response = req.CreateResponse(code);
        response.Headers.Add("X-Correlation-Id", ctx.CorrelationId);
        await response.WriteAsJsonAsync(new
        {
            function = ctx.Function,
            status = outcome.Status,
            accepted = outcome.Accepted,
            correlationId = ctx.CorrelationId,
            causationId = ctx.CausationId,
            detail = outcome.Detail,
            timestampUtc = ctx.ReceivedUtc,
        }, cancellationToken: ct);
        return response;
    }

    // ---- body helpers ----

    protected static string? Str(JsonObject body, string name) =>
        body.TryGetPropertyValue(name, out var node) && node is JsonValue value
            ? value.GetValue<string>()
            : null;

    protected static string Require(JsonObject body, string name) =>
        Str(body, name) is { Length: > 0 } value
            ? value
            : throw new CanonicalRefusalException($"{name.ToUpperInvariant()}_MISSING");

    protected static string? Id(JsonObject body, params string[] names) =>
        names.Select(name => Str(body, name)).FirstOrDefault(v => !string.IsNullOrEmpty(v));

    protected static JsonObject? Obj(JsonObject body, string name) =>
        body.TryGetPropertyValue(name, out var node) ? node as JsonObject : null;

    protected static JsonArray? Arr(JsonObject body, string name) =>
        body.TryGetPropertyValue(name, out var node) ? node as JsonArray : null;

    protected static JsonObject Record(string id, params (string Key, object? Value)[] fields)
    {
        var record = new JsonObject { ["id"] = id };
        foreach (var (key, value) in fields)
        {
            record[key] = value switch
            {
                null => null,
                JsonNode node => node.DeepClone(),
                DateTimeOffset dto => dto,
                _ => JsonValue.Create(value),
            };
        }

        return record;
    }
}
