using KoreNet.VisibilityEngine.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.VisibilityEngine.SA.Core.Entities;

public sealed class VisibilityTransitionError : AppendOnlyEntity
{
    public Guid TransactionId { get; private set; }
    public TransitionErrorCode ErrorCode { get; private set; }
    public string EvidenceJson { get; private set; } = "{}";

    private VisibilityTransitionError() { }

    public static VisibilityTransitionError Create(
        Guid tenantId, Guid transactionId, TransitionErrorCode errorCode,
        string evidenceJson, string actor = "system")
    {
        var err = new VisibilityTransitionError
        {
            TransactionId = transactionId,
            ErrorCode = errorCode,
            EvidenceJson = evidenceJson
        };
        err.SetTenant(tenantId);
        err.SetCreatedBy(actor);
        return err;
    }
}
