namespace NFT.Module.Services;

public interface INFTService
{
    Task<NFTResult> MintNFTAsync(MintNFTRequest request, CancellationToken ct = default);
    Task<NFTResult> TransferNFTAsync(string tokenId, string fromAddress, string toAddress, string chain, string lickSignature, CancellationToken ct = default);
    Task<NFTResult> BurnNFTAsync(string tokenId, string ownerAddress, string chain, string lickSignature, CancellationToken ct = default);
    Task<NFTInfo?> GetNFTAsync(string tokenId, string chain, CancellationToken ct = default);
    Task<List<NFTInfo>> GetNFTsByOwnerAsync(string ownerAddress, string? chain, int limit = 100, CancellationToken ct = default);
    Task<NFTResult> DeployNFTContractAsync(NFTContractDeployRequest request, CancellationToken ct = default);
    Task<NFTResult> SetNFTMetadataAsync(string tokenId, Dictionary<string, object> metadata, string chain, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record MintNFTRequest(string ContractAddress, string RecipientAddress, string Chain, string TokenURI, Dictionary<string, object>? Metadata, string LickSignature);
public record NFTResult(bool Success, string OperationId, string? TokenId, string? ContractAddress, string? TransactionHash, string Chain, DateTime Timestamp, string? ErrorMessage);
public record NFTInfo(string TokenId, string ContractAddress, string OwnerAddress, string Chain, string TokenURI, Dictionary<string, object>? Metadata, DateTime MintedAt);
public record NFTContractDeployRequest(string Chain, string Name, string Symbol, string BaseURI, string DeployerAddress, string LickSignature);
