namespace KoreVaultDAO.Module.Services;

/// <summary>
/// DAO governance proposal management for KoreVaultDAO.
/// Supports on-chain and off-chain proposals with multi-sig execution gates.
/// </summary>
public interface IVaultDAOProposalService
{
    // Proposal Lifecycle
    Task<ProposalResultDto> CreateProposalAsync(CreateProposalRequestDto request, CancellationToken cancellationToken = default);
    Task<ProposalResultDto> CastVoteAsync(string proposalId, string voterId, bool vote, string? rationale, CancellationToken cancellationToken = default);
    Task<ProposalResultDto> ExecuteProposalAsync(string proposalId, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<ProposalResultDto> VetoProposalAsync(string proposalId, string vetoedBy, string reason, CancellationToken cancellationToken = default);
    Task<ProposalResultDto> GetProposalStatusAsync(string proposalId, CancellationToken cancellationToken = default);
    Task<ProposalListDto> GetActiveProposalsAsync(string daoId, CancellationToken cancellationToken = default);

    // Governance Configuration
    Task<GovernanceConfigDto> GetGovernanceConfigAsync(string daoId, CancellationToken cancellationToken = default);
    Task<GovernanceConfigDto> UpdateGovernanceConfigAsync(string daoId, UpdateGovernanceConfigRequestDto request, CancellationToken cancellationToken = default);

    // Quorum & Threshold
    Task<QuorumCheckResultDto> CheckQuorumAsync(string proposalId, CancellationToken cancellationToken = default);
    Task<VotingPowerDto> GetVotingPowerAsync(string voterId, string daoId, CancellationToken cancellationToken = default);
}

/// <summary>
/// DAO treasury management — controls vault asset allocation via governance.
/// All treasury mutations require a passed, quorum-met proposal.
/// </summary>
public interface IVaultDAOTreasuryService
{
    Task<DAOTreasuryBalanceDto> GetDAOTreasuryBalanceAsync(string daoId, CancellationToken cancellationToken = default);
    Task<DAOAllocationResultDto> ExecuteProposalAllocationAsync(string proposalId, string daoId, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<DAOAllocationResultDto> EmergencyWithdrawAsync(string daoId, decimal amount, string currency, string reason, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<DAOYieldDto> CalculateYieldDistributionAsync(string daoId, DateTime periodStart, DateTime periodEnd, CancellationToken cancellationToken = default);
    Task<DAOReportDto> GenerateDAOReportAsync(string daoId, DateTime from, DateTime to, CancellationToken cancellationToken = default);
}

/// <summary>
/// Web3 / on-chain integration — publishes DAO decisions to KoreChain and EVM chains.
/// </summary>
public interface IVaultDAOWeb3BridgeService
{
    Task<Web3TxResultDto> PublishProposalOnChainAsync(string proposalId, string chainId, CancellationToken cancellationToken = default);
    Task<Web3TxResultDto> ExecuteSmartContractVoteAsync(string contractAddress, string proposalId, bool vote, string chainId, CancellationToken cancellationToken = default);
    Task<Web3TxResultDto> SettleDAOTokenDistributionAsync(string daoId, string[] recipientAddresses, decimal[] amounts, string tokenContract, string chainId, CancellationToken cancellationToken = default);
    Task<ChainProposalStateDto> GetOnChainProposalStateAsync(string contractAddress, string proposalId, string chainId, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record CreateProposalRequestDto(
    string DaoId,
    string ProposalType,      // TREASURY_ALLOCATION, GOVERNANCE_CHANGE, EMERGENCY_ACTION, BOND_ISSUANCE
    string Title,
    string Description,
    string ProposerId,
    decimal? RequestedAmount,
    string? Currency,
    DateTime VotingDeadline,
    Dictionary<string, object> ProposalData
);

public record UpdateGovernanceConfigRequestDto(
    int? QuorumThresholdPercent,
    int? ApprovalThresholdPercent,
    int? VotingPeriodDays,
    int? TimelockDays,
    string[]? VetoHolders,
    string UpdatedBy
);

public record ProposalResultDto(bool Success, string ProposalId, string Status, string Message, int VotesFor, int VotesAgainst, int Abstentions, DateTime UpdatedAt);
public record ProposalListDto(string DaoId, ProposalSummaryDto[] Proposals, int TotalActive, DateTime AsOf);
public record ProposalSummaryDto(string ProposalId, string Type, string Title, string Status, int VotesFor, int VotesAgainst, DateTime Deadline);
public record GovernanceConfigDto(string DaoId, int QuorumPercent, int ApprovalPercent, int VotingDays, int TimelockDays, string[] VetoHolders);
public record QuorumCheckResultDto(bool QuorumMet, string ProposalId, int RequiredVotes, int ActualVotes, double ParticipationPercent);
public record VotingPowerDto(string VoterId, string DaoId, decimal VotingPower, decimal TotalSupply, double VotingWeightPercent);
public record DAOTreasuryBalanceDto(string DaoId, decimal TotalValue, string Currency, Dictionary<string, decimal> ByAsset, DateTime AsOf);
public record DAOAllocationResultDto(bool Success, string AllocationId, string ProposalId, decimal Amount, string Currency, string Status, DateTime ExecutedAt);
public record DAOYieldDto(string DaoId, DateTime PeriodStart, DateTime PeriodEnd, decimal TotalYield, string Currency, Dictionary<string, decimal> ByHolder);
public record DAOReportDto(string DaoId, DateTime From, DateTime To, int ProposalsCreated, int ProposalsPassed, int ProposalsRejected, decimal TotalAllocated);
public record Web3TxResultDto(bool Success, string? TransactionHash, string ChainId, string Status, string? Error, DateTime SubmittedAt);
public record ChainProposalStateDto(string ProposalId, string ContractAddress, string ChainId, string OnChainStatus, int ForVotes, int AgainstVotes, bool Executed);
