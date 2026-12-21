namespace KoreVaultDAO.Module.Services;

public interface IKoreVaultDAOService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // DAO Management
    Task<DAO> CreateDAOAsync(CreateDAORequest request);
    Task<DAO> GetDAOAsync(string daoId);
    Task<IEnumerable<DAO>> ListDAOsAsync(DAOQuery query);
    Task<bool> UpdateDAOAsync(string daoId, DAOUpdate update);
    Task<bool> DissolveDAOAsync(string daoId, string reason);
    Task<DAOStats> GetDAOStatsAsync(string daoId);
    
    // Membership
    Task<Member> AddMemberAsync(string daoId, AddMemberRequest request);
    Task<Member> GetMemberAsync(string daoId, string memberId);
    Task<IEnumerable<Member>> GetMembersAsync(string daoId);
    Task<bool> UpdateMemberAsync(string daoId, string memberId, MemberUpdate update);
    Task<bool> RemoveMemberAsync(string daoId, string memberId, string reason);
    Task<bool> TransferMembershipAsync(string daoId, string fromMemberId, string toMemberId);
    
    // Governance
    Task<Proposal> CreateProposalAsync(string daoId, CreateProposalRequest request);
    Task<Proposal> GetProposalAsync(string daoId, string proposalId);
    Task<IEnumerable<Proposal>> GetProposalsAsync(string daoId, ProposalQuery query);
    Task<bool> VoteAsync(string daoId, string proposalId, VoteRequest request);
    Task<VoteResult> GetVoteResultAsync(string daoId, string proposalId);
    Task<bool> ExecuteProposalAsync(string daoId, string proposalId);
    Task<bool> CancelProposalAsync(string daoId, string proposalId, string reason);
    
    // Treasury
    Task<Treasury> GetTreasuryAsync(string daoId);
    Task<IEnumerable<TreasuryTransaction>> GetTreasuryTransactionsAsync(string daoId, TransactionQuery query);
    Task<bool> DepositAsync(string daoId, DepositRequest request);
    Task<bool> WithdrawAsync(string daoId, WithdrawRequest request);
    Task<TreasuryAllocation> GetTreasuryAllocationAsync(string daoId);
    
    // Asset Tokenization
    Task<TokenizedAsset> TokenizeAssetAsync(string daoId, TokenizeAssetRequest request);
    Task<TokenizedAsset> GetTokenizedAssetAsync(string daoId, string assetId);
    Task<IEnumerable<TokenizedAsset>> GetTokenizedAssetsAsync(string daoId);
    Task<bool> TransferTokensAsync(string daoId, TokenTransferRequest request);
    Task<bool> BurnTokensAsync(string daoId, string assetId, decimal amount, string reason);
    Task<TokenDistribution> GetTokenDistributionAsync(string daoId, string assetId);
    
    // Dividends & Rewards
    Task<bool> DistributeDividendsAsync(string daoId, DividendDistribution distribution);
    Task<IEnumerable<DividendRecord>> GetDividendHistoryAsync(string daoId);
    Task<MemberRewards> GetMemberRewardsAsync(string daoId, string memberId);
    Task<bool> ClaimRewardsAsync(string daoId, string memberId);
}

// DAO Types
public record CreateDAORequest(string Name, string Description, DAOType Type, GovernanceConfig Governance, IEnumerable<string> InitialMembers);
public record DAO(string DAOId, string Name, string Description, DAOType Type, GovernanceConfig Governance, DAOState State, DateTime CreatedAt, int MemberCount, decimal TreasuryBalance);
public record DAOQuery(DAOType? Type = null, DAOState? State = null, int Limit = 100);
public record DAOUpdate(string? Name = null, string? Description = null, GovernanceConfig? Governance = null);
public record DAOStats(string DAOId, int TotalMembers, int ActiveProposals, int CompletedProposals, decimal TreasuryBalance, decimal TotalDistributed, DateTime LastActivity);
public enum DAOType { Investment, Governance, Cooperative, Foundation }
public enum DAOState { Active, Paused, Dissolved }

