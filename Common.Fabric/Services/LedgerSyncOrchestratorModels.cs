using System;
using System.Collections.Generic;

namespace Common.Fabric.Services
{
    public class LedgerSyncRequest
    {
        public bool IncludeKoreLedger { get; set; } = true;
        public bool IncludeCoreLedger { get; set; } = true;
        public bool IncludeULL { get; set; } = true;
        public bool IncludeUAL { get; set; } = true;
        public bool IncludeUBL { get; set; } = true;
        public bool IncludeKoreChain { get; set; } = true;
        public bool SyncVaults { get; set; } = true;
        public bool BroadcastAfterSync { get; set; } = true;
        public string RequestedBy { get; set; } = string.Empty;
        public Dictionary<string, object> AdditionalOptions { get; set; } = new();
    }

    public class LedgerSyncResult
    {
        public string SyncId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalLedgersSynced { get; set; }
        public long TotalEntriesSynced { get; set; }
        public List<LedgerSyncStepResult> SyncSteps { get; set; } = new();
        public VaultSyncResult? VaultSyncResult { get; set; }
        public BroadcastResult? BroadcastResult { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class LedgerSyncStepResult
    {
        public string? ErrorMessage { get; set; }
        public string LedgerType { get; set; } = string.Empty;
        public bool Success { get; set; }
        public long EntriesSynced { get; set; }
        public string SyncHash { get; set; } = string.Empty;
        public DateTime SyncedAt { get; set; }
        public Dictionary<string, object> AdditionalData { get; set; } = new();
    }

    public class VaultSyncResult
    {
        public bool Success { get; set; }
        public int TotalVaultsSynced { get; set; }
        public List<VaultTypeSyncResult> VaultTypeResults { get; set; } = new();
        public DateTime SyncedAt { get; set; }
    }

    public class VaultTypeSyncResult
    {
        public string? ErrorMessage { get; set; }
        public string VaultType { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int VaultCount { get; set; }
        public string SyncHash { get; set; } = string.Empty;
    }

    public class LedgerMergeRequest
    {
        public string MergeMode { get; set; } = "PERMANENT";
        public string TargetLedger { get; set; } = "MasterLedger";
        public List<string> SourceLedgers { get; set; } = new();
        public string RequestedBy { get; set; } = string.Empty;
        public bool ValidateBeforeMerge { get; set; } = true;
        public bool AnchorToBlockchain { get; set; } = true;
    }

    public class LedgerMergeResult
    {
        public string MergeId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalSourceLedgers { get; set; }
        public int SuccessfulMerges { get; set; }
        public long TotalEntriesMerged { get; set; }
        public List<LedgerMergeStepResult> MergeSteps { get; set; } = new();
        public LedgerReconciliationResult? ReconciliationResult { get; set; }
        public BlockchainAnchorResult? BlockchainAnchor { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class LedgerMergeStepResult
    {
        public string? ErrorMessage { get; set; }
        public string SourceLedger { get; set; } = string.Empty;
        public string TargetLedger { get; set; } = string.Empty;
        public bool Success { get; set; }
        public long EntriesMerged { get; set; }
        public string MergeHash { get; set; } = string.Empty;
        public DateTime MergedAt { get; set; }
    }

    public class LedgerReconciliationResult
    {
        public string? ErrorMessage { get; set; }
        public bool Success { get; set; }
        public long MatchedEntries { get; set; }
        public long UnmatchedEntries { get; set; }
        public decimal VarianceAmount { get; set; }
        public string ReconciliationHash { get; set; } = string.Empty;
        public DateTime ReconciledAt { get; set; }
    }

    public class BlockchainAnchorResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public string Chain { get; set; } = string.Empty;
        public DateTime AnchoredAt { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string? AnchorId { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BroadcastRequest
    {
        public string BroadcastType { get; set; } = string.Empty;
        public string Payload { get; set; } = string.Empty;
        public List<string> Targets { get; set; } = new();
        public bool RequireAcknowledgment { get; set; } = true;
        public int TimeoutSeconds { get; set; } = 30;
    }

    public class BroadcastResult
    {
        public string BroadcastId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int SuccessfulBroadcasts { get; set; }
        public int FailedBroadcasts { get; set; }
        public List<BroadcastTargetResult> TargetResults { get; set; } = new();
        public List<string> Errors { get; set; } = new();
    }

    public class BroadcastTargetResult
    {
        public string Target { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime AcknowledgedAt { get; set; }
        public string ResponseCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class OmniVisionGodModeRequest
    {
        public string Mode { get; set; } = "OMNIVISION_GODMODE";
        public TimeSpan Duration { get; set; } = TimeSpan.FromHours(48);
        public bool EnableUniversalVisibility { get; set; } = true;
        public bool EnableOmniversalSync { get; set; } = true;
        public bool EnableQuantumAudit { get; set; } = true;
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class OmniVisionGodModeResult
    {
        public string ActivationId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Mode { get; set; } = string.Empty;
        public TimeSpan Duration { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public List<OmniVisionActivationStep> ActivationSteps { get; set; } = new();
        public List<string> ActiveFeatures { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    public class OmniVisionActivationStep
    {
        public string FeatureName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime ActivatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class GBCCLaunchRequest
    {
        public string LaunchMode { get; set; } = "FULL_LAUNCH";
        public bool HandOverReigns { get; set; } = true;
        public string HandoverTarget { get; set; } = "KoreSocietySovereignDAOCooperative";
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class GBCCLaunchResult
    {
        public string LaunchId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public List<GBCCLaunchStep> LaunchSteps { get; set; } = new();
        public List<string> ActiveSystems { get; set; } = new();
        public HandoverResult? HandoverResult { get; set; }
        public BroadcastResult? LaunchBroadcast { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class GBCCLaunchStep
    {
        public string SystemName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime InitializedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class HandoverResult
    {
        public string? ErrorMessage { get; set; }
        public bool Success { get; set; }
        public string HandoverTarget { get; set; } = string.Empty;
        public DateTime HandoverTime { get; set; }
        public string ConfirmationHash { get; set; } = string.Empty;
    }

    public class SovereigntyAssertionRequest
    {
        public string AssertionType { get; set; } = "GLOBAL_SOVEREIGNTY";
        public bool EnableMindfulTruth { get; set; } = true;
        public bool EnablePowerAssertion { get; set; } = true;
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class SovereigntyAssertionResult
    {
        public string AssertionId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public List<SovereigntyAssertionStep> AssertionSteps { get; set; } = new();
        public List<string> ActiveAssertions { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
        public BroadcastResult? AssertionBroadcast { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class SovereigntyAssertionStep
    {
        public string AssertionType { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime AssertedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
