using KoreNet.Cases.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Cases.Core.Entities;

public sealed class CaseEvent : AppendOnlyEntity
{
    public Guid CaseId { get; private set; }
    public CaseEventType EventType { get; private set; }
    public string PayloadJson { get; private set; } = "{}";
    public string? CorrelationId { get; private set; }

    private CaseEvent() { }

    public static CaseEvent Create(
        Guid tenantId, Guid caseId, CaseEventType eventType,
        string payloadJson, string? correlationId = null, string actor = "system")
    {
        var evt = new CaseEvent
        {
            CaseId = caseId,
            EventType = eventType,
            PayloadJson = payloadJson,
            CorrelationId = correlationId
        };
        evt.SetTenant(tenantId);
        evt.SetCreatedBy(actor);
        return evt;
    }
}
