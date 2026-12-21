using KoreNet.AccountsOrchestrator.Module.Models;

namespace KoreNet.AccountsOrchestrator.Module.Interfaces;

public interface ILedgerSyncService
{
    Task<ReconciliationReport> SyncAndReconcileAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<List<LedgerRecord>> SyncToKoreLedgerAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<List<LedgerRecord>> SyncToCoreLedgerAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<MergeResult> MergeLedgersAsync(List<LedgerRecord> koreLedger, List<LedgerRecord> coreLedger, CancellationToken cancellationToken = default);
}

public interface IBroadcastService
{
    Task<BroadcastReport> BroadcastAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<BroadcastTargetResult> BroadcastToULLAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<BroadcastTargetResult> BroadcastToUBLAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<BroadcastTargetResult> BroadcastToUALAsync(BankCase bankCase, CancellationToken cancellationToken = default);
}

public interface IKoreChainAnchorService
{
    Task<AnchorReceipt> AnchorCapabilityProofAsync(CapabilityProofArtifact proof, CancellationToken cancellationToken = default);
    Task<AnchorReceipt> AnchorSignedMandateAsync(MandateLetter mandate, CancellationToken cancellationToken = default);
    Task<AnchorReceipt> AnchorReconciliationAsync(ReconciliationReport report, CancellationToken cancellationToken = default);
    Task<AnchorReceipt> AnchorBroadcastReceiptAsync(BroadcastReport report, CancellationToken cancellationToken = default);
    Task<AnchorReceipt> AnchorEvidenceHashAsync(string evidenceHash, string evidenceType, string sourceId, CancellationToken cancellationToken = default);
    Task<bool> CanAnchorAsync(BankCase bankCase, CancellationToken cancellationToken = default);
}

public interface IUVEventService
{
    Task EmitEventAsync(UVEvent uvEvent, CancellationToken cancellationToken = default);
    Task EmitBankCaseStartedAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitCapabilityProofCompleteAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitProfileLinkCompleteAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitPackReadyForSignatureAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitAwaitingHumanAckAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitSubmittedAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitAwaitingBankConfirmationAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitVerifiedAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitReconciledAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitBroadcastCompleteAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitAnchoredAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task EmitDeltaAppliedAsync(Delta delta, DeltaImpactReport report, CancellationToken cancellationToken = default);
    Task EmitErrorAsync(BankCase bankCase, string errorMessage, CancellationToken cancellationToken = default);
}
