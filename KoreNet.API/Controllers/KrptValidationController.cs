using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/krpt/validate")]
[Authorize(Policy = "ZeroTrust")]
[RequestSizeLimit(2097152)]
public sealed class KrptValidationController(
    KrptTriggerRegistry registry, KrptValidationAuditSink audit,
    ILoggerFactory loggerFactory) : ControllerBase
{
    [HttpPost("metric")]
    public async Task<ActionResult<KrptDispatchResult>> Metric([FromBody] KrptMetricEvidence input, CancellationToken ct)
    {
        try
        {
            return await Dispatch(KrptMetricHandler.Id, "OBSERVABILITY", input?.EntityId, input?.OrganizationId,
                [input?.EvidenceReference ?? ""], [], envelope => new KrptMetricHandler(input!, audit), ct,
                input?.SourceSystem);
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Metric ingestion cancelled.", ct);
        }
    }

    [HttpPost("catalog")]
    public Task<ActionResult<KrptDispatchResult>> Catalog([FromBody] KrptCanonicalCatalogInput input, CancellationToken ct) =>
        Dispatch(KrptSchemaValidationHandler.Id, "SYSTEM", "canonical-catalog", null, [], [],
            envelope => new KrptSchemaValidationHandler(input, audit.BindSchemaEnvelope(envelope),
                loggerFactory.CreateLogger<KrptSchemaValidationHandler>()), ct);

    [HttpPost("config-drift")]
    public Task<ActionResult<KrptDispatchResult>> ConfigDrift([FromBody] KrptConfigDriftEvidence input, CancellationToken ct) =>
        Dispatch(KrptConfigDriftHandler.Id, "SYSTEM", input?.Baseline?.EntityId, input?.Baseline?.OrganizationId,
            [input?.Baseline?.EvidenceReference ?? "", input?.Observed?.EvidenceReference ?? ""], [],
            envelope => new KrptConfigDriftHandler(input! with
            {
                CorrelationId = envelope.CorrelationId, KrptId = envelope.KrptId, CausationId = envelope.CausationId,
            }, audit), ct);

    [HttpPost("rsa-signature")]
    public Task<ActionResult<KrptDispatchResult>> RsaSignature([FromBody] KrptCryptoVerificationEvidence input, CancellationToken ct) =>
        Dispatch(KrptCryptoVerifyHandler.Id, "CRYPTO", input?.EntityId, input?.OrganizationId,
            [input?.EvidenceReference ?? ""], [],
            envelope => new SignatureFailureProducer(this, envelope, input! with
            {
                TriggerId = envelope.TriggerId, KrptId = envelope.KrptId,
                CorrelationId = envelope.CorrelationId, CausationId = envelope.CausationId,
            }, audit.BindCryptoEnvelope(envelope), loggerFactory.CreateLogger<KrptCryptoVerifyHandler>()), ct);

    private sealed class SignatureFailureProducer(
        KrptValidationController owner, KrptEnvelope producer, KrptCryptoVerificationEvidence evidence,
        IKrptCryptoVerifyAuditSink sink, ILogger<KrptCryptoVerifyHandler> logger)
        : IKrptTriggerHandler, IKrptCryptoVerifyAuditSink
    {
        private KrptCryptoVerifyAudit? _terminal;
        public string TriggerId => KrptCryptoVerifyHandler.Id;

        public async Task PublishAsync(KrptCryptoVerifyAudit record, CancellationToken ct)
        {
            await sink.PublishAsync(record, ct);
            ct.ThrowIfCancellationRequested();
            _terminal = record;
        }

        public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
        {
            var result = await new KrptCryptoVerifyHandler(evidence, this, logger).HandleAsync(envelope, ct);
            ct.ThrowIfCancellationRequested();
            if (_terminal is not { EventType: "krpt.crypto.verify.failed", Status: "INVALID_SIGNATURE" } terminal)
                return result;
            var classified = await owner.DispatchSignatureFailure(producer, terminal, ct);
            return classified.Executed ? result : classified;
        }
    }

    private async Task<KrptDispatchResult> DispatchSignatureFailure(
        KrptEnvelope producer, KrptCryptoVerifyAudit terminal, CancellationToken ct)
    {
        const string triggerId = KrptCryptoSignatureFailureHandler.Id;
        if (!registry.TryGet(triggerId, out var spec) || spec.IsGated || spec.Domain != "CRYPTO" ||
            spec.Boundary != KrptBoundary.InternalTruth || spec.Authorization != KrptAuthorization.Service ||
            !ValidFixedContract(spec, KrptExecutionMode.Validate))
        {
            await audit.PublishAsync("krpt.validation.refused", producer.CorrelationId, producer.KrptId,
                triggerId, "CATALOG_CONTRACT_CHANGED", ct);
            return KrptDispatchResult.Refuse(triggerId, producer.CorrelationId,
                KrptRefusalReason.NotAuthorized, "Canonical signature failure contract changed.");
        }
        var target = producer with
        {
            TriggerId = spec.Id, Domain = spec.Domain, Kind = spec.Kind, Risk = spec.Risk,
            Authorization = spec.Authorization, Boundary = spec.Boundary,
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
            KrptId = Guid.NewGuid().ToString(), IdempotencyKey = Guid.NewGuid().ToString(),
            CausationId = producer.KrptId, SourceEventId = producer.KrptId,
            CreatedAt = terminal.TimestampUtc, ExecutionMode = KrptExecutionMode.Validate,
        };
        var handler = new KrptCryptoSignatureFailureHandler(producer, terminal, audit.BindCryptoEnvelope(target),
            loggerFactory.CreateLogger<KrptCryptoSignatureFailureHandler>());
        try
        {
            return await new KrptDispatcher(registry, [handler]).DispatchAsync(target, ct: ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await audit.BindCryptoEnvelope(target).PublishAsync(new KrptCryptoVerifyAudit(
                    "krpt.crypto.signature_failure.failed", target.CorrelationId, target.CausationId,
                    DateTimeOffset.UtcNow, target.TriggerId, target.KrptId, "CANCELLED", "High"), deadline.Token)
                    .WaitAsync(deadline.Token);
            }
            catch (Exception)
            {
                throw new OperationCanceledException("Signature failure classification cancelled; cancellation audit delivery failed.", ct);
            }
            throw new OperationCanceledException("Signature failure classification cancelled; delivery may be ambiguous.", ct);
        }
    }

    [HttpPost("slo-breach")]
    public Task<ActionResult<KrptDispatchResult>> SloBreach([FromBody] KrptSloBreachEvidence input, CancellationToken ct) =>
        Dispatch(KrptSloBreachHandler.Id, "OBSERVABILITY", input?.Policy?.EntityId, input?.Policy?.OrganizationId,
            [input?.Observation?.EvidenceReference ?? ""], [input?.Policy?.EvidenceReference ?? ""],
            _ => new KrptSloBreachHandler(input!, audit, loggerFactory.CreateLogger<KrptSloBreachHandler>()), ct);

    [HttpPost("latency-breach")]
    public Task<ActionResult<KrptDispatchResult>> LatencyBreach([FromBody] KrptLatencyBreachEvidence input, CancellationToken ct) =>
        Dispatch(KrptLatencyBreachHandler.Id, "OBSERVABILITY", input?.Policy?.EntityId, input?.Policy?.OrganizationId,
            [input?.Observation?.EvidenceReference ?? ""], [input?.Policy?.EvidenceReference ?? ""],
            _ => new KrptLatencyBreachHandler(input!, audit, loggerFactory.CreateLogger<KrptLatencyBreachHandler>()), ct,
            input?.Policy?.SourceSystem);

    [HttpPost("error-rate")]
    public Task<ActionResult<KrptDispatchResult>> ErrorRate([FromBody] KrptErrorRateEvidence input, CancellationToken ct) =>
        Dispatch(KrptErrorRateHandler.Id, "OBSERVABILITY", input?.Policy?.EntityId, input?.Policy?.OrganizationId,
            [input?.Observation?.EvidenceReference ?? ""], [input?.Policy?.EvidenceReference ?? ""],
            _ => new KrptErrorRateHandler(input!, audit, loggerFactory.CreateLogger<KrptErrorRateHandler>()), ct);

    [HttpPost("duplicate-event")]
    public Task<ActionResult<KrptDispatchResult>> DuplicateEvent([FromBody] KrptDuplicateEventEvidence input, CancellationToken ct) =>
        Dispatch(KrptDuplicateEventHandler.Id, "SECURITY", input?.EntityId, input?.TenantId,
            [input?.EvidenceReference ?? ""], [],
            _ => new KrptDuplicateEventHandler(input!, audit, loggerFactory.CreateLogger<KrptDuplicateEventHandler>()), ct,
            input?.SourceSystem);

    [HttpPost("retention")]
    public Task<ActionResult<KrptDispatchResult>> Retention([FromBody] KrptRetentionEvidence input, CancellationToken ct) =>
        Dispatch(KrptRetentionHandler.Id, "DATA", input?.Input?.EntityId, input?.Input?.TenantId,
            [input?.EvidenceReference ?? ""], [input?.Input?.PolicyReference ?? ""],
            _ => new KrptRetentionHandler(input!, audit, loggerFactory.CreateLogger<KrptRetentionHandler>()), ct,
            input?.SourceSystem);

    [HttpPost("recovery-verify")]
    public Task<ActionResult<KrptDispatchResult>> RecoveryVerify([FromBody] KrptRecoveryEvidence input, CancellationToken ct) =>
        Dispatch(KrptRecoveryVerifyHandler.Id, "DR", input?.Comparison?.EntityId, input?.Comparison?.TenantId,
            [input?.Comparison?.Before?.Source?.SnapshotReference ?? "", input?.Comparison?.After?.Source?.SnapshotReference ?? ""], [],
            envelope => new KrptRecoveryVerifyHandler(BindRecovery(input!, envelope), audit,
                loggerFactory.CreateLogger<KrptRecoveryVerifyHandler>()), ct, input?.SourceSystem,
            additionalTenants: [input?.Comparison?.Before?.Source?.TenantId, input?.Comparison?.After?.Source?.TenantId],
            validEvidence: envelope => ValidRecoveryContext(input, envelope));

    [HttpPost("recovery-reconcile")]
    public Task<ActionResult<KrptDispatchResult>> RecoveryReconcile([FromBody] KrptRecoveryEvidence input, CancellationToken ct) =>
        Dispatch(KrptRecoveryReconcileHandler.Id, "DR", input?.Comparison?.EntityId, input?.Comparison?.TenantId,
            [input?.Comparison?.Before?.Source?.SnapshotReference ?? "", input?.Comparison?.After?.Source?.SnapshotReference ?? ""], [],
            envelope => new KrptRecoveryReconcileHandler(BindRecovery(input!, envelope), audit,
                loggerFactory.CreateLogger<KrptRecoveryReconcileHandler>()), ct, input?.SourceSystem,
            KrptExecutionMode.Reconcile,
            [input?.Comparison?.Before?.Source?.TenantId, input?.Comparison?.After?.Source?.TenantId],
            envelope => ValidRecoveryContext(input, envelope));

    private static bool ValidRecoveryContext(KrptRecoveryEvidence? input, KrptEnvelope envelope) =>
        input?.Comparison?.Before?.Source is { } before && input.Comparison.After?.Source is { } after &&
        before.SourceSystem == envelope.SourceSystem && after.SourceSystem == envelope.SourceSystem &&
        before.EntityId == envelope.EntityId && after.EntityId == envelope.EntityId;

    private static KrptRecoveryEvidence BindRecovery(KrptRecoveryEvidence input, KrptEnvelope envelope) =>
        input with
        {
            KrptId = envelope.KrptId,
            Comparison = input.Comparison with
            {
                CorrelationId = envelope.CorrelationId, CausationId = envelope.CausationId,
                EvaluatedAtUtc = envelope.CreatedAt,
            },
        };

    private async Task<ActionResult<KrptDispatchResult>> Dispatch(
        string triggerId, string domain, string? entityId, string? suppliedTenant,
        string[] evidenceReferences, string[] policyReferences,
        Func<KrptEnvelope, IKrptTriggerHandler> createHandler, CancellationToken ct, string? sourceSystem = null,
        KrptExecutionMode mode = KrptExecutionMode.Validate, string?[]? additionalTenants = null,
        Func<KrptEnvelope, bool>? validEvidence = null)
    {
        var correlationId = Guid.NewGuid().ToString();
        var causationId = Guid.NewGuid().ToString();
        Response.Headers["X-Correlation-ID"] = correlationId;
        var tenants = User.Identities.Where(identity => identity.IsAuthenticated)
            .SelectMany(identity => identity.FindAll("tenant")).Select(claim => claim.Value).ToArray();
        if (tenants.Length != 1 || string.IsNullOrWhiteSpace(tenants[0]) ||
            (triggerId != KrptSchemaValidationHandler.Id && suppliedTenant != tenants[0]) ||
            (additionalTenants is not null && additionalTenants.Any(tenant => tenant != tenants[0])))
        {
            await audit.PublishAsync("krpt.validation.refused", correlationId, causationId, triggerId, "TENANT_BINDING_REJECTED", ct);
            return Forbid();
        }
        if (!registry.TryGet(triggerId, out var spec) || spec.IsGated || spec.Domain != domain ||
            spec.Boundary != KrptBoundary.InternalTruth || spec.Authorization != KrptAuthorization.Service ||
            !ValidFixedContract(spec, mode))
        {
            await audit.PublishAsync("krpt.validation.refused", correlationId, causationId, triggerId, "CATALOG_CONTRACT_CHANGED", ct);
            return Problem(statusCode: 503, title: "Canonical validation contract changed.");
        }
        var envelope = new KrptEnvelope
        {
            TriggerId = triggerId, Domain = domain, Kind = spec.Kind, Risk = spec.Risk,
            Authorization = spec.Authorization, Boundary = spec.Boundary, Version = "1.0.0",
            CorrelationId = correlationId, KrptId = Guid.NewGuid().ToString(), CausationId = causationId,
            IdempotencyKey = Guid.NewGuid().ToString(), ExecutionMode = mode,
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
            OrganizationId = tenants[0], EntityId = entityId, EvidenceReferences = evidenceReferences,
            PolicyReferences = policyReferences, SourceSystem = sourceSystem, CreatedAt = DateTimeOffset.UtcNow,
        };
        if (validEvidence is not null && !validEvidence(envelope))
        {
            await audit.PublishAsync("krpt.validation.refused", correlationId, causationId, triggerId, "INVALID_EVIDENCE", ct);
            return UnprocessableEntity(KrptDispatchResult.Refuse(triggerId, correlationId,
                KrptRefusalReason.EvidenceMismatch, "INVALID_EVIDENCE"));
        }
        var dispatcher = new KrptDispatcher(registry, [createHandler(envelope)]);
        var result = await dispatcher.DispatchAsync(envelope, ct: ct);
        return result.Executed ? Ok(result) : UnprocessableEntity(result);
    }

    private bool ValidFixedContract(KrptTriggerSpec spec, KrptExecutionMode mode) => spec.Id switch
    {
        KrptCryptoVerifyHandler.Id or KrptCryptoSignatureFailureHandler.Id => registry.SchemaVersion == "1.0.0" &&
            spec.Kind == (spec.Id == KrptCryptoVerifyHandler.Id ? KrptKind.Event : KrptKind.Alert) &&
            spec.Risk == KrptRisk.Critical && spec.AuditClassification == "SECURITY" &&
            spec.DataClassification == "RESTRICTED" &&
            spec.RunbookId is null && spec.ApprovalPolicyKey is null && spec.RbacRoles.Count == 0 &&
            spec.Mode == (spec.Id == KrptCryptoVerifyHandler.Id ? KrptExecutionMode.Validate : KrptExecutionMode.Observe) &&
            mode == KrptExecutionMode.Validate,
        KrptMetricHandler.Id => registry.SchemaVersion == "1.0.0" &&
            spec.Kind == KrptKind.Event && spec.Risk == KrptRisk.Low &&
            spec.AuditClassification == "OPERATIONAL" && spec.DataClassification == "INTERNAL" &&
            spec.Mode == KrptExecutionMode.Observe && mode == KrptExecutionMode.Validate,
        KrptDuplicateEventHandler.Id => registry.SchemaVersion == "1.0.0" &&
            spec.Kind == KrptKind.Alert && spec.Risk == KrptRisk.Medium &&
            spec.AuditClassification == "SECURITY" && spec.DataClassification == "RESTRICTED" &&
            spec.Mode == KrptExecutionMode.Observe && mode == KrptExecutionMode.Validate,
        KrptRetentionHandler.Id => registry.SchemaVersion == "1.0.0" &&
            spec.Kind == KrptKind.Policy && spec.Risk == KrptRisk.Medium &&
            spec.AuditClassification == "REGULATED" && spec.DataClassification == "RESTRICTED" &&
            spec.Mode == KrptExecutionMode.Validate && mode == KrptExecutionMode.Validate,
        KrptRecoveryVerifyHandler.Id => registry.SchemaVersion == "1.0.0" &&
            spec.Kind == KrptKind.Workflow && spec.Risk == KrptRisk.High &&
            spec.AuditClassification == "OPERATIONAL" && spec.DataClassification == "RESTRICTED" &&
            spec.Mode == KrptExecutionMode.Validate && mode == KrptExecutionMode.Validate,
        KrptRecoveryReconcileHandler.Id => registry.SchemaVersion == "1.0.0" &&
            spec.Kind == KrptKind.Reconciliation && spec.Risk == KrptRisk.High &&
            spec.AuditClassification == "OPERATIONAL" && spec.DataClassification == "RESTRICTED" &&
            spec.Mode == KrptExecutionMode.Reconcile && mode == KrptExecutionMode.Reconcile,
        KrptSchemaValidationHandler.Id => registry.SchemaVersion == "1.0.0" &&
            spec.Kind == KrptKind.Policy && spec.Risk == KrptRisk.Low &&
            spec.AuditClassification == "OPERATIONAL" && spec.DataClassification == "INTERNAL" &&
            spec.RunbookId is null && spec.ApprovalPolicyKey is null && spec.RbacRoles.Count == 0 &&
            spec.Mode == KrptExecutionMode.Observe && mode == KrptExecutionMode.Validate,
        _ => mode == KrptExecutionMode.Validate,
    };
}