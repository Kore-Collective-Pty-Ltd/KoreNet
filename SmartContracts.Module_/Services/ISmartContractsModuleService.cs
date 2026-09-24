namespace SmartContracts.Module.Services;

/// <summary>
/// Interface for Smart Contracts Module Service providing comprehensive
/// smart contract operations including escrow, multi-sig, time-lock, vesting, and atomic swaps.
/// </summary>
public interface ISmartContractsModuleService
{
    // Escrow operations
    Task<EscrowCreationResult> CreateEscrowAsync(EscrowCreationRequest request, CancellationToken ct = default);
    Task<EscrowFundingResult> FundEscrowAsync(string escrowId, decimal amount, string currency, string funderAddress, CancellationToken ct = default);
    Task<EscrowReleaseResult> ReleaseEscrowAsync(string escrowId, List<string> signerIds, List<string> signatures, CancellationToken ct = default);
    Task<EscrowDetailsResult> GetEscrowDetailsAsync(string escrowId, CancellationToken ct = default);
    
    // Multi-sig operations
    Task<MultiSigWalletResult> CreateMultiSigWalletAsync(string chain, List<string> owners, int requiredSignatures, string name, CancellationToken ct = default);
    Task<MultiSigTransactionResult> SubmitMultiSigTransactionAsync(string walletId, string toAddress, decimal amount, string currency, string data, string submitterId, CancellationToken ct = default);
    Task<MultiSigApprovalResult> ApproveMultiSigTransactionAsync(string walletId, string transactionId, string approverId, string signature, CancellationToken ct = default);
    Task<MultiSigExecutionResult> ExecuteMultiSigTransactionAsync(string walletId, string transactionId, string executorId, CancellationToken ct = default);
    
    // Time-lock operations
    Task<TimeLockCreationResult> CreateTimeLockAsync(string chain, string beneficiary, decimal amount, string currency, string tokenAddress, DateTime unlockTime, string depositor, CancellationToken ct = default);
    Task<TimeLockReleaseResult> ReleaseTimeLockAsync(string timelockId, string claimerAddress, CancellationToken ct = default);
    Task<TimeLockStatusResult> GetTimeLockStatusAsync(string timelockId, CancellationToken ct = default);
    
    // Vesting operations
    Task<VestingCreationResult> CreateVestingScheduleAsync(VestingScheduleRequest request, CancellationToken ct = default);
    Task<VestingClaimResult> ClaimVestedTokensAsync(string vestingId, string claimerAddress, CancellationToken ct = default);
    Task<VestingStatusResult> GetVestingStatusAsync(string vestingId, CancellationToken ct = default);
    
    // Atomic swap operations
    Task<AtomicSwapInitiationResult> InitiateAtomicSwapAsync(AtomicSwapRequest request, CancellationToken ct = default);
    Task<AtomicSwapCompletionResult> CompleteAtomicSwapAsync(string swapId, string secret, string claimerAddress, CancellationToken ct = default);
    Task<AtomicSwapRefundResult> RefundAtomicSwapAsync(string swapId, string refundAddress, CancellationToken ct = default);
    Task<AtomicSwapStatusResult> GetAtomicSwapStatusAsync(string swapId, CancellationToken ct = default);
    
    // Contract deployment
    Task<ContractDeploymentResult> DeployContractAsync(ContractDeploymentRequest request, CancellationToken ct = default);
    Task<ContractInfoResult> GetContractInfoAsync(string contractId, CancellationToken ct = default);
    
    // System statistics
    Task<SystemStatisticsResult> GetSystemStatisticsAsync(CancellationToken ct = default);
}

