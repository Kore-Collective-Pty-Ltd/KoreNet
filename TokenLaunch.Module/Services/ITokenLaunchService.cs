namespace TokenLaunch.Module.Services;

public interface ITokenLaunchService
{
    Task<TokenResult> LaunchTokenAsync(TokenLaunchRequest request, CancellationToken ct = default);
    Task<TokenResult> LaunchCoinAsync(CoinLaunchRequest request, CancellationToken ct = default);
    Task<TokenResult> MintTokensAsync(string tokenAddress, decimal amount, string recipientAddress, string chain, string lickSignature, CancellationToken ct = default);
    Task<TokenResult> BurnTokensAsync(string tokenAddress, decimal amount, string chain, string lickSignature, CancellationToken ct = default);
    Task<TokenInfo?> GetTokenInfoAsync(string tokenAddress, string chain, CancellationToken ct = default);
    Task<List<TokenInfo>> GetAllTokensAsync(string? chain, CancellationToken ct = default);
    Task<TokenResult> DeployTokenAcrossChainsAsync(MultiChainDeployRequest request, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record TokenLaunchRequest(string Name, string Symbol, decimal TotalSupply, int Decimals, string Chain, string DeployerAddress, string TokenType, Dictionary<string, object>? Properties, string LickSignature);
public record CoinLaunchRequest(string Name, string Symbol, decimal TotalSupply, string Chain, string DeployerAddress, string ConsensusType, Dictionary<string, object>? GenesisConfig, string LickSignature);
public record TokenResult(bool Success, string OperationId, string? TokenAddress, string? TransactionHash, string? Chain, DateTime Timestamp, string? ErrorMessage, Dictionary<string, string>? ChainAddresses = null);
// TotalSupply/Decimals/DeployedAt are nullable: they are only populated when the
// upstream record actually carries them. A token supply is a financial figure and
// must never be defaulted.
public record TokenInfo(string TokenAddress, string Name, string Symbol, decimal? TotalSupply, int? Decimals, string Chain, string TokenType, DateTime? DeployedAt);
public record MultiChainDeployRequest(string Name, string Symbol, decimal TotalSupply, int Decimals, List<string> Chains, string DeployerAddress, string TokenType, string LickSignature);
