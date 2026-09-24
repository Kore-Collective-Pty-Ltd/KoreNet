using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public static class KrptConfigInvalidAdapter
{
    public const string SourceSystem = "krpt-canonical-catalog-parser";

    internal static string DerivedIdentity(KrptEnvelope producer) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(
            new[] { producer.OrganizationId, producer.KrptId, KrptConfigInvalidHandler.Id })))).ToLowerInvariant();

    public static IKrptTriggerHandler CreateHandler(KrptTriggerRegistry registry,
        KrptCanonicalCatalogInput input, Func<KrptEnvelope, IKrptSchemaValidationAuditSink> bindAudit,
        ILoggerFactory loggerFactory)
    {
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(input);
        ArgumentNullException.ThrowIfNull(bindAudit);
        ArgumentNullException.ThrowIfNull(loggerFactory);
        return new Producer(registry, input, bindAudit, loggerFactory);
    }

    private sealed class Capture(IKrptSchemaValidationAuditSink sink) : IKrptSchemaValidationAuditSink
    {
        public KrptSchemaValidationAudit? Terminal { get; private set; }

        public async Task PublishAsync(KrptSchemaValidationAudit audit, CancellationToken ct)
        {
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
            deadline.CancelAfter(KrptAuditDelivery.Bound);
            try
            {
                await sink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            }
            // Without this the bound expiring looks identical to the sink throwing, because the
            // caller's token is not cancelled and the generic handler reports delivery failure.
            // A foreign cancellation is still a delivery failure, so require our own deadline.
            catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
            {
                throw KrptAuditDelivery.Timeout("Schema validation audit delivery");
            }
            ct.ThrowIfCancellationRequested();
            Terminal = audit;
        }
    }

    private sealed class Producer(KrptTriggerRegistry registry, KrptCanonicalCatalogInput input,
        Func<KrptEnvelope, IKrptSchemaValidationAuditSink> bindAudit, ILoggerFactory loggerFactory)
        : IKrptTriggerHandler
    {
        public string TriggerId => KrptSchemaValidationHandler.Id;

        public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
        {
            ArgumentNullException.ThrowIfNull(envelope);
            ct.ThrowIfCancellationRequested();
            if (!ValidProducer(envelope) || !ValidContract(registry, KrptSchemaValidationHandler.Id, KrptKind.Policy, KrptRisk.Low) ||
                !ValidContract(registry, KrptConfigInvalidHandler.Id, KrptKind.Alert, KrptRisk.High))
            {
                await new Capture(bindAudit(envelope)).PublishAsync(new KrptSchemaValidationAudit(
                    "krpt.config.invalid.refused", envelope.CorrelationId, envelope.CausationId,
                    DateTimeOffset.UtcNow, KrptConfigInvalidHandler.Id, "CONTEXT_OR_CATALOG_CONTRACT_CHANGED",
                    KrptSeverity.High), ct);
                return KrptDispatchResult.Refuse(TriggerId, envelope.CorrelationId,
                    KrptRefusalReason.NotAuthorized, "Bound validation context and unchanged canonical contracts are required.");
            }
            var capture = new Capture(bindAudit(envelope));
            var result = await new KrptSchemaValidationHandler(input, capture,
                loggerFactory.CreateLogger<KrptSchemaValidationHandler>()).HandleAsync(envelope, ct);
            ct.ThrowIfCancellationRequested();
            if (capture.Terminal is not { EventType: "krpt.schema.validation.failed", Status: "PARSER_REJECTED" } terminal)
                return result;

            var spec = registry.Get(KrptConfigInvalidHandler.Id);
            var identity = DerivedIdentity(envelope);
            var target = envelope with
            {
                TriggerId = spec.Id, Kind = spec.Kind, Risk = spec.Risk,
                KrptId = identity, IdempotencyKey = identity,
                CausationId = envelope.KrptId, SourceEventId = envelope.KrptId,
                EvidenceReferences = new[] { envelope.KrptId }, CreatedAt = terminal.TimestampUtc,
                Severity = KrptSeverity.High,
            };
            var handler = new KrptConfigInvalidHandler(envelope, terminal, bindAudit(target),
                loggerFactory.CreateLogger<KrptConfigInvalidHandler>());
            var classified = await new KrptDispatcher(registry, new[] { handler }).DispatchAsync(target, ct: ct);
            return classified.Executed ? result : classified;
        }
    }

    private static bool ValidProducer(KrptEnvelope envelope) =>
        envelope.TriggerId == KrptSchemaValidationHandler.Id && envelope.Domain == "SYSTEM" &&
        envelope.Kind == KrptKind.Policy && envelope.Risk == KrptRisk.Low &&
        envelope.Authorization == KrptAuthorization.Service && envelope.Boundary == KrptBoundary.InternalTruth &&
        envelope.Version == "1.0.0" && envelope.ExecutionMode == KrptExecutionMode.Validate &&
        envelope.AuditClassification == "OPERATIONAL" && envelope.DataClassification == "INTERNAL" &&
        ValidToken(envelope.OrganizationId) && ValidToken(envelope.KrptId) && ValidToken(envelope.CorrelationId) &&
        ValidToken(envelope.CausationId) && ValidToken(envelope.IdempotencyKey) &&
        envelope.SourceSystem == SourceSystem && envelope.EntityId == "canonical-catalog" &&
        envelope.CreatedAt != default && envelope.CreatedAt.Offset == TimeSpan.Zero &&
        envelope.CreatedAt <= DateTimeOffset.UtcNow;

    private static bool ValidToken(string? value) => !string.IsNullOrWhiteSpace(value) && value.Length <= 256;

    private static bool ValidContract(KrptTriggerRegistry registry, string id, KrptKind kind, KrptRisk risk) =>
        registry.SchemaVersion == "1.0.0" && registry.TryGet(id, out var spec) &&
        spec.Domain == "SYSTEM" && spec.Kind == kind && spec.Risk == risk &&
        spec.Mode == KrptExecutionMode.Observe && spec.Authorization == KrptAuthorization.Service &&
        spec.Boundary == KrptBoundary.InternalTruth && !spec.IsGated &&
        spec.AuditClassification == "OPERATIONAL" && spec.DataClassification == "INTERNAL" &&
        spec.RunbookId is null && spec.ApprovalPolicyKey is null && spec.RbacRoles.Count == 0;
}