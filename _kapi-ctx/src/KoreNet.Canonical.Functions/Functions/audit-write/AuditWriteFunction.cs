using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Audit;

/// <summary>
/// Appends an audit entry to the store and emits the audit event. Audit entries are append-only:
/// a write never updates or deletes a prior record.
/// </summary>
public sealed class AuditWriteFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "audit-write";

    private const string Kind = "audit-entry";

    private static readonly string[] Categories =
        ["operational", "security", "compliance", "financial", "governance"];

    [Function("audit-write")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/audit-write")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var category = Require(body, "category").ToLowerInvariant();
            if (!Categories.Contains(category))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_CATEGORY", new { category, declared = Categories });
            }

            var action = Require(body, "action");
            var actor = Require(body, "actor");
            var id = $"audit-{Guid.NewGuid():N}";
            await Store.PutAsync(Kind, id, Record(id,
                ("category", category), ("action", action), ("actor", actor),
                ("subjectId", Str(body, "subjectId")), ("detail", Str(body, "detail")),
                ("correlationId", ctx.CorrelationId), ("causationId", ctx.CausationId),
                ("recordedUtc", ctx.ReceivedUtc)), ct);

            await Events.PublishAsync("korenet.canonical.audit.written", new
            {
                correlationId = ctx.CorrelationId,
                causationId = ctx.CausationId,
                auditId = id,
                category,
                action,
                actor,
                recordedUtc = ctx.ReceivedUtc,
            }, ct);

            return CanonicalOutcome.Ok("AUDIT_WRITTEN", new { auditId = id, category });
        }, ct);
}
