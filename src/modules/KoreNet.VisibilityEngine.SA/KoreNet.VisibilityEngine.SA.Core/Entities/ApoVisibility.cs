using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.VisibilityEngine.SA.Core.Enums;

namespace KoreNet.VisibilityEngine.SA.Core.Entities;

/// <summary>
/// Per-transaction APO pipeline state. A single row represents the current
/// visibility state for one settlement instruction. Forward-only transitions
/// are enforced by the domain model (see <see cref="TryTransition"/>).
/// </summary>
public sealed class ApoVisibility : AppendOnlyEntity
{
    public Guid TransactionId { get; private set; }
    public string Uetr { get; private set; } = default!;
    public SettlementRail Rail { get; private set; }
    public ApoState State { get; private set; }
    public string? NodeDeskId { get; private set; }
    public bool NodeDeskCrossed { get; private set; }
    public string? RailReference { get; private set; }
    public decimal Amount { get; private set; }
    public string Currency { get; private set; } = "ZAR";
    public DateTime? VisibleAt { get; private set; }
    public DateTime? DependableAt { get; private set; }
    public DateTime? AvailableAt { get; private set; }
    public DateTime? SpendableAt { get; private set; }
    public DateTime? BlockedAt { get; private set; }
    public DateTime? FailedAt { get; private set; }
    public string? LastEvidenceJson { get; private set; }

    private ApoVisibility() { }

    public static ApoVisibility Create(
        Guid tenantId, Guid transactionId, string uetr, SettlementRail rail,
        decimal amount, string currency, string? nodeDeskId, string actor = "system")
    {
        if (string.IsNullOrWhiteSpace(uetr) || !Guid.TryParse(uetr, out _))
            throw new ArgumentException("UETR must be a valid UUID", nameof(uetr));
        if (amount <= 0)
            throw new ArgumentException("Amount must be positive", nameof(amount));

        var v = new ApoVisibility
        {
            TransactionId = transactionId,
            Uetr = uetr,
            Rail = rail,
            Amount = amount,
            Currency = currency,
            NodeDeskId = nodeDeskId,
            State = ApoState.VISIBLE,
            VisibleAt = DateTime.UtcNow
        };
        v.SetTenant(tenantId);
        v.SetCreatedBy(actor);
        return v;
    }

    /// <summary>
    /// Attempts a forward-only state transition. Returns false and leaves
    /// the entity untouched if the transition is illegal or violates the
    /// PASA node-desk crossing invariant.
    /// </summary>
    public bool TryTransition(ApoState next, string? railReference, bool nodeDeskCrossed, string evidenceJson)
    {
        // terminal states are sticky (except BLOCKED which can be manually cleared)
        if (State is ApoState.SPENDABLE or ApoState.FAILED) return false;

        // forward-only enum ordering: VISIBLE < DEPENDABLE < AVAILABLE < SPENDABLE
        // BLOCKED / FAILED are off-ladder and may be entered from any non-terminal state
        var isLadder = next is ApoState.VISIBLE or ApoState.DEPENDABLE
                               or ApoState.AVAILABLE or ApoState.SPENDABLE;
        if (isLadder && (int)next <= (int)State) return false;

        // critical architectural invariant: SPENDABLE requires node-desk crossing.
        if (next == ApoState.SPENDABLE && !nodeDeskCrossed) return false;

        State = next;
        LastEvidenceJson = evidenceJson;
        if (!string.IsNullOrWhiteSpace(railReference)) RailReference = railReference;
        if (nodeDeskCrossed) NodeDeskCrossed = true;

        var now = DateTime.UtcNow;
        switch (next)
        {
            case ApoState.VISIBLE:    VisibleAt    ??= now; break;
            case ApoState.DEPENDABLE: DependableAt ??= now; break;
            case ApoState.AVAILABLE:  AvailableAt  ??= now; break;
            case ApoState.SPENDABLE:  SpendableAt  ??= now; break;
            case ApoState.BLOCKED:    BlockedAt      = now; break;
            case ApoState.FAILED:     FailedAt       = now; break;
        }
        return true;
    }

    public void RecordNodeDeskCrossing(bool crossed, string evidenceJson)
    {
        NodeDeskCrossed = crossed;
        LastEvidenceJson = evidenceJson;
    }
}
