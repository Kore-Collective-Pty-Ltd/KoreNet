namespace BridgeDeployment.Module.Services;

public interface IBridgeDeploymentService
{
    Task<BridgeResult> DeployBridgeAsync(BridgeDeployRequest request, CancellationToken ct = default);
    Task<BridgeResult> ActivateBridgeAsync(string bridgeId, string lickSignature, CancellationToken ct = default);
    Task<BridgeResult> DeactivateBridgeAsync(string bridgeId, string reason, string lickSignature, CancellationToken ct = default);
    Task<BridgeResult> TransferViaBridgeAsync(BridgeTransferRequest request, CancellationToken ct = default);
    Task<BridgeInfo?> GetBridgeAsync(string bridgeId, CancellationToken ct = default);
    Task<List<BridgeInfo>> GetAllBridgesAsync(CancellationToken ct = default);
    Task<BridgeResult> DeployAllBridgesAsync(string lickSignature, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record BridgeDeployRequest(string SourceChain, string DestinationChain, string BridgeType, string DeployerAddress, Dictionary<string, object>? Config, string LickSignature);
public record BridgeResult(bool Success, string OperationId, string? BridgeId, string Status, string? TransactionHash, DateTime Timestamp, string? ErrorMessage, Dictionary<string, string>? DeployedBridges = null);
public record BridgeTransferRequest(string BridgeId, string FromAddress, string ToAddress, decimal Amount, string Currency, string LickSignature);
public record BridgeInfo(string BridgeId, string SourceChain, string DestinationChain, string BridgeType, string Status, string ContractAddress, DateTime DeployedAt);
