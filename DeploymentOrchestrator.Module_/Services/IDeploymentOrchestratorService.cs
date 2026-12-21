namespace DeploymentOrchestrator.Module.Services;

public interface IDeploymentOrchestratorService
{
    Task<DeploymentOrchestrationResponse> ExecuteAsync(DeploymentOrchestrationRequest request, CancellationToken ct = default);
    Task<DeploymentOrchestratorHealthResult> GetHealthAsync(CancellationToken ct = default);
    Task<DeploymentPresetPlan> GeneratePresetPlanAsync(CancellationToken ct = default);
    Task<AssetRegistrySnapshot> GetAssetRegistryAsync(CancellationToken ct = default);
    Task<AssetRegistrySnapshot> SaveAssetRegistryAsync(AssetRegistrySnapshot snapshot, CancellationToken ct = default);
    Task<AssetDeploymentPlan> BuildAssetDeploymentPlanAsync(AssetDeploymentSelectionRequest request, CancellationToken ct = default);
}

public sealed class DeploymentOrchestrationRequest
{
    public string LickSignature { get; init; } = string.Empty;
    public bool ContinueOnFailure { get; init; }
    public bool DeployChains { get; init; } = true;
    public bool DeploySmartContracts { get; init; } = true;
    public bool DeployBridges { get; init; } = true;
    public List<TokenDeploymentRequest> Tokens { get; init; } = [];
    public List<CoinDeploymentRequest> Coins { get; init; } = [];
    public List<M1ContractDeploymentRequest> M1Deployments { get; init; } = [];
}

public sealed class TokenDeploymentRequest
{
    public string Name { get; init; } = string.Empty;
    public string Symbol { get; init; } = string.Empty;
    public decimal TotalSupply { get; init; }
    public int Decimals { get; init; } = 18;
    public List<string> Chains { get; init; } = [];
    public string DeployerAddress { get; init; } = string.Empty;
    public string TokenType { get; init; } = string.Empty;
}

public sealed class CoinDeploymentRequest
{
    public string Name { get; init; } = string.Empty;
    public string Symbol { get; init; } = string.Empty;
    public decimal TotalSupply { get; init; }
    public string Chain { get; init; } = string.Empty;
    public string DeployerAddress { get; init; } = string.Empty;
    public string ConsensusType { get; init; } = string.Empty;
    public Dictionary<string, object>? GenesisConfig { get; init; }
}

public sealed class M1ContractDeploymentRequest
{
    public string TokenName { get; init; } = string.Empty;
    public string TokenSymbol { get; init; } = string.Empty;
    public decimal TotalSupply { get; init; }
    public int Decimals { get; init; } = 18;
    public string DeployerAddress { get; init; } = string.Empty;
    public string Network { get; init; } = string.Empty;
    public string RpcEndpoint { get; init; } = string.Empty;
    public long LickTimestamp { get; init; }
}

public sealed record DeploymentOrchestrationResponse(
    bool Success,
    string OperationId,
    string Status,
    DateTime StartedAt,
    DateTime CompletedAt,
    List<DeploymentStepResult> Steps,
    Dictionary<string, object> Summary,
    string? ErrorMessage);

public sealed record DeploymentStepResult(
    string StepName,
    bool Success,
    string Status,
    DateTime StartedAt,
    DateTime CompletedAt,
    object? Result,
    string? ErrorMessage);

public sealed record DeploymentOrchestratorHealthResult(
    bool Healthy,
    Dictionary<string, bool> Services,
    DateTime CheckedAt);

public sealed record DeploymentPresetPlan(
    DeploymentOrchestrationRequest RequestTemplate,
    List<string> FilesUsed,
    List<string> UnresolvedFields,
    List<string> Notes,
    DateTime GeneratedAt);

public sealed record AssetRegistrySnapshot(
    AssetRegistryNetwork Network,
    AssetRegistrySummary Summary,
    List<AssetRegistryToken> Tokens,
    List<AssetRegistryCoin> Coins,
    List<AssetRegistryContract> Contracts,
    List<AssetRegistryService> Services,
    List<AssetRegistryPreferredSymbol> PreferredSymbols,
    List<SwiftReferenceEntry> SwiftReferences,
    List<string> SourceAnchors,
    DateTime GeneratedAt);

public sealed record AssetRegistryNetwork(
    string Name,
    long ChainId,
    string RpcEndpoint,
    string ExplorerUrl,
    long TestnetChainId,
    string TestnetRpcEndpoint);

public sealed record AssetRegistrySummary(
    int TokenCount,
    int CoinCount,
    int ContractCount,
    int ServiceCount,
    int SwiftReferenceCount,
    bool AllRegistered);

public sealed record AssetRegistryToken(
    string Name,
    string Symbol,
    string Standard,
    int? Decimals,
    string Contract,
    string? ContractAddress,
    string AddressStatus,
    string AddressSource,
    string Category,
    string Backing,
    string RegistrationStatus,
    Dictionary<string, string>? Endpoints);

public sealed record AssetRegistryCoin(
    string Name,
    string Symbol,
    string Network,
    long? ChainId,
    string Type,
    string? ContractAddress,
    string AddressStatus,
    string AddressSource,
    string DeploymentModel,
    string Notes);

public sealed record AssetRegistryContract(
    string Name,
    string Role,
    string? Address,
    string AddressStatus,
    string AddressSource,
    string Source,
    string Solidity,
    string RegistrationStatus);

public sealed record AssetRegistryService(
    string Name,
    string Endpoint,
    string Mode,
    string RegistrationStatus,
    List<string>? Highlights);

public sealed record AssetRegistryPreferredSymbol(
    string Asset,
    string Symbol,
    string Notes);

public sealed record SwiftReferenceEntry(
    string Rail,
    string Bank,
    string SwiftCode,
    string Region,
    string Usage,
    string SourceAnchor);

public sealed record AssetDeploymentSelectionRequest(
    string LickSignature,
    List<string> AssetSymbols,
    bool ContinueOnFailure,
    bool DeployChains,
    bool DeploySmartContracts,
    bool DeployBridges,
    bool IncludeRelatedM1Deployments);

public sealed record AssetDeploymentPlan(
    DeploymentOrchestrationRequest Request,
    List<string> SelectedAssets,
    List<string> MissingAssets,
    List<string> Notes,
    DateTime GeneratedAt);