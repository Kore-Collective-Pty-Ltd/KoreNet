using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/krpt/uetr/matched")]
[Authorize(Policy = "ZeroTrust")]
public sealed class KrptUetrController(
    KrptTriggerRegistry registry,
    IKrptUetrAuditSink auditSink,
    ILogger<KrptUetrMatchedHandler> logger) : ControllerBase
{
    [HttpPost]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> Match([FromBody] KrptUetrComparisonEvidence evidence, CancellationToken ct) =>
        Compare(evidence, true, ct);

    [HttpPost("/api/krpt/uetr/unmatched")]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> Unmatched([FromBody] KrptUetrComparisonEvidence evidence, CancellationToken ct) =>
        Compare(evidence, false, ct);

    [HttpPost("/api/krpt/uetr/missing")]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> Missing([FromBody] KrptUetrObservation evidence, CancellationToken ct) =>
        ValidateField(evidence, true, ct);

    [HttpPost("/api/krpt/uetr/invalid")]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> Invalid([FromBody] KrptUetrObservation evidence, CancellationToken ct) =>
        ValidateField(evidence, false, ct);

    [HttpPost("/api/krpt/uetr/received")]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> Received([FromBody] KrptUetrObservation evidence, CancellationToken ct) =>
        ObserveLifecycle(evidence, KrptUetrReceivedHandler.Id, ct);

    [HttpPost("/api/krpt/uetr/status-updated")]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> StatusUpdated([FromBody] KrptUetrObservation evidence, CancellationToken ct) =>
        ObserveLifecycle(evidence, KrptUetrStatusUpdatedHandler.Id, ct);

    [HttpPost("/api/krpt/uetr/expired")]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> Expired([FromBody] KrptUetrObservation evidence, CancellationToken ct) =>
        ObserveLifecycle(evidence, KrptUetrExpiredHandler.Id, ct);

    [HttpPost("/api/krpt/uetr/disputed")]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> Disputed([FromBody] KrptUetrObservation evidence, CancellationToken ct) =>
        ObserveLifecycle(evidence, KrptUetrDisputedHandler.Id, ct);

    [HttpPost("/api/krpt/uetr/reconciliation")]
    [RequestSizeLimit(16384)]
    public Task<ActionResult<KrptDispatchResult>> Reconciliation([FromBody] KrptUetrObservation evidence, CancellationToken ct) =>
        ObserveLifecycle(evidence, KrptUetrReconciliationHandler.Id, ct);

    /// <summary>
    /// Records a supplied lifecycle observation. The contract is checked against the trigger's own
    /// catalog entry rather than hardcoded values, because these five differ in kind, risk and
    /// reachable mode - RECEIVED is declared OBSERVE and would be refused before its handler if
    /// dispatched under that mode.
    /// </summary>
    private async Task<ActionResult<KrptDispatchResult>> ObserveLifecycle(
        KrptUetrObservation evidence, string triggerId, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        try
        {
            var tenants = User.Identities.Where(identity => identity.IsAuthenticated)
                .SelectMany(identity => identity.FindAll("tenant")).Select(claim => claim.Value).ToArray();
            if (tenants.Length != 1 || string.IsNullOrWhiteSpace(tenants[0]) || evidence is null ||
                evidence.OrganizationId != tenants[0])
            {
                await PublishAuditAsync(triggerId, "TENANT_BINDING_REJECTED", ct);
                return Forbid();
            }

            var mode = KrptUetrLifecycle.ReachableModeFor(triggerId);
            if (!registry.TryGet(triggerId, out var spec) || registry.SchemaVersion != "1.0.0" ||
                spec.IsGated || spec.Domain != "UETR" || spec.Kind == KrptKind.Command ||
                spec.AuditClassification != "FINANCIAL" || spec.DataClassification != "RESTRICTED" ||
                spec.RunbookId is not null || spec.ApprovalPolicyKey is not null || spec.RbacRoles.Count != 0 ||
                spec.Boundary != KrptBoundary.InternalTruth || spec.Authorization != KrptAuthorization.Service)
            {
                await PublishAuditAsync(triggerId, "CATALOG_CONTRACT_CHANGED", ct);
                return Problem(statusCode: 503, title: "Canonical UETR lifecycle contract changed.");
            }

            var correlationId = HttpContext.TraceIdentifier;
            var envelope = new KrptEnvelope
            {
                TriggerId = spec.Id, KrptId = Guid.NewGuid().ToString(), Domain = spec.Domain,
                Kind = spec.Kind, Risk = spec.Risk, Authorization = spec.Authorization, Boundary = spec.Boundary,
                AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
                Version = registry.SchemaVersion, ExecutionMode = mode,
                CorrelationId = correlationId, CausationId = correlationId, SourceEventId = correlationId,
                IdempotencyKey = Guid.NewGuid().ToString(), OrganizationId = tenants[0], EntityId = evidence.EntityId,
                SourceSystem = evidence.SourceSystem, EvidenceReferences = [evidence.EvidenceReference],
                CreatedAt = DateTimeOffset.UtcNow,
            };
            var handler = KrptUetrLifecycle.Create(triggerId, evidence, auditSink, logger);
            var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope, ct: ct);
            ct.ThrowIfCancellationRequested();
            return result.Executed ? Ok(result) : UnprocessableEntity(result);
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("UETR lifecycle observation cancelled.", ct);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("UETR lifecycle observation or audit delivery failed.");
        }
    }

    private async Task<ActionResult<KrptDispatchResult>> ValidateField(KrptUetrObservation evidence, bool missing, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var triggerId = missing ? KrptUetrMissingHandler.Id : KrptUetrInvalidHandler.Id;
        try
        {
            var tenants = User.Identities.Where(identity => identity.IsAuthenticated)
                .SelectMany(identity => identity.FindAll("tenant")).Select(claim => claim.Value).ToArray();
            if (tenants.Length != 1 || string.IsNullOrWhiteSpace(tenants[0]) || evidence is null || evidence.OrganizationId != tenants[0])
            {
                await PublishAuditAsync(triggerId, "TENANT_BINDING_REJECTED", ct);
                return Forbid();
            }
            if (!registry.TryGet(triggerId, out var spec) || registry.SchemaVersion != "1.0.0" ||
                spec.IsGated || spec.Domain != "UETR" || spec.Mode != KrptExecutionMode.Validate ||
                spec.Kind != KrptKind.Alert || spec.Risk != KrptRisk.High ||
                spec.AuditClassification != "FINANCIAL" || spec.DataClassification != "RESTRICTED" ||
                spec.RunbookId is not null || spec.ApprovalPolicyKey is not null || spec.RbacRoles.Count != 0 ||
                spec.Boundary != KrptBoundary.InternalTruth || spec.Authorization != KrptAuthorization.Service)
            {
                await PublishAuditAsync(triggerId, "CATALOG_CONTRACT_CHANGED", ct);
                return Problem(statusCode: 503, title: "Canonical UETR field validation contract changed.");
            }
            var correlationId = HttpContext.TraceIdentifier;
            var envelope = new KrptEnvelope
            {
                TriggerId = spec.Id, KrptId = Guid.NewGuid().ToString(), Domain = spec.Domain,
                Kind = spec.Kind, Risk = spec.Risk, Authorization = spec.Authorization, Boundary = spec.Boundary,
                AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
                Version = registry.SchemaVersion, ExecutionMode = KrptExecutionMode.Validate,
                CorrelationId = correlationId, CausationId = correlationId, SourceEventId = correlationId,
                IdempotencyKey = Guid.NewGuid().ToString(), OrganizationId = tenants[0], EntityId = evidence.EntityId,
                SourceSystem = evidence.SourceSystem, EvidenceReferences = [evidence.EvidenceReference],
                CreatedAt = DateTimeOffset.UtcNow,
            };
            IKrptTriggerHandler handler = missing
                ? new KrptUetrMissingHandler(evidence, auditSink, logger)
                : new KrptUetrInvalidHandler(evidence, auditSink, logger);
            var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope, ct: ct);
            ct.ThrowIfCancellationRequested();
            return result.Executed ? Ok(result) : UnprocessableEntity(result);
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("UETR field validation cancelled.", ct);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("UETR field validation or audit delivery failed.");
        }
    }

    private async Task<ActionResult<KrptDispatchResult>> Compare(KrptUetrComparisonEvidence evidence, bool expectMatch, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        try
        {
            var result = await CompareCore(evidence, expectMatch, ct);
            ct.ThrowIfCancellationRequested();
            return result;
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("UETR comparison cancelled.", ct);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("UETR comparison or audit delivery failed.");
        }
    }

    private async Task<ActionResult<KrptDispatchResult>> CompareCore(KrptUetrComparisonEvidence evidence, bool expectMatch, CancellationToken ct)
    {
        var triggerId = expectMatch ? KrptUetrMatchedHandler.Id : KrptUetrUnmatchedHandler.Id;
        var correlationId = HttpContext.TraceIdentifier;
        var tenantClaims = User.Identities.Where(identity => identity.IsAuthenticated)
            .SelectMany(identity => identity.FindAll("tenant"))
            .Select(claim => claim.Value).ToArray();
        if (tenantClaims.Length != 1 || string.IsNullOrWhiteSpace(tenantClaims[0]) ||
            evidence?.Canonical is null || evidence.Observed is null ||
            evidence.Canonical.OrganizationId != tenantClaims[0] || evidence.Observed.OrganizationId != tenantClaims[0])
        {
            await PublishAuditAsync(triggerId, "TENANT_BINDING_REJECTED", ct);
            return Forbid();
        }
        if (!registry.TryGet(triggerId, out var spec) || registry.SchemaVersion != "1.0.0" ||
            spec.Id != triggerId || spec.IsGated || spec.Domain != "UETR" || spec.Mode != KrptExecutionMode.Validate ||
            spec.Kind != (expectMatch ? KrptKind.Event : KrptKind.Alert) || spec.Risk != KrptRisk.High ||
            spec.AuditClassification != "FINANCIAL" || spec.DataClassification != "RESTRICTED" ||
            spec.RunbookId is not null || spec.ApprovalPolicyKey is not null || spec.RbacRoles.Count != 0 ||
            spec.Boundary != KrptBoundary.InternalTruth || spec.Authorization != KrptAuthorization.Service)
        {
            await PublishAuditAsync(triggerId, "CATALOG_CONTRACT_CHANGED", ct);
            return Problem(statusCode: 503, title: "Canonical UETR comparison contract changed.");
        }
        var envelope = new KrptEnvelope
        {
            TriggerId = spec.Id, KrptId = Guid.NewGuid().ToString(), Domain = spec.Domain,
            Kind = spec.Kind, Risk = spec.Risk, Authorization = spec.Authorization, Boundary = spec.Boundary,
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
            Version = registry.SchemaVersion, ExecutionMode = KrptExecutionMode.Validate,
            CorrelationId = correlationId, CausationId = correlationId, IdempotencyKey = Guid.NewGuid().ToString(),
            OrganizationId = tenantClaims[0], EntityId = evidence.Canonical.EntityId,
            EvidenceReferences = [evidence.Canonical.EvidenceReference, evidence.Observed.EvidenceReference],
            CreatedAt = DateTimeOffset.UtcNow,
        };
        IKrptTriggerHandler handler = expectMatch
            ? new KrptUetrMatchedHandler(evidence, auditSink, logger)
            : new KrptUetrUnmatchedHandler(evidence, auditSink, logger);
        var dispatcher = new KrptDispatcher(registry, [handler]);
        var result = await dispatcher.DispatchAsync(envelope, ct: ct);
        return result.Executed ? Ok(result) : UnprocessableEntity(result);
    }

    private async Task PublishAuditAsync(string triggerId, string status, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeout.CancelAfter(KrptAuditDelivery.Bound);
        var audit = new KrptUetrAudit("krpt.uetr.failed", HttpContext.TraceIdentifier, HttpContext.TraceIdentifier,
            DateTimeOffset.UtcNow, triggerId, status);
        try
        {
            await auditSink.PublishAsync(audit, timeout.Token).WaitAsync(timeout.Token);
            timeout.Token.ThrowIfCancellationRequested();
            ct.ThrowIfCancellationRequested();
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            using var terminalTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await auditSink.PublishAsync(audit with { Status = "CANCELLED", TimestampUtc = DateTimeOffset.UtcNow }, terminalTimeout.Token)
                    .WaitAsync(terminalTimeout.Token);
                terminalTimeout.Token.ThrowIfCancellationRequested();
            }
            catch (Exception)
            {
                throw new OperationCanceledException("UETR comparison cancelled; terminal audit delivery failed.", ct);
            }
            throw new OperationCanceledException("UETR comparison cancelled.", ct);
        }
    }
}