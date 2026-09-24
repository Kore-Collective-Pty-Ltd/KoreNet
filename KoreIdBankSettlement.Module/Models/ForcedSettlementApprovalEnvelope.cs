namespace KoreIdBankSettlement.Module.Models;

/// <summary>
/// Per-payment approval envelope for the "gate every payment" governance model.
///
/// <para>
/// This binds a single force-settle USER ACTION to an approved entry in the central
/// approvals queue (KoreNet.API <c>IApprovalWorkflowService</c> / <c>ApprovalsV1Controller</c>),
/// where a human approver clicks Approve and the BPM workflow negotiates routing/escalation.
/// </para>
///
/// <para>
/// The envelope carries NO authority of its own. It is a <em>claim</em> that a matching
/// payment was approved in the queue. The force-settle executor MUST independently
/// re-verify that claim server-side against the approvals store before it moves funds:
/// the approval must exist, be in <c>Approved</c> status, match this payment's amount /
/// currency / beneficiary exactly, and its single-use nonce must be unconsumed. Any
/// mismatch, missing approval, or replayed nonce fails closed. Deployment and go-live are
/// NOT gated by this — only the live-money action is.
/// </para>
/// </summary>
public sealed record ForcedSettlementApprovalEnvelope
{
    /// <summary>Id of the approvals-queue request (ApprovalRequest.RequestId) this action is bound to.</summary>
    public required string ApprovalRequestId { get; init; }

    /// <summary>Payment identity — must match the persisted settlement transaction.</summary>
    public required string KoreId { get; init; }

    /// <summary>Optional UETR — when present, must match the persisted settlement transaction.</summary>
    public string? Uetr { get; init; }

    /// <summary>Authoritative amount the approvers voted on. Must equal the persisted transaction amount.</summary>
    public required decimal Amount { get; init; }

    /// <summary>ISO currency the approvers voted on. Must equal the persisted transaction currency.</summary>
    public required string Currency { get; init; }

    /// <summary>Beneficiary account the approvers voted on. Must equal the persisted transaction beneficiary.</summary>
    public required string BeneficiaryAccount { get; init; }

    /// <summary>
    /// Single-use nonce. A consumed nonce fails closed so an approval cannot be replayed to
    /// authorize a second settlement.
    /// </summary>
    public required string Nonce { get; init; }

    /// <summary>Correlation id threaded through the approval → force-settle → audit chain.</summary>
    public required string CorrelationId { get; init; }
}
