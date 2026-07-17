namespace KoreSafe.Module.Services;

public interface IKoreSafeService
{
    Task<HealthStatus> GetHealthAsync();
    Task<WalletCreationResult> CreateWalletAsync(WalletCreationRequest request);
    Task<WalletInfo?> GetWalletAsync(string walletId);
    Task<List<WalletInfo>> GetAllWalletsAsync();
    Task<TransactionResult> ExecuteTransactionAsync(TransactionRequest request);
}

public record HealthStatus(bool IsHealthy, string Version, DateTime Timestamp);

public record WalletCreationRequest(
    string Name,
    string SecurityLevel,
    List<string> SupportedChains,
    bool EnableFiat,
    bool EnableSovereign,
    bool EnableDigital
);

public record WalletCreationResult(
    bool Success,
    string WalletId,
    string KoreId,
    Dictionary<string, WalletAddress> Addresses,
    string Message
);

public record WalletAddress(
    string Chain,
    string Address,
    string PrivateKey,
    string PublicKey,
    DateTime CreatedAt
);

public record WalletInfo(
    string WalletId,
    string Name,
    string KoreId,
    string SecurityLevel,
    Dictionary<string, WalletAddress> Addresses,
    DateTime CreatedAt,
    bool IsActive
);

public record TransactionRequest(
    string WalletId,
    string Chain,
    string ToAddress,
    double Amount,
    string Currency
);

public record TransactionResult(
    bool Success,
    string TransactionHash,
    string Message
);
