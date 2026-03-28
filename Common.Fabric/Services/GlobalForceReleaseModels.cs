using System;
using System.Collections.Generic;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Global Force Release Models - Version 77777.7.7
    /// Supports force release operations with override auth/ack for all vault types.
    /// </summary>

    /// <summary>
    /// Vault types supported for global force release operations.
    /// </summary>
    public enum GlobalForceVaultType
    {
        Standard = 0,
        PayLockX = 1,
        Institutional = 2,
        Sovereign = 3,
        Reserve = 4,
        Perpetual = 5,
        Callable = 6,
        Infinity = 7,
        Exchange = 8,
        Mirror = 9,
        CryptoWallet = 10,
        FiatWallet = 11,
        Escrow = 12,
        Nostro = 13,
        Bridge = 14,
        All = 99
    }

    /// <summary>
    /// Force override context for bypassing auth/ack gates.
    /// </summary>
    public class ForceOverrideContext
    {
        /// <summary>
        /// Bypass preservation rules (ReleaseGuardService).
        /// </summary>
        public bool BypassPreservation { get; set; }

        /// <summary>
        /// Bypass gate authorization (ModeEnforcer gate checks).
        /// </summary>
        public bool BypassGate { get; set; }

        /// <summary>
        /// Bypass human acknowledgment requirements.
        /// </summary>
        public bool BypassHumanAck { get; set; }

        /// <summary>
        /// Bypass LICK signature validation.
        /// </summary>
        public bool BypassLickValidation { get; set; }

        /// <summary>
        /// Bypass idempotency checks (allow re-execution).
        /// </summary>
        public bool BypassIdempotency { get; set; }

        /// <summary>
        /// Override reason (mandatory for audit trail).
        /// </summary>
        public string OverrideReason { get; set; } = string.Empty;

        /// <summary>
        /// Actor identity performing the force operation.
        /// </summary>
        public string Actor { get; set; } = string.Empty;

        /// <summary>
        /// Actor role (e.g., "superadmin", "governor", "treasury").
        /// </summary>
        public string ActorRole { get; set; } = string.Empty;

        /// <summary>
        /// Timestamp of the force override request.
        /// </summary>
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;

        /// <summary>
        /// Creates a full force override context (all bypasses enabled).
        /// </summary>
        public static ForceOverrideContext FullForce(string actor, string reason, string role = "superadmin")
        {
            return new ForceOverrideContext
            {
                BypassPreservation = true,
                BypassGate = true,
                BypassHumanAck = true,
                BypassLickValidation = true,
                BypassIdempotency = true,
                OverrideReason = reason,
                Actor = actor,
                ActorRole = role,
                RequestedAt = DateTime.UtcNow
            };
        }
    }

    /// <summary>
    /// Request for global force release operation with comprehensive override capabilities.
    /// Note: Named differently from GlobalForceReleaseRequest in GlobalReleaseOrchestrator.cs to avoid conflicts.
    /// </summary>
    public class GlobalForceReleaseOperationRequest
    {
        /// <summary>
        /// Unique operation ID for tracking.
        /// </summary>
        public string OperationId { get; set; } = string.Empty;

        /// <summary>
        /// Idempotency key for the operation.
        /// </summary>
        public string IdempotencyKey { get; set; } = string.Empty;

        /// <summary>
        /// Target vault types to release (empty = all types).
        /// </summary>
        public List<GlobalForceVaultType> TargetVaultTypes { get; set; } = new();

        /// <summary>
        /// Specific vault IDs to release (empty = all vaults of specified types).
        /// </summary>
        public List<string> TargetVaultIds { get; set; } = new();

        /// <summary>
        /// Currencies to release (empty = all currencies).
        /// </summary>
        public List<string> Currencies { get; set; } = new();

        /// <summary>
        /// Force override context with bypass flags.
        /// </summary>
        public ForceOverrideContext ForceContext { get; set; } = new();

        /// <summary>
        /// Whether to generate comprehensive documentation.
        /// </summary>
        public bool GenerateDocumentation { get; set; } = true;

        /// <summary>
        /// Whether to include digital notarization.
        /// </summary>
        public bool IncludeDigitalNotarization { get; set; } = true;

        /// <summary>
        /// Whether to broadcast to ULL after release.
        /// </summary>
        public bool BroadcastToUll { get; set; } = true;

        /// <summary>
        /// Whether to sync with master vault after release.
        /// </summary>
        public bool SyncWithMasterVault { get; set; } = true;

        /// <summary>
        /// Whether to reinstate pairings after release.
        /// </summary>
        public bool ReinstatePairings { get; set; } = true;

        /// <summary>
        /// Accounts to preserve even during force release.
        /// </summary>
        public List<string> PreserveAccounts { get; set; } = new();

        /// <summary>
        /// Additional metadata for the operation.
        /// </summary>
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Individual vault release result.
    /// </summary>
    public class VaultReleaseResult
    {
        public string VaultId { get; set; } = string.Empty;
        public GlobalForceVaultType VaultType { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal AmountReleased { get; set; }
        public decimal PreviousBalance { get; set; }
        public decimal NewBalance { get; set; }
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime ReleasedAt { get; set; }
        public string? UllBroadcastHash { get; set; }
        public string? DocumentId { get; set; }
        public List<string> Steps { get; set; } = new();
    }

    /// <summary>
    /// Result of global force release operation with comprehensive details.
    /// Note: Named differently from GlobalForceReleaseResult in GlobalReleaseOrchestrator.cs to avoid conflicts.
    /// </summary>
    public class GlobalForceReleaseOperationResult
    {
        /// <summary>
        /// Unique operation ID.
        /// </summary>
        public string OperationId { get; set; } = string.Empty;

        /// <summary>
        /// Idempotency key used.
        /// </summary>
        public string IdempotencyKey { get; set; } = string.Empty;

        /// <summary>
        /// Overall success status.
        /// </summary>
        public bool Success { get; set; }

        /// <summary>
        /// Operation status (e.g., "completed", "partial", "failed").
        /// </summary>
        public string Status { get; set; } = string.Empty;

        /// <summary>
        /// Start timestamp.
        /// </summary>
        public DateTime StartedAt { get; set; }

        /// <summary>
        /// Completion timestamp.
        /// </summary>
        public DateTime CompletedAt { get; set; }

        /// <summary>
        /// Duration of the operation.
        /// </summary>
        public TimeSpan Duration => CompletedAt - StartedAt;

        /// <summary>
        /// Total vaults processed.
        /// </summary>
        public int TotalVaultsProcessed { get; set; }

        /// <summary>
        /// Successful releases count.
        /// </summary>
        public int SuccessfulReleases { get; set; }

        /// <summary>
        /// Failed releases count.
        /// </summary>
        public int FailedReleases { get; set; }

        /// <summary>
        /// Skipped releases count (preserved accounts).
        /// </summary>
        public int SkippedReleases { get; set; }

        /// <summary>
        /// Total amount released by currency.
        /// </summary>
        public Dictionary<string, decimal> TotalReleasedByCurrency { get; set; } = new();

        /// <summary>
        /// Individual vault release results.
        /// </summary>
        public List<VaultReleaseResult> VaultResults { get; set; } = new();

        /// <summary>
        /// Execution steps performed.
        /// </summary>
        public List<GlobalForceReleaseStep> Steps { get; set; } = new();

        /// <summary>
        /// Generated documents.
        /// </summary>
        public List<string> DocumentsGenerated { get; set; } = new();

        /// <summary>
        /// ULL broadcast results.
        /// </summary>
        public GlobalForceUllBroadcastResult? UllBroadcast { get; set; }

        /// <summary>
        /// Master vault sync result.
        /// </summary>
        public GlobalForceMasterVaultSyncResult? MasterVaultSync { get; set; }

        /// <summary>
        /// Errors encountered.
        /// </summary>
        public List<string> Errors { get; set; } = new();

        /// <summary>
        /// Force override context used.
        /// </summary>
        public ForceOverrideContext ForceContext { get; set; } = new();

        /// <summary>
        /// Audit trail ID.
        /// </summary>
        public string AuditTrailId { get; set; } = string.Empty;

        /// <summary>
        /// Confirmation hash for the operation.
        /// </summary>
        public string ConfirmationHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// Step in the global force release workflow.
    /// </summary>
    public class GlobalForceReleaseStep
    {
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string? Details { get; set; }
        public string? TraceId { get; set; }
    }

    /// <summary>
    /// ULL broadcast result for global force release.
    /// </summary>
    public class GlobalForceUllBroadcastResult
    {
        public bool Success { get; set; }
        public string BroadcastId { get; set; } = string.Empty;
        public string TxHash { get; set; } = string.Empty;
        public List<string> TargetSystems { get; set; } = new();
        public Dictionary<string, bool> SystemResults { get; set; } = new();
        public DateTime BroadcastedAt { get; set; }
    }

    /// <summary>
    /// Master vault sync result for global force release.
    /// </summary>
    public class GlobalForceMasterVaultSyncResult
    {
        public bool Success { get; set; }
        public string SyncId { get; set; } = string.Empty;
        public int VaultsSynced { get; set; }
        public DateTime SyncedAt { get; set; }
        public string? Error { get; set; }
    }
}
