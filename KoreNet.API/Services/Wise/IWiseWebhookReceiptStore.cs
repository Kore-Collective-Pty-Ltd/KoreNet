namespace KoreNet.API.Services.Wise;

public interface IWiseWebhookReceiptStore
{
    /// <summary>
    /// Persists the receipt. A verified receipt whose payload hash is already
    /// stored returns <see cref="WiseWebhookRecordResult.IsDuplicate"/> and is not stored again.
    /// </summary>
    Task<WiseWebhookRecordResult> RecordAsync(WiseWebhookReceipt receipt, CancellationToken ct = default);

    /// <summary>Claims up to <paramref name="max"/> RECEIVED receipts (or stale PROCESSING claims).</summary>
    Task<IReadOnlyList<WiseWebhookReceipt>> ClaimPendingAsync(int max, TimeSpan staleClaim, CancellationToken ct = default);

    Task CompleteAsync(Guid id, string status, string? reason, string? correlationId, string? targetState, CancellationToken ct = default);

    /// <summary>Returns a claimed receipt to RECEIVED for retry, or FAILED once attempts are exhausted.</summary>
    Task ReleaseAsync(Guid id, string reason, int maxAttempts, CancellationToken ct = default);

    /// <summary>Latest occurred_at already applied for this resource, used to hold out-of-order events.</summary>
    Task<DateTimeOffset?> LatestAppliedOccurredAtAsync(string resourceType, string resourceId, CancellationToken ct = default);
}
