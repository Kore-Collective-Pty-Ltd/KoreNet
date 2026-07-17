using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Payments.SA.Core.Entities;

public sealed class VisibilityStateLog : AppendOnlyEntity
{
    public Guid TransactionId { get; private set; }
    public VisibilityState PreviousState { get; private set; }
    public VisibilityState NewState { get; private set; }
    public string? Reason { get; private set; }
    public string? Actor { get; private set; }
    public string? CorrelationId { get; private set; }
    public string? TriggerSource { get; private set; }

    private VisibilityStateLog() { }

    public static VisibilityStateLog Record(
        Guid tenantId,
        Guid transactionId,
        VisibilityState previousState,
        VisibilityState newState,
        string reason,
        string actor,
        string? correlationId = null,
        string? triggerSource = null)
    {
        var log = new VisibilityStateLog
        {
            TransactionId = transactionId,
            PreviousState = previousState,
            NewState = newState,
            Reason = reason,
            Actor = actor,
            CorrelationId = correlationId,
            TriggerSource = triggerSource
        };

        log.SetTenant(tenantId);
        log.SetCreatedBy(actor);
        return log;
    }
}
