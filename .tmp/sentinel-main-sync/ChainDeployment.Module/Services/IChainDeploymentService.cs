namespace ChainDeployment.Module.Services;

public interface IChainDeploymentService
{
    Task<ChainDeployResult> DeployChainNodeAsync(ChainNodeDeployRequest request, CancellationToken ct = default);
    Task<ChainDeployResult> DeployAllChainNodesAsync(string lickSignature, CancellationToken ct = default);
    Task<ChainDeployResult> ConfigureChainAsync(string chain, Dictionary<string, object> config, string lickSignature, CancellationToken ct = default);
    Task<ChainNodeInfo?> GetChainNodeAsync(string chain, CancellationToken ct = default);
    Task<List<ChainNodeInfo>> GetAllChainNodesAsync(CancellationToken ct = default);
    Task<ChainDeployResult> SyncChainAsync(string chain, string lickSignature, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record ChainNodeDeployRequest(string Chain, string NodeType, string Region, Dictionary<string, object>? Config, string LickSignature);
public record ChainDeployResult(bool Success, string OperationId, string Status, string? Chain, DateTime Timestamp, string? ErrorMessage, Dictionary<string, string>? ChainNodes = null);
public record ChainNodeInfo(string Chain, string NodeType, string Region, string Status, string Endpoint, long LatestBlock, DateTime DeployedAt);