// Request/Result models
public class EscrowCreationRequest
{
    public string Chain { get; set; } = "ethereum";
    public string Depositor { get; set; } = string.Empty;
    public string Beneficiary { get; set; } = string.Empty;
    public string Agent { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string TokenAddress { get; set; } = "0x0000000000000000000000000000000000000000";
    public List<string> Conditions { get; set; } = new();
    public string Purpose { get; set; } = string.Empty;
    public bool IsRegulatory { get; set; }
    public List<string> AuthorizedSigners { get; set; } = new();
    public int RequiredSignatures { get; set; } = 2;
}

public class EscrowCreationResult
{
    public bool Success { get; set; }
    public string EscrowId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public string AnchorHash { get; set; } = string.Empty;
    public List<string> ConditionHashes { get; set; } = new();
    public DateTime CreatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class EscrowFundingResult
{
    public bool Success { get; set; }
    public string EscrowId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime FundedAt { get; set; }
    public string NewState { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
}

public class EscrowReleaseResult
{
    public bool Success { get; set; }
    public string EscrowId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public string SettlementId { get; set; } = string.Empty;
    public DateTime ReleasedAt { get; set; }
    public string NewState { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
}

public class EscrowDetailsResult
{
    public bool Success { get; set; }
    public string EscrowId { get; set; } = string.Empty;
    public string Depositor { get; set; } = string.Empty;
    public string Beneficiary { get; set; } = string.Empty;
    public string Agent { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string TokenAddress { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public string Purpose { get; set; } = string.Empty;
    public bool IsRegulatory { get; set; }
    public int ConditionsMet { get; set; }
    public int TotalConditions { get; set; }
    public string ContractAddress { get; set; } = string.Empty;
    public string Chain { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
}

public class MultiSigWalletResult
{
    public bool Success { get; set; }
    public string WalletId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class MultiSigTransactionResult
{
    public bool Success { get; set; }
    public string TransactionId { get; set; } = string.Empty;
    public string WalletId { get; set; } = string.Empty;
    public int ApprovalsNeeded { get; set; }
    public DateTime SubmittedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class MultiSigApprovalResult
{
    public bool Success { get; set; }
    public string TransactionId { get; set; } = string.Empty;
    public int CurrentApprovals { get; set; }
    public int RequiredApprovals { get; set; }
    public bool CanExecute { get; set; }
    public DateTime ApprovedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class MultiSigExecutionResult
{
    public bool Success { get; set; }
    public string TransactionId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime ExecutedAt { get; set; }
    public string NewState { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
}

public class TimeLockCreationResult
{
    public bool Success { get; set; }
    public string TimelockId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime UnlockTime { get; set; }
    public DateTime CreatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class TimeLockReleaseResult
{
    public bool Success { get; set; }
    public string TimelockId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public decimal AmountReleased { get; set; }
    public DateTime ReleasedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class TimeLockStatusResult
{
    public bool Success { get; set; }
    public string TimelockId { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Beneficiary { get; set; } = string.Empty;
    public DateTime UnlockTime { get; set; }
    public bool IsUnlocked { get; set; }
    public DateTime CreatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class VestingScheduleRequest
{
    public string Chain { get; set; } = "ethereum";
    public string Beneficiary { get; set; } = string.Empty;
    public decimal TotalAmount { get; set; }
    public string Currency { get; set; } = "USD";
    public string TokenAddress { get; set; } = "0x0000000000000000000000000000000000000000";
    public DateTime StartTime { get; set; }
    public TimeSpan CliffDuration { get; set; }
    public TimeSpan VestingDuration { get; set; }
    public bool Revocable { get; set; }
    public string Grantor { get; set; } = string.Empty;
}

public class VestingCreationResult
{
    public bool Success { get; set; }
    public string VestingId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime CliffEndTime { get; set; }
    public DateTime VestingEndTime { get; set; }
    public DateTime CreatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class VestingClaimResult
{
    public bool Success { get; set; }
    public string VestingId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public decimal AmountClaimed { get; set; }
    public decimal RemainingVested { get; set; }
    public DateTime ClaimedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class VestingStatusResult
{
    public bool Success { get; set; }
    public string VestingId { get; set; } = string.Empty;
    public string Beneficiary { get; set; } = string.Empty;
    public decimal TotalAmount { get; set; }
    public decimal VestedAmount { get; set; }
    public decimal ClaimedAmount { get; set; }
    public decimal ClaimableAmount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime StartTime { get; set; }
    public DateTime CliffEndTime { get; set; }
    public DateTime VestingEndTime { get; set; }
    public bool IsRevoked { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class AtomicSwapRequest
{
    public string SourceChain { get; set; } = "ethereum";
    public string TargetChain { get; set; } = "polygon";
    public string InitiatorAddress { get; set; } = string.Empty;
    public string ParticipantAddress { get; set; } = string.Empty;
    public decimal SourceAmount { get; set; }
    public string SourceCurrency { get; set; } = "ETH";
    public decimal TargetAmount { get; set; }
    public string TargetCurrency { get; set; } = "MATIC";
    public TimeSpan TimelockDuration { get; set; } = TimeSpan.FromHours(24);
}

public class AtomicSwapInitiationResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string SecretHash { get; set; } = string.Empty;
    public string SourceContractAddress { get; set; } = string.Empty;
    public string SourceTransactionHash { get; set; } = string.Empty;
    public DateTime TimelockExpiry { get; set; }
    public DateTime InitiatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class AtomicSwapCompletionResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string SourceTransactionHash { get; set; } = string.Empty;
    public string TargetTransactionHash { get; set; } = string.Empty;
    public DateTime CompletedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class AtomicSwapRefundResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public decimal RefundedAmount { get; set; }
    public DateTime RefundedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class AtomicSwapStatusResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string SourceChain { get; set; } = string.Empty;
    public string TargetChain { get; set; } = string.Empty;
    public decimal SourceAmount { get; set; }
    public string SourceCurrency { get; set; } = string.Empty;
    public decimal TargetAmount { get; set; }
    public string TargetCurrency { get; set; } = string.Empty;
    public string Initiator { get; set; } = string.Empty;
    public string Participant { get; set; } = string.Empty;
    public DateTime TimelockExpiry { get; set; }
    public bool IsExpired { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class ContractDeploymentRequest
{
    public string Chain { get; set; } = "ethereum";
    public string ContractType { get; set; } = string.Empty;
    public string Bytecode { get; set; } = string.Empty;
    public string Abi { get; set; } = string.Empty;
    public List<string> ConstructorArgs { get; set; } = new();
    public string DeployerAddress { get; set; } = string.Empty;
}

public class ContractDeploymentResult
{
    public bool Success { get; set; }
    public string ContractId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime DeployedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class ContractInfoResult
{
    public bool Success { get; set; }
    public string ContractId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string ContractType { get; set; } = string.Empty;
    public string Chain { get; set; } = string.Empty;
    public string Deployer { get; set; } = string.Empty;
    public DateTime DeployedAt { get; set; }
    public bool IsVerified { get; set; }
    public string Abi { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
}

public class SystemStatisticsResult
{
    public bool Success { get; set; }
    public int TotalEscrows { get; set; }
    public int ActiveEscrows { get; set; }
    public int CompletedEscrows { get; set; }
    public decimal TotalEscrowValue { get; set; }
    public int TotalMultiSigWallets { get; set; }
    public int TotalTimeLocks { get; set; }
    public int TotalVestingSchedules { get; set; }
    public int TotalAtomicSwaps { get; set; }
    public int TotalContractsDeployed { get; set; }
    public DateTime LastUpdated { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}
