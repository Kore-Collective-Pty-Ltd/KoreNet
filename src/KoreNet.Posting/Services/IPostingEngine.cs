using KoreNet.Posting.Models;

namespace KoreNet.Posting.Services;

/// <summary>
/// Posting engine interface for Phase 2 ledger posting operations
/// Version: 7777.7.7 - Bank-Grade Ledger Posting Logic
/// 
/// Posting only allowed in ACTIVE state
/// All postings auditable with hash chaining
/// </summary>
public interface IPostingEngine
{
    /// <summary>
    /// Apply a posting entry (debit or credit)
    /// </summary>
    Task<PostingResponse> ApplyPostingAsync(PostingApplyRequest request, CancellationToken ct = default);

    /// <summary>
    /// Check admissibility of a posting before applying
    /// </summary>
    Task<AdmissibilityCheckResponse> CheckAdmissibilityAsync(AdmissibilityCheckRequest request, CancellationToken ct = default);

    /// <summary>
    /// Get current balance snapshot for a vault
    /// </summary>
    Task<BalanceSnapshot> GetBalanceSnapshotAsync(string vaultId, string epochId, CancellationToken ct = default);

    /// <summary>
    /// Reconcile vault balance against expected value
    /// </summary>
    Task<ReconciliationResponse> ReconcileAsync(ReconciliationRequest request, CancellationToken ct = default);

    /// <summary>
    /// Get posting history for a vault
    /// </summary>
    Task<PostingHistoryResponse> GetPostingHistoryAsync(PostingHistoryRequest request, CancellationToken ct = default);

    /// <summary>
    /// Get a specific posting entry by ID
    /// </summary>
    Task<PostingEntry?> GetPostingByIdAsync(string postingId, CancellationToken ct = default);

    /// <summary>
    /// Verify posting hash chain integrity
    /// </summary>
    Task<bool> VerifyHashChainAsync(string vaultId, string epochId, CancellationToken ct = default);
}
