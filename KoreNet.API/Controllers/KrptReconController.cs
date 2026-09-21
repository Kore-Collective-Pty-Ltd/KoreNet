using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

public sealed record KrptReconEvidence(
    string EntityId, string Currency, string Tolerance, string TolerancePolicyReference,
    ReconciliationSnapshot Internal, ReconciliationSnapshot External);

[ApiController]
[Route("api/krpt/recon")]
[Authorize(Policy = "ZeroTrust")]
public sealed class KrptReconController(KrptTriggerRegistry registry, IKrptReconAuditSink audit,
    ILogger<KrptReconMatchHandler>? logger = null) : ControllerBase
{
    [HttpPost("match")]
    [RequestSizeLimit(2097152)]
    public Task<ActionResult<KrptDispatchResult>> Match([FromBody] KrptReconEvidence evidence, CancellationToken ct) =>
        Compare(evidence, true, ct);

    [HttpPost("mismatch")]
    [RequestSizeLimit(2097152)]
    public Task<ActionResult<KrptDispatchResult>> Mismatch([FromBody] KrptReconEvidence evidence, CancellationToken ct) =>
        Compare(evidence, false, ct);

    private async Task<ActionResult<KrptDispatchResult>> Compare(KrptReconEvidence evidence, bool expectMatch, CancellationToken ct)
    {
        var triggerId = expectMatch ? KrptReconMatchHandler.Id : KrptReconMismatchHandler.Id;
        var correlationId = HttpContext.TraceIdentifier;
        var now = DateTimeOffset.UtcNow;
        now = now.AddTicks(-(now.Ticks % 10));
        var tenants = User.Identities.Where(identity => identity.IsAuthenticated)
            .SelectMany(identity => identity.FindAll("tenant")).Select(claim => claim.Value).ToArray();
        if (tenants.Length != 1 || string.IsNullOrWhiteSpace(tenants[0]) ||
            evidence?.Internal is null || evidence.External is null ||
            evidence.Internal.OrganizationId != tenants[0] || evidence.External.OrganizationId != tenants[0])
        {
            await Audit("TENANT_BINDING_REJECTED");
            return Forbid();
        }
        var spec = registry.Get(triggerId);
        if (spec.IsGated || spec.Domain != "RECON" || spec.Mode != KrptExecutionMode.Reconcile ||
            spec.Authorization != KrptAuthorization.Service || spec.Boundary != KrptBoundary.InternalTruth ||
            spec.Kind != (expectMatch ? KrptKind.Reconciliation : KrptKind.Alert) ||
            spec.AuditClassification != "FINANCIAL" || spec.DataClassification != "RESTRICTED" ||
            spec.Risk != (expectMatch ? KrptRisk.High : KrptRisk.Critical))
        {
            await Audit("CATALOG_CONTRACT_CHANGED");
            return Problem(statusCode: 503, title: "Canonical reconciliation comparison contract changed.");
        }
        var request = new SnapshotComparisonRequest(correlationId, correlationId, tenants[0], evidence.EntityId,
            evidence.Currency, now, evidence.Tolerance, evidence.TolerancePolicyReference, evidence.Internal, evidence.External);
        var envelope = new KrptEnvelope
        {
            TriggerId = triggerId, KrptId = Guid.NewGuid().ToString(), CorrelationId = correlationId, CausationId = correlationId,
            IdempotencyKey = Guid.NewGuid().ToString(), Domain = spec.Domain, Kind = spec.Kind, Risk = spec.Risk,
            Authorization = spec.Authorization, Boundary = spec.Boundary, Version = registry.SchemaVersion,
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
            ExecutionMode = KrptExecutionMode.Reconcile, OrganizationId = tenants[0], EntityId = evidence.EntityId, CreatedAt = now,
        };
        IKrptTriggerHandler handler;
        try
        {
            handler = expectMatch ? new KrptReconMatchHandler(request, audit, logger) : new KrptReconMismatchHandler(request, audit, logger);
        }
        catch (SnapshotComparisonException)
        {
            await Audit("INVALID_EVIDENCE");
            return UnprocessableEntity(KrptDispatchResult.Refuse(triggerId, correlationId,
                KrptRefusalReason.EvidenceMismatch, "Invalid snapshot record collection."));
        }
        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope, ct: ct);
        return result.Executed ? Ok(result) : UnprocessableEntity(result);

        Task Audit(string status) => audit.PublishAsync(new KrptReconAudit("krpt.recon.failed", correlationId,
            correlationId, now, triggerId, status), ct);
    }
}