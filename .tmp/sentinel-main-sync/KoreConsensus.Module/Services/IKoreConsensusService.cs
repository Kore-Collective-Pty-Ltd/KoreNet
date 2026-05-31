namespace KoreConsensus.Module.Services;

/// <summary>
/// KoreNet sovereign consensus engine — validator set management, block proposal,
/// vote collection, finality confirmation, slashing, and epoch transitions.
/// </summary>
public interface IKoreConsensusService
{
    // ── Validator Set ─────────────────────────────────────────────────────────
    Task<RegisterValidatorResultDto>  RegisterValidatorAsync(RegisterValidatorRequestDto request, CancellationToken ct = default);
    Task<ValidatorActionResultDto>    DeregisterValidatorAsync(string validatorId, string correlationId, CancellationToken ct = default);
    Task<ValidatorInfoDto>            GetValidatorAsync(string validatorId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ValidatorInfoDto>> GetActiveValidatorsAsync(string correlationId, CancellationToken ct = default);
    Task<ValidatorActionResultDto>    UpdateValidatorStakeAsync(string validatorId, decimal newStake, string correlationId, CancellationToken ct = default);
    Task<SlashResultDto>              SlashValidatorAsync(SlashRequestDto request, CancellationToken ct = default);

    // ── Block Proposal ────────────────────────────────────────────────────────
    Task<ProposeBlockResultDto>       ProposeBlockAsync(ProposeBlockRequestDto request, CancellationToken ct = default);
    Task<BlockInfoDto>                GetBlockAsync(long blockHeight, string correlationId, CancellationToken ct = default);
    Task<BlockInfoDto>                GetLatestBlockAsync(string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<BlockInfoDto>> GetBlockRangeAsync(long fromHeight, long toHeight, string correlationId, CancellationToken ct = default);

    // ── Voting & Finality ─────────────────────────────────────────────────────
    Task<VoteResultDto>               CastVoteAsync(CastVoteRequestDto request, CancellationToken ct = default);
    Task<VoteStatusDto>               GetVoteStatusAsync(string proposalId, string correlationId, CancellationToken ct = default);
    Task<FinalityResultDto>           ConfirmFinalityAsync(string blockHash, string correlationId, CancellationToken ct = default);
    Task<bool>                        IsBlockFinalAsync(string blockHash, string correlationId, CancellationToken ct = default);

    // ── Epochs ────────────────────────────────────────────────────────────────
    Task<EpochInfoDto>                GetCurrentEpochAsync(string correlationId, CancellationToken ct = default);
    Task<EpochInfoDto>                GetEpochAsync(long epochNumber, string correlationId, CancellationToken ct = default);
    Task<EpochTransitionResultDto>    TriggerEpochTransitionAsync(string correlationId, CancellationToken ct = default);
    Task<ConsensusHealthDto>          GetConsensusHealthAsync(string correlationId, CancellationToken ct = default);
}

// ── DTOs ─────────────────────────────────────────────────────────────────────

public record RegisterValidatorRequestDto(
    string NodeId, string PublicKey, decimal InitialStake,
    string Endpoint, string ValidatorName, string CorrelationId);

public record RegisterValidatorResultDto(
    bool Success, string ValidatorId, string Status,
    decimal Stake, DateTime RegisteredAt, string? ErrorMessage);

public record ValidatorInfoDto(
    string ValidatorId, string NodeId, string PublicKey,
    string Status, decimal Stake, decimal SlashedAmount,
    long BlocksProposed, long BlocksMissed, DateTime RegisteredAt);

public record ValidatorActionResultDto(
    bool Success, string ValidatorId, string NewStatus,
    DateTime ProcessedAt, string? ErrorMessage);

public record SlashRequestDto(
    string ValidatorId, string Reason, decimal SlashAmount,
    string Evidence, string CorrelationId);

public record SlashResultDto(
    bool Success, string ValidatorId, decimal AmountSlashed,
    decimal RemainingStake, string Reason, DateTime SlashedAt, string? ErrorMessage);

public record ProposeBlockRequestDto(
    string ValidatorId, string ValidatorSignature,
    IReadOnlyList<string> TransactionIds, string ParentHash, string CorrelationId);

public record ProposeBlockResultDto(
    bool Success, string BlockHash, long BlockHeight,
    string ProposerValidatorId, int TransactionCount,
    DateTime ProposedAt, string? ErrorMessage);

public record BlockInfoDto(
    string BlockHash, long BlockHeight, string ParentHash,
    string ProposerValidatorId, int TransactionCount,
    bool IsFinal, DateTime Timestamp, long EpochNumber);

public record CastVoteRequestDto(
    string ValidatorId, string ProposalId, string BlockHash,
    bool InFavour, string Signature, string CorrelationId);

public record VoteResultDto(
    bool Success, string VoteId, string ProposalId,
    string ValidatorId, bool InFavour, DateTime VotedAt, string? ErrorMessage);

public record VoteStatusDto(
    string ProposalId, string BlockHash, int TotalVotes,
    int VotesInFavour, int VotesAgainst, decimal QuorumPct,
    bool QuorumReached, bool IsApproved, DateTime LastUpdated);

public record FinalityResultDto(
    bool Success, string BlockHash, long BlockHeight,
    bool IsFinal, int ConfirmingValidators, DateTime FinalizedAt, string? ErrorMessage);

public record EpochInfoDto(
    long EpochNumber, long StartBlock, long EndBlock,
    int ValidatorCount, decimal TotalStake, DateTime StartedAt, DateTime? EndedAt);

public record EpochTransitionResultDto(
    bool Success, long NewEpochNumber, int ValidatorsAdded,
    int ValidatorsRemoved, DateTime TransitionedAt, string? ErrorMessage);

public record ConsensusHealthDto(
    bool IsHealthy, int ActiveValidators, int MinRequiredValidators,
    decimal NetworkHashPct, long LatestFinalizedBlock,
    TimeSpan AverageBlockTime, string Status);
