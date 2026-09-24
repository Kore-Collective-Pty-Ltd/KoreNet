namespace KoreBridge.Module.Services;

public interface IKoreBridgeService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Bridge Management
    Task<Bridge> CreateBridgeAsync(CreateBridgeRequest request);
    Task<Bridge> GetBridgeAsync(string bridgeId);
    Task<IEnumerable<Bridge>> ListBridgesAsync(BridgeQuery query);
    Task<bool> UpdateBridgeAsync(string bridgeId, BridgeUpdate update);
    Task<bool> DeleteBridgeAsync(string bridgeId);
    Task<bool> EnableBridgeAsync(string bridgeId);
    Task<bool> DisableBridgeAsync(string bridgeId);
    Task<BridgeStatusInfo> GetBridgeStatusAsync(string bridgeId);
    
    // Cross-Chain Transfers
    Task<Transfer> InitiateTransferAsync(InitiateTransferRequest request);
    Task<Transfer> GetTransferAsync(string transferId);
    Task<IEnumerable<Transfer>> GetTransfersAsync(TransferQuery query);
    Task<TransferStatus> GetTransferStatusAsync(string transferId);
    Task<bool> CancelTransferAsync(string transferId, string reason);
    Task<bool> RetryTransferAsync(string transferId);
    
    // Liquidity Management
    Task<LiquidityPool> GetLiquidityPoolAsync(string bridgeId, string asset);
    Task<IEnumerable<LiquidityPool>> GetAllLiquidityPoolsAsync(string bridgeId);
    Task<bool> AddLiquidityAsync(string bridgeId, AddLiquidityRequest request);
    Task<bool> RemoveLiquidityAsync(string bridgeId, RemoveLiquidityRequest request);
    Task<LiquidityStats> GetLiquidityStatsAsync(string bridgeId);
    
    // Fee Management
    Task<FeeStructure> GetFeeStructureAsync(string bridgeId);
    Task<bool> UpdateFeeStructureAsync(string bridgeId, FeeStructure fees);
    Task<FeeEstimate> EstimateFeeAsync(FeeEstimateRequest request);
    Task<IEnumerable<FeeRecord>> GetFeeHistoryAsync(string bridgeId, DateTime from, DateTime to);
    
    // Validators & Consensus
    Task<IEnumerable<Validator>> GetValidatorsAsync(string bridgeId);
    Task<bool> AddValidatorAsync(string bridgeId, AddValidatorRequest request);
    Task<bool> RemoveValidatorAsync(string bridgeId, string validatorId);
    Task<ValidatorStatus> GetValidatorStatusAsync(string bridgeId, string validatorId);
    Task<ConsensusStatus> GetConsensusStatusAsync(string bridgeId);
    
    // Monitoring & Analytics
    Task<BridgeMetrics> GetBridgeMetricsAsync(string bridgeId, DateTime from, DateTime to);
    Task<IEnumerable<BridgeEvent>> GetBridgeEventsAsync(string bridgeId, EventQuery query);
    Task<IEnumerable<BridgeAlert>> GetActiveAlertsAsync(string? bridgeId = null);
    Task<bool> AcknowledgeAlertAsync(string alertId);
}

// Bridge Types
public record CreateBridgeRequest(string Name, string SourceChain, string TargetChain, BridgeType Type, BridgeConfig Config);
public record Bridge(string BridgeId, string Name, string SourceChain, string TargetChain, BridgeType Type, BridgeState State, DateTime CreatedAt, BridgeConfig Config);
public record BridgeQuery(string? SourceChain = null, string? TargetChain = null, BridgeState? State = null, int Limit = 100);
public record BridgeUpdate(string? Name = null, BridgeConfig? Config = null);
public record BridgeStatusInfo(string BridgeId, BridgeState State, int PendingTransfers, decimal TotalVolume24h, DateTime LastActivity);
public record BridgeConfig(int RequiredConfirmations, TimeSpan TransferTimeout, decimal MinTransfer, decimal MaxTransfer, IEnumerable<string> SupportedAssets);
public enum BridgeType { LockAndMint, BurnAndMint, Atomic, Liquidity }
public enum BridgeState { Active, Paused, Maintenance, Disabled }

// Transfer Types
public record InitiateTransferRequest(string BridgeId, string Asset, decimal Amount, string SourceAddress, string TargetAddress, Dictionary<string, object>? Metadata = null);
public record Transfer(string TransferId, string BridgeId, string Asset, decimal Amount, string SourceAddress, string TargetAddress, TransferState State, DateTime InitiatedAt, DateTime? CompletedAt, string? SourceTxHash, string? TargetTxHash);
public record TransferQuery(string? BridgeId = null, TransferState? State = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record TransferStatus(string TransferId, TransferState State, int Confirmations, int RequiredConfirmations, string? ErrorMessage, DateTime LastUpdated);
public enum TransferState { Pending, Confirming, Processing, Completed, Failed, Cancelled }

// Liquidity Types
public record LiquidityPool(string BridgeId, string Asset, decimal TotalLiquidity, decimal AvailableLiquidity, decimal LockedLiquidity, int ProviderCount, decimal APY);
public record AddLiquidityRequest(string Asset, decimal Amount, string ProviderAddress);
public record RemoveLiquidityRequest(string Asset, decimal Amount, string ProviderAddress);
public record LiquidityStats(string BridgeId, decimal TotalValueLocked, int TotalProviders, decimal TotalFeesEarned, DateTime LastUpdated);

// Fee Types
public record FeeStructure(string BridgeId, decimal BaseFeePercent, decimal MinFee, decimal MaxFee, Dictionary<string, decimal>? AssetFees = null);
public record FeeEstimateRequest(string BridgeId, string Asset, decimal Amount);
public record FeeEstimate(string BridgeId, string Asset, decimal Amount, decimal Fee, decimal FeePercent, string FeeCurrency);
public record FeeRecord(string TransferId, string Asset, decimal Amount, decimal Fee, DateTime Timestamp);

// Validator Types
public record AddValidatorRequest(string Address, string Name, decimal Stake);
public record Validator(string ValidatorId, string Address, string Name, decimal Stake, bool IsActive, DateTime JoinedAt, int TransactionsValidated);
public record ValidatorStatus(string ValidatorId, bool IsOnline, DateTime LastSeen, int PendingValidations, decimal Uptime);
public record ConsensusStatus(string BridgeId, int TotalValidators, int ActiveValidators, int RequiredSignatures, DateTime LastConsensus);

// Monitoring Types
public record BridgeMetrics(string BridgeId, long TotalTransfers, decimal TotalVolume, decimal AverageTransferTime, decimal SuccessRate, DateTime From, DateTime To);
public record BridgeEvent(string EventId, string BridgeId, string EventType, string Description, DateTime Timestamp, Dictionary<string, object>? Details = null);
public record EventQuery(string? EventType = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record BridgeAlert(string AlertId, string BridgeId, string Type, string Severity, string Message, DateTime CreatedAt, bool IsAcknowledged);

/// <summary>
/// <paramref name="ActiveBridges"/> and <paramref name="PendingTransfers"/> are
/// null unless actually counted. <paramref name="IsHealthy"/> reflects upstream
/// endpoint configuration, not a reachability probe.
/// </summary>
public record HealthCheckResult(
    bool IsHealthy,
    string Version,
    DateTime Timestamp,
    int? ActiveBridges,
    int? PendingTransfers,
    string FabricDataState,
    string BridgeValidatorState,
    string EvidenceBasis);
