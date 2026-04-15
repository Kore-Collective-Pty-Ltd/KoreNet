namespace Supersonic.Module.Services;

public interface ISupersonicService
{
    Task<SupersonicResult> DeployToChainAsync(SupersonicDeployRequest request, CancellationToken ct = default);
    Task<SupersonicResult> DeployToAllChainsAsync(SupersonicBatchRequest request, CancellationToken ct = default);
    Task<SupersonicResult> GetDeploymentStatusAsync(string deploymentId, CancellationToken ct = default);
    Task<List<DeploymentInfo>> GetAllDeploymentsAsync(CancellationToken ct = default);
    Task<SupersonicResult> RollbackDeploymentAsync(string deploymentId, string reason, string lickSignature, CancellationToken ct = default);
    Task<SupersonicResult> UpgradeContractAsync(string contractAddress, string chain, string newBytecode, string lickSignature, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record SupersonicDeployRequest(string Chain, string ContractType, string ByteCode, Dictionary<string, object> Config, string DeployerAddress, string LickSignature);
public record SupersonicBatchRequest(string ContractType, string ByteCode, Dictionary<string, object> Config, string DeployerAddress, string LickSignature);
public record SupersonicResult(bool Success, string OperationId, string Status, string? TransactionHash, string? ContractAddress, DateTime Timestamp, string? ErrorMessage, Dictionary<string, string>? ChainDeployments = null);
public record DeploymentInfo(string DeploymentId, string Chain, string ContractType, string ContractAddress, string Status, string TransactionHash, DateTime DeployedAt);
