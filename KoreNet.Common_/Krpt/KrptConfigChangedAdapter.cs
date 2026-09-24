namespace KoreNet.Common.Krpt;

public sealed class KrptConfigChangedAdapter(
    KrptTriggerRegistry registry, IKrptConfigChangedAuditSink auditSink)
{
    public Task<KrptDispatchResult> DispatchAsync(KrptConfigChangedEvidence evidence, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(evidence);
        ArgumentNullException.ThrowIfNull(evidence.Context);
        ct.ThrowIfCancellationRequested();
        var spec = registry.Get(KrptConfigChangedHandler.Id);
        if (registry.SchemaVersion != "1.0.0" || spec.Domain != "SYSTEM" || spec.Kind != KrptKind.Event ||
            spec.Risk != KrptRisk.Medium || spec.Authorization != KrptAuthorization.Operator ||
            spec.Mode != KrptExecutionMode.Observe || spec.Boundary != KrptBoundary.InternalTruth ||
            spec.IsGated || spec.RbacRoles.Count != 0 || spec.RunbookId is not null ||
            spec.ApprovalPolicyKey is not null || spec.AuditClassification != "OPERATIONAL" ||
            spec.DataClassification != "INTERNAL")
            throw new InvalidOperationException("Configuration change catalog contract changed.");

        var context = evidence.Context with
        {
            EvidenceReferences = evidence.Context.EvidenceReferences?.ToArray() ?? [],
        };
        var handler = new KrptConfigChangedHandler(evidence with { Context = context }, auditSink);
        return new KrptDispatcher(registry, [handler]).DispatchAsync(context, ct: ct);
    }
}