// Governance Types
public record GovernanceConfig(decimal QuorumPercent, decimal ApprovalThreshold, TimeSpan VotingPeriod, TimeSpan ExecutionDelay, bool AllowDelegation);
public record CreateProposalRequest(string Title, string Description, ProposalType Type, IEnumerable<ProposalAction> Actions, DateTime? VotingEnds = null);
public record Proposal(string ProposalId, string DAOId, string Title, string Description, ProposalType Type, ProposalState State, string ProposerId, DateTime CreatedAt, DateTime VotingEnds, IEnumerable<ProposalAction> Actions);
public record ProposalQuery(ProposalState? State = null, ProposalType? Type = null, int Limit = 100);
public record ProposalAction(string ActionType, Dictionary<string, object> Parameters);
public record VoteRequest(string MemberId, VoteChoice Choice, string? Reason = null);
public record VoteResult(string ProposalId, int TotalVotes, int ForVotes, int AgainstVotes, int AbstainVotes, decimal ParticipationPercent, bool Passed);
public enum ProposalType { Treasury, Governance, Membership, Investment, Custom }
public enum ProposalState { Draft, Active, Passed, Rejected, Executed, Cancelled }
public enum VoteChoice { For, Against, Abstain }

// Member Types
public record AddMemberRequest(string Address, string Name, MemberRole Role, decimal VotingPower);
public record Member(string MemberId, string DAOId, string Address, string Name, MemberRole Role, decimal VotingPower, DateTime JoinedAt, bool IsActive);
public record MemberUpdate(string? Name = null, MemberRole? Role = null, decimal? VotingPower = null, bool? IsActive = null);
public enum MemberRole { Member, Delegate, Council, Admin }

// Treasury Types
public record Treasury(string DAOId, decimal TotalBalance, IEnumerable<TreasuryAsset> Assets, DateTime LastUpdated);
public record TreasuryAsset(string AssetId, string Symbol, decimal Balance, decimal ValueUSD);
public record TreasuryTransaction(string TransactionId, string DAOId, TransactionType Type, decimal Amount, string Asset, string? FromAddress, string? ToAddress, DateTime Timestamp, string? ProposalId);
public record TransactionQuery(TransactionType? Type = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record DepositRequest(string Asset, decimal Amount, string FromAddress, string? Memo = null);
public record WithdrawRequest(string Asset, decimal Amount, string ToAddress, string ProposalId);
public record TreasuryAllocation(string DAOId, IEnumerable<AllocationEntry> Allocations, DateTime Timestamp);
public record AllocationEntry(string Category, decimal Amount, decimal Percentage);
public enum TransactionType { Deposit, Withdrawal, Distribution, Fee }

// Tokenization Types
public record TokenizeAssetRequest(string AssetName, string AssetType, decimal TotalSupply, string Symbol, Dictionary<string, object>? Metadata = null);
public record TokenizedAsset(string AssetId, string DAOId, string AssetName, string AssetType, string Symbol, decimal TotalSupply, decimal CirculatingSupply, DateTime CreatedAt);
public record TokenTransferRequest(string AssetId, string FromMemberId, string ToMemberId, decimal Amount);
public record TokenDistribution(string AssetId, IEnumerable<TokenHolder> Holders, decimal TotalSupply);
public record TokenHolder(string MemberId, string Address, decimal Balance, decimal Percentage);

// Dividend Types
public record DividendDistribution(string Asset, decimal TotalAmount, DistributionMethod Method);
public record DividendRecord(string DistributionId, string DAOId, string Asset, decimal TotalAmount, int RecipientCount, DateTime DistributedAt);
public record MemberRewards(string MemberId, string DAOId, decimal PendingRewards, decimal ClaimedRewards, DateTime LastClaim);
public enum DistributionMethod { ProRata, Equal, VotingPower }

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveDAOs, decimal TotalTreasuryValue);
