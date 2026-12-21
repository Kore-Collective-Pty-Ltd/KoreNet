using System.Text.Json;

namespace Fabric.LedgerApi.Models;

public sealed record FabricLedgerProcessRequest(string Operation, JsonElement Parameters);

public sealed record FabricLedgerEntryRequest(
    string EntryId,
    string EntryType,
    string AccountId,
    decimal Amount,
    string Currency,
    string DebitAccount,
    string CreditAccount,
    string Reference,
    string? Description,
    string LedgerHash,
    DateTime? CreatedAt,
    Dictionary<string, string>? Metadata = null);

public sealed record FabricLedgerTransactionRequest(
    string LogId,
    string TransactionId,
    string TransactionType,
    string SourceAccount,
    string DestinationAccount,
    decimal Amount,
    string Currency,
    string Status,
    string TxHash,
    DateTime? CreatedAt,
    Dictionary<string, string>? Metadata = null);

public sealed record FabricLedgerSyncRequest(
    string TargetSystem,
    string? LastSyncHash,
    int BatchSize);

public sealed record FabricLedgerAuditRequest(
    string AuditId,
    string Action,
    string ActorId,
    string ResourceType,
    string ResourceId,
    string? OldValue,
    string? NewValue,
    string? IpAddress,
    string AuditHash,
    DateTime? CreatedAt,
    Dictionary<string, string>? Context = null);

public sealed record FabricLedgerReconciliationRequest(
    string ReconciliationId,
    string SourceLedger,
    string TargetLedger,
    DateTime StartDate,
    DateTime EndDate);

public sealed record FabricBlockchainAnchorRequest(
    string AnchorId,
    string Chain,
    string DataHash);

public sealed record FabricLedgerEntryResponse(
    string EntryId,
    string EntryType,
    string AccountId,
    decimal Amount,
    string Currency,
    string DebitAccount,
    string CreditAccount,
    string Reference,
    string Description,
    string LedgerHash,
    DateTime CreatedAt,
    string ExecutionMode,
    bool Replayed);

public sealed record FabricLedgerTransactionResponse(
    string LogId,
    string TransactionId,
    string TransactionType,
    string Status,
    string TxHash,
    DateTime CreatedAt,
    string ExecutionMode,
    bool Replayed);

public sealed record FabricLedgerSyncResponse(
    int EntriesSynced,
    string SyncHash,
    bool HasMore,
    string TargetSystem,
    DateTime SyncedAt,
    string ExecutionMode,
    bool Replayed);

public sealed record FabricLedgerAuditResponse(
    string AuditId,
    string Action,
    string ActorId,
    string ResourceType,
    string ResourceId,
    string? OldValue,
    string? NewValue,
    string? IpAddress,
    string AuditHash,
    DateTime CreatedAt,
    string ExecutionMode,
    bool Replayed);

public sealed record FabricLedgerReconciliationResponse(
    string ReconciliationId,
    string Status,
    int ProgressPercent,
    int MatchedEntries,
    int UnmatchedEntries,
    IReadOnlyList<string> Discrepancies,
    DateTime StartedAt,
    DateTime? CompletedAt,
    string ExecutionMode,
    bool Replayed);

public sealed record FabricLedgerBoardResponse(
    string Status,
    string ExecutionMode,
    int EntryCount,
    int AccountCount,
    int TransactionCount,
    int AuditEntryCount,
    int ReconciliationCount,
    int CompletedReconciliationCount,
    int UnmatchedEntryCount,
    DateTime? LatestEntryAt,
    DateTime? LatestTransactionAt,
    DateTime? LatestAuditAt,
    DateTime? LatestReconciliationAt,
    string BlockchainAnchoringStatus,
    int VerifiedExternalAnchorCount,
    bool MovementExecuted,
    DateTime GeneratedAtUtc);

public sealed record FabricInstitutionTopologyResponse(
    string InstitutionKey,
    string DisplayName,
    string? Bic,
    string IdentityStatus,
    string TopologyRegistrationStatus,
    string ExternalTrustStatus,
    string CredentialStatus,
    string FabricLedgerStatus,
    string? ReadinessBlocker,
    bool TransactionExecutionEnabled,
    string ExecutionMode,
    string EvidenceSource);

public sealed record FabricInstitutionTopologyBoardResponse(
    string TrustedTopologyStatus,
    string FabricLedgerStatus,
    int InstitutionCount,
    int ExternalValidationRequiredCount,
    int IdentityConflictCount,
    bool MovementExecuted,
    DateTime GeneratedAtUtc,
    IReadOnlyList<FabricInstitutionTopologyResponse> Institutions);

public sealed record LedgerWriteContext(Guid CorrelationId, string IdempotencyKey);

public sealed class LedgerRequestException(string message) : Exception(message);
public sealed class LedgerIdempotencyConflictException(string message) : Exception(message);