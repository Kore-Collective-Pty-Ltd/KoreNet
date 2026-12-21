namespace SmartContractDeployment.Module.Services;

public interface ISmartContractDeploymentService
{
    Task<SCDeployResult> DeployContractAsync(SCDeployRequest request, CancellationToken ct = default);
    Task<SCDeployResult> DeployContractAcrossAllChainsAsync(SCBatchDeployRequest request, CancellationToken ct = default);
    Task<SCDeployResult> VerifyContractAsync(string contractAddress, string chain, CancellationToken ct = default);
    Task<ContractInfo?> GetContractAsync(string contractAddress, string chain, CancellationToken ct = default);
    Task<List<ContractInfo>> GetAllContractsAsync(string? chain, string? contractType, CancellationToken ct = default);
    Task<SCDeployResult> DeployAllSmartContractsAsync(string lickSignature, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record SCDeployRequest(string Chain, string ContractType, string ContractName, string ByteCode, Dictionary<string, object>? ConstructorArgs, string DeployerAddress, string LickSignature);
public record SCBatchDeployRequest(string ContractType, string ContractName, string ByteCode, Dictionary<string, object>? ConstructorArgs, string DeployerAddress, string LickSignature);
public record SCDeployResult(bool Success, string OperationId, string? ContractAddress, string Status, string? TransactionHash, string? Chain, DateTime Timestamp, string? ErrorMessage, Dictionary<string, string>? ChainContracts = null);
public record ContractInfo(string ContractAddress, string ContractType, string ContractName, string Chain, string Status, string TransactionHash, bool Verified, DateTime DeployedAt);
