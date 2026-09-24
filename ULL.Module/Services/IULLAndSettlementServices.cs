namespace ULL.Module.Services;

/// <summary>
/// Universal Ledger Layer — broadcast, synchronise, and attest ledger entries
/// across all KoreNet nodes, chains, and correspondent systems.
/// </summary>
public interface IULLBroadcastService
{
    // Ledger Broadcast
    Task<UllBroadcastResultDto> BroadcastEntryAsync(UllBroadcastRequestDto request, CancellationToken cancellationToken = default);
    Task<UllBroadcastResultDto> BroadcastBatchAsync(UllBatchBroadcastRequestDto request, CancellationToken cancellationToken = default);
    Task<UllSyncResultDto> SynchroniseNodeAsync(string nodeId, DateTime from, CancellationToken cancellationToken = default);

    // Entry Attestation
    Task<UllAttestationDto> AttestEntryAsync(string entryId, string attestingNodeId, string lickSignature, CancellationToken cancellationToken = default);
    Task<UllAttestationDto> GetAttestationStatusAsync(string entryId, CancellationToken cancellationToken = default);
    Task<UllFinalityDto> GetFinalityAsync(string entryId, int requiredAttestations, CancellationToken cancellationToken = default);

    // Ledger Query
    Task<UllEntryDto?> GetEntryAsync(string entryId, CancellationToken cancellationToken = default);
    Task<UllQueryResultDto> QueryEntriesAsync(UllQueryRequestDto request, CancellationToken cancellationToken = default);
    Task<UllNodeStatusDto[]> GetNodeStatusAsync(CancellationToken cancellationToken = default);
}

/// <summary>
/// KoreSettlement — net settlement engine. Calculates bilateral/multilateral
/// net positions, drives RTGS, SWIFT, and KoreChain final settlement.
/// </summary>
public interface IKoreSettlementService
{
    Task<SettlementRunResultDto> RunDailyNetSettlementAsync(string settlementWindow, string[] corridors, CancellationToken cancellationToken = default);
    Task<SettlementRunResultDto> RunIntraDaySettlementAsync(string batchId, string corridor, CancellationToken cancellationToken = default);
    Task<NetPositionResultDto> CalculateNetPositionsAsync(string window, string corridor, CancellationToken cancellationToken = default);
    Task<SettlementInstructionDto[]> GenerateSettlementInstructionsAsync(string window, string corridor, CancellationToken cancellationToken = default);
    Task<SettlementFinalityDto> ConfirmSettlementFinalityAsync(string settlementId, string confirmingNodeId, CancellationToken cancellationToken = default);
    Task<ReconciliationResultDto> ReconcileSettlementAsync(string settlementId, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record UllBroadcastRequestDto(string EntryId, string EntryType, string CorrelationId, decimal? Amount, string? Currency, Dictionary<string, object> Payload, string LickSignature, string[] TargetNodeIds);
public record UllBatchBroadcastRequestDto(string BatchId, UllBroadcastRequestDto[] Entries, string CorrelationId);
public record UllQueryRequestDto(string? EntryType, string? CorrelationId, DateTime? From, DateTime? To, int Page, int PageSize);

public record UllBroadcastResultDto(bool Success, string EntryId, string[] BroadcastedToNodes, int FailedNodes, string Status, DateTime BroadcastAt);
public record UllSyncResultDto(bool Success, string NodeId, int EntriesSynced, int EntriesSkipped, DateTime SyncedAt);
public record UllAttestationDto(string EntryId, string AttestingNodeId, string LickSignature, bool IsValid, DateTime AttestedAt);
public record UllFinalityDto(bool IsFinal, string EntryId, int Attestations, int Required, DateTime? FinalizedAt);
public record UllEntryDto(string EntryId, string EntryType, string CorrelationId, decimal? Amount, string? Currency, Dictionary<string, object> Payload, int AttestationCount, string Status, DateTime CreatedAt);
public record UllQueryResultDto(UllEntryDto[] Entries, int TotalCount, int Page, int PageSize);
public record UllNodeStatusDto(string NodeId, string Status, DateTime LastSeen, int LagMs, string Region);

public record SettlementRunResultDto(bool Success, string SettlementRunId, string Window, string Corridor, int TransactionCount, decimal GrossAmount, decimal NetAmount, string Currency, DateTime SettledAt);
public record NetPositionResultDto(string Window, string Corridor, Dictionary<string, decimal> NetByParticipant, decimal TotalNetDebit, decimal TotalNetCredit, string Currency, DateTime CalculatedAt);
public record SettlementInstructionDto(string InstructionId, string DebtorId, string CreditorId, decimal Amount, string Currency, string Rail, string SettlementAccount, string UetrRef);
public record SettlementFinalityDto(bool IsFinal, string SettlementId, string ConfirmingNodeId, DateTime FinalizedAt);
public record ReconciliationResultDto(bool IsReconciled, string SettlementId, int MatchedCount, int ExceptionCount, string[] ExceptionIds, DateTime ReconciledAt);
