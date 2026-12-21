namespace SmartContracts.Module.Services;

/// <summary>
/// KoreNet smart contract lifecycle — deployment, invocation, ABI management,
/// event subscription, upgrade patterns, and multi-chain execution.
/// </summary>
public interface ISmartContractService
{
    // ── Deployment ────────────────────────────────────────────────────────────
    Task<DeployContractResultDto>  DeployContractAsync(DeployContractRequestDto request, CancellationToken ct = default);
    Task<DeployContractResultDto>  DeployUpgradeableProxyAsync(DeployUpgradeableRequestDto request, CancellationToken ct = default);
    Task<UpgradeResultDto>         UpgradeContractAsync(UpgradeContractRequestDto request, CancellationToken ct = default);
    Task<ContractInfoDto>          GetContractInfoAsync(string contractAddress, string chainId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ContractInfoDto>> GetDeployedContractsAsync(string chainId, string correlationId, CancellationToken ct = default);

    // ── Invocation ────────────────────────────────────────────────────────────
    Task<ContractCallResultDto>    CallContractAsync(ContractCallRequestDto request, CancellationToken ct = default);
    Task<ContractTxResultDto>      SendTransactionAsync(ContractTxRequestDto request, CancellationToken ct = default);
    Task<ContractTxResultDto>      EstimateGasAsync(ContractTxRequestDto request, CancellationToken ct = default);
    Task<ContractSimulationDto>    SimulateCallAsync(ContractCallRequestDto request, CancellationToken ct = default);

    // ── ABI & Encoding ────────────────────────────────────────────────────────
    Task<AbiDto>                   GetContractAbiAsync(string contractAddress, string chainId, string correlationId, CancellationToken ct = default);
    Task<string>                   EncodeCallDataAsync(string abi, string functionName, IReadOnlyList<object> args, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<object>>    DecodeReturnDataAsync(string abi, string functionName, string returnData, string correlationId, CancellationToken ct = default);

    // ── Events ────────────────────────────────────────────────────────────────
    Task<EventSubscriptionDto>     SubscribeToEventAsync(SubscribeEventRequestDto request, CancellationToken ct = default);
    Task<bool>                     UnsubscribeFromEventAsync(string subscriptionId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ContractEventLogDto>> GetEventLogsAsync(GetEventLogsRequestDto request, CancellationToken ct = default);

    // ── Verification ─────────────────────────────────────────────────────────
    Task<VerificationResultDto>    VerifyContractSourceAsync(VerifyContractRequestDto request, CancellationToken ct = default);
    Task<SecurityAuditSummaryDto>  RunSecurityAuditAsync(string contractAddress, string chainId, string correlationId, CancellationToken ct = default);
    Task<ContractStorageDto>       ReadStorageSlotAsync(string contractAddress, int slot, string chainId, string correlationId, CancellationToken ct = default);
}

// ── DTOs ─────────────────────────────────────────────────────────────────────

public record DeployContractRequestDto(
    string ChainId, string ByteCode, string Abi,
    IReadOnlyList<object> ConstructorArgs,
    string DeployerAddress, decimal GasLimit, string CorrelationId);

public record DeployUpgradeableRequestDto(
    string ChainId, string ImplementationBytecode, string ProxyAdminAddress,
    string Abi, IReadOnlyList<object> InitArgs,
    string DeployerAddress, string CorrelationId);

public record DeployContractResultDto(
    bool Success, string ContractAddress, string TxHash,
    long BlockNumber, decimal GasUsed, string ChainId,
    DateTime DeployedAt, string? ErrorMessage);

public record UpgradeContractRequestDto(
    string ProxyAddress, string NewImplementationAddress,
    string ChainId, string AdminAddress, string CorrelationId);

public record UpgradeResultDto(
    bool Success, string ProxyAddress, string NewImplementationAddress,
    string TxHash, DateTime UpgradedAt, string? ErrorMessage);

public record ContractInfoDto(
    string ContractAddress, string ChainId, bool IsProxy,
    string? ImplementationAddress, bool IsVerified,
    string? Name, long DeployedBlock, DateTime DeployedAt);

public record ContractCallRequestDto(
    string ContractAddress, string ChainId, string FunctionName,
    IReadOnlyList<object> Args, string? CallerAddress, string CorrelationId);

public record ContractCallResultDto(
    bool Success, IReadOnlyList<object> ReturnValues,
    string RawReturnData, long GasUsed, string? ErrorMessage);

public record ContractTxRequestDto(
    string ContractAddress, string ChainId, string FunctionName,
    IReadOnlyList<object> Args, string SenderAddress,
    decimal? Value, decimal? GasLimit, string CorrelationId);

public record ContractTxResultDto(
    bool Success, string TxHash, long BlockNumber,
    decimal GasUsed, decimal EffectiveGasPrice, string? ErrorMessage);

public record ContractSimulationDto(
    bool WouldSucceed, IReadOnlyList<object> SimulatedReturnValues,
    long EstimatedGas, IReadOnlyList<string> StateChanges, string? RevertReason);

public record AbiDto(
    string ContractAddress, string ChainId,
    string AbiJson, IReadOnlyList<AbiFunctionDto> Functions,
    IReadOnlyList<AbiEventDto> Events);

public record AbiFunctionDto(
    string Name, string StateMutability,
    IReadOnlyList<AbiParamDto> Inputs, IReadOnlyList<AbiParamDto> Outputs);

public record AbiEventDto(
    string Name, bool Anonymous, IReadOnlyList<AbiParamDto> Inputs);

public record AbiParamDto(string Name, string Type, bool? Indexed);

public record SubscribeEventRequestDto(
    string ContractAddress, string ChainId, string EventSignature,
    string WebhookUrl, string CorrelationId);

public record EventSubscriptionDto(
    string SubscriptionId, string ContractAddress,
    string EventSignature, string Status, DateTime CreatedAt);

public record GetEventLogsRequestDto(
    string ContractAddress, string ChainId, string EventSignature,
    long FromBlock, long ToBlock, string CorrelationId);

public record ContractEventLogDto(
    string TxHash, long BlockNumber, int LogIndex,
    string EventSignature, IReadOnlyList<object> Args, DateTime Timestamp);

public record VerifyContractRequestDto(
    string ContractAddress, string ChainId, string SourceCode,
    string CompilerVersion, bool OptimisationEnabled, string CorrelationId);

public record VerificationResultDto(
    bool IsVerified, string ContractAddress, string ChainId,
    string? CompilerVersion, DateTime? VerifiedAt, string? ErrorMessage);

public record SecurityAuditSummaryDto(
    string ContractAddress, string ChainId,
    int CriticalIssues, int HighIssues, int MediumIssues, int LowIssues,
    IReadOnlyList<AuditFindingDto> Findings, DateTime AuditedAt);

public record AuditFindingDto(
    string FindingId, string Severity, string Title,
    string Description, string? LineReference);

public record ContractStorageDto(
    string ContractAddress, int Slot, string ChainId,
    string RawValue, string? DecodedValue);
