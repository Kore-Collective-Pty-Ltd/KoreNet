using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/krpt/system/healthcheck")]
[Authorize(Policy = "ZeroTrust")]
public sealed class KrptHealthController(
    KrptTriggerRegistry registry,
    KrptSystemHealthCheckHandler handler,
    KrptSystemReadinessHandler readiness,
    KrptSystemLivenessHandler liveness) : ControllerBase
{
    [HttpPost]
    public Task<ActionResult<KrptDispatchResult>> Check(CancellationToken ct) => DispatchCheck(handler, ct);

    [HttpPost("/api/krpt/system/readiness")]
    public Task<ActionResult<KrptDispatchResult>> Readiness(CancellationToken ct) => DispatchCheck(readiness, ct);

    [HttpPost("/api/krpt/system/liveness")]
    public Task<ActionResult<KrptDispatchResult>> Liveness(CancellationToken ct) => DispatchCheck(liveness, ct);

    [HttpPost("/api/krpt/system/degraded")]
    public Task<ActionResult<KrptDispatchResult>> Degraded(
        [FromServices] KrptSystemDegradedHandler degraded, CancellationToken ct) => DispatchCheck(degraded, ct);

    private async Task<ActionResult<KrptDispatchResult>> DispatchCheck(IKrptTriggerHandler selected, CancellationToken ct)
    {
        var correlationId = HttpContext.TraceIdentifier;
        var tenants = User.Identities.Where(identity => identity.IsAuthenticated)
            .SelectMany(identity => identity.FindAll("tenant")).Select(claim => claim.Value).ToArray();
        if (tenants.Length != 1 || string.IsNullOrWhiteSpace(tenants[0]))
            return Forbid();
        var spec = registry.Get(selected.TriggerId);
        // These probes are read-only assertions over an OBSERVE-declared trigger; a drifted catalog
        // mode must refuse rather than be forced back to Validate here.
        if (spec.IsGated || spec.Domain != "SYSTEM" || spec.Mode != KrptExecutionMode.Observe)
            return Problem(statusCode: 503, title: "Canonical health-check contract changed.");
        var envelope = new KrptEnvelope
        {
            TriggerId = spec.Id,
            KrptId = Guid.NewGuid().ToString(),
            CorrelationId = correlationId,
            CausationId = correlationId,
            IdempotencyKey = Guid.NewGuid().ToString(),
            Domain = spec.Domain,
            Kind = spec.Kind,
            Version = registry.SchemaVersion,
            Risk = spec.Risk,
            Authorization = spec.Authorization,
            Boundary = spec.Boundary,
            AuditClassification = spec.AuditClassification,
            DataClassification = spec.DataClassification,
            ExecutionMode = KrptExecutionMode.Validate,
            OrganizationId = tenants[0],
            CreatedAt = DateTimeOffset.UtcNow,
        };
        var dispatcher = new KrptDispatcher(registry, [selected]);
        return Ok(await dispatcher.DispatchAsync(envelope, ct: ct));
    }
}