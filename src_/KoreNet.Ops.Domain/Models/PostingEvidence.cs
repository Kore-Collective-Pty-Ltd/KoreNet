namespace KoreNet.Ops.Domain.Models;

using KoreNet.Ops.Domain.Enums;

public sealed class PostingEvidence
{
    public required string TransactionId { get; init; }
    public required string KoreId { get; init; }
    public required string CorrelationId { get; init; }
    public PostingStatus Status { get; private set; } = PostingStatus.PENDING;
    public ReasonCode Reason { get; private set; } = ReasonCode.NONE;
    public required DateTimeOffset Timestamp { get; init; }
    public required List<EvidenceItem> Items { get; init; }
    public string? LedgerHash { get; init; }
    public string? Uetr { get; init; }
    public string? LickSignatureHash { get; init; }

    public PostingEvidence Evaluate()
    {
        if (Items.Count == 0)
        {
            Status = PostingStatus.FAILED;
            Reason = ReasonCode.EVIDENCE_MISSING;
            return this;
        }

        bool allComplete = Items.TrueForAll(i => i.IsPresent && i.IsValid);
        bool anyExpired = Items.Exists(i => i.IsExpired);

        if (anyExpired)
        {
            Status = PostingStatus.FAILED;
            Reason = ReasonCode.EVIDENCE_EXPIRED;
            return this;
        }

        if (!allComplete)
        {
            bool hasReasonArtifacts = Items
                .Where(i => !i.IsPresent || !i.IsValid)
                .All(i => !string.IsNullOrWhiteSpace(i.ReasonArtifact));

            if (hasReasonArtifacts)
            {
                Status = PostingStatus.HELD;
                Reason = ReasonCode.EVIDENCE_INCOMPLETE;
            }
            else
            {
                Status = PostingStatus.FAILED;
                Reason = ReasonCode.EVIDENCE_INCOMPLETE;
            }

            return this;
        }

        Status = PostingStatus.POSTED;
        Reason = ReasonCode.NONE;
        return this;
    }

    public void MarkHeld(ReasonCode reason)
    {
        Status = PostingStatus.HELD;
        Reason = reason;
    }

    public void MarkFailed(ReasonCode reason)
    {
        Status = PostingStatus.FAILED;
        Reason = reason;
    }
}
