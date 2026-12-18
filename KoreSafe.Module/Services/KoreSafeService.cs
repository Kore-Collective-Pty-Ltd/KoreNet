using System.Security.Cryptography;
using System.Text;
using KoreChain.Validators.Services;
using Microsoft.Extensions.Logging;

namespace KoreSafe.Module.Services;

public class KoreSafeService : IKoreSafeService
{
    private readonly ILogger<KoreSafeService> _logger;
    private readonly IBitcoinCoreValidatorService _bitcoinValidator;
    private readonly ITronValidatorService _tronValidator;
    private readonly IBscValidatorService _bscValidator;
    private readonly IEthereumValidatorService _ethereumValidator;
    private static readonly Dictionary<string, WalletInfo> _wallets = new();

    public KoreSafeService(
        ILogger<KoreSafeService> logger,
        IBitcoinCoreValidatorService bitcoinValidator,
        ITronValidatorService tronValidator,
        IBscValidatorService bscValidator,
        IEthereumValidatorService ethereumValidator)
    {
        _logger = logger;
        _bitcoinValidator = bitcoinValidator;
        _tronValidator = tronValidator;
        _bscValidator = bscValidator;
        _ethereumValidator = ethereumValidator;
    }

    public Task<HealthStatus> GetHealthAsync()
    {
        return Task.FromResult(new HealthStatus(
            IsHealthy: true,
            Version: "7.7.7",
            Timestamp: DateTime.UtcNow
        ));
    }

    public async Task<WalletCreationResult> CreateWalletAsync(WalletCreationRequest request)
    {
        var idBytes = new byte[16];
        RandomNumberGenerator.Fill(idBytes);
        var walletId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        var koreId = $"KOREID-{Convert.ToHexString(idBytes).ToLowerInvariant()}";

        var chains = request.SupportedChains.Count > 0
            ? request.SupportedChains
            : new List<string> { "ETH", "BTC", "TRON", "BSC" };

        var addresses = new Dictionary<string, WalletAddress>(StringComparer.OrdinalIgnoreCase);
        foreach (var chain in chains.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            var address = await GenerateAddressForChainAsync(chain, walletId);
            addresses[address.Chain] = address;
        }

        var wallet = new WalletInfo(
            WalletId: walletId,
            Name: request.Name,
            KoreId: koreId,
            SecurityLevel: request.SecurityLevel,
            Addresses: addresses,
            CreatedAt: DateTime.UtcNow,
            IsActive: true
        );
        _wallets[walletId] = wallet;

        _logger.LogInformation("Created KoreSafe wallet {WalletId} with {ChainCount} chain addresses", walletId, addresses.Count);

        return new WalletCreationResult(
            Success: true,
            WalletId: walletId,
            KoreId: koreId,
            Addresses: addresses,
            Message: "Wallet created successfully"
        );
    }

    public Task<WalletInfo?> GetWalletAsync(string walletId)
    {
        _wallets.TryGetValue(walletId, out var wallet);
        return Task.FromResult(wallet);
    }

    public Task<List<WalletInfo>> GetAllWalletsAsync()
    {
        return Task.FromResult(_wallets.Values.ToList());
    }

    public async Task<TransactionResult> ExecuteTransactionAsync(TransactionRequest request)
    {
        try
        {
            if (!_wallets.TryGetValue(request.WalletId, out var wallet))
            {
                return new TransactionResult(false, string.Empty, "Wallet not found");
            }

            if (!wallet.Addresses.ContainsKey(request.Chain))
            {
                return new TransactionResult(false, string.Empty, $"Chain {request.Chain} not supported in this wallet");
            }

            var result = request.Chain.ToUpperInvariant() switch
            {
                "BTC" or "BITCOIN" => await _bitcoinValidator.CreateBitcoinCoreTransactionAsync(request.ToAddress, request.Amount),
                "TRON" or "TRX" => await _tronValidator.CreateTronTransactionAsync(request.ToAddress, request.Amount, request.Currency),
                "BSC" or "BNB" => await _bscValidator.CreateBscTransactionAsync(request.ToAddress, request.Amount, request.Currency),
                "ETH" or "ETHEREUM" => await _ethereumValidator.CreateEthereumTransactionAsync(request.ToAddress, request.Amount, request.Currency),
                _ => new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Unsupported chain" }
            };

            if (result.Success)
            {
                _logger.LogInformation("Transaction executed: {TxHash} on {Chain}", result.TransactionHash, request.Chain);
                return new TransactionResult(true, result.TransactionHash, "Transaction executed successfully");
            }

            return new TransactionResult(false, string.Empty, result.Error ?? "Transaction failed");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to execute transaction");
            return new TransactionResult(false, string.Empty, $"Transaction failed: {ex.Message}");
        }
    }

    private Task<WalletAddress> GenerateAddressForChainAsync(string chain, string walletId)
    {
        var address = chain.ToUpperInvariant() switch
        {
            "BTC" or "BITCOIN" => GenerateBitcoinAddress(walletId),
            "TRON" or "TRX" => GenerateTronAddress(walletId),
            "BSC" or "BNB" => GenerateBscAddress(walletId),
            "ETH" or "ETHEREUM" => GenerateEthereumAddress(walletId),
            _ => throw new ArgumentException($"Unsupported chain: {chain}")
        };
        return Task.FromResult(address);
    }

    private WalletAddress GenerateBitcoinAddress(string walletId)
    {
        var privateKey = GenerateSecureKey("BTC");
        var publicKey = GeneratePublicKey("BTC");
        var address = $"bc1q{GenerateAddressHash(walletId, "BTC")}";

        return new WalletAddress(
            Chain: "BTC",
            Address: address,
            PrivateKey: privateKey,
            PublicKey: publicKey,
            CreatedAt: DateTime.UtcNow
        );
    }

    private WalletAddress GenerateTronAddress(string walletId)
    {
        var privateKey = GenerateSecureKey("TRON");
        var publicKey = GeneratePublicKey("TRON");
        var address = $"T{GenerateAddressHash(walletId, "TRON").Substring(0, 33)}";

        return new WalletAddress(
            Chain: "TRON",
            Address: address,
            PrivateKey: privateKey,
            PublicKey: publicKey,
            CreatedAt: DateTime.UtcNow
        );
    }

    private WalletAddress GenerateBscAddress(string walletId)
    {
        var privateKey = GenerateSecureKey("BSC");
        var publicKey = GeneratePublicKey("BSC");
        var address = $"0x{GenerateAddressHash(walletId, "BSC").Substring(0, 40)}";

        return new WalletAddress(
            Chain: "BSC",
            Address: address,
            PrivateKey: privateKey,
            PublicKey: publicKey,
            CreatedAt: DateTime.UtcNow
        );
    }

    private WalletAddress GenerateEthereumAddress(string walletId)
    {
        var privateKey = GenerateSecureKey("ETH");
        var publicKey = GeneratePublicKey("ETH");
        var address = $"0x{GenerateAddressHash(walletId, "ETH").Substring(0, 40)}";

        return new WalletAddress(
            Chain: "ETH",
            Address: address,
            PrivateKey: privateKey,
            PublicKey: publicKey,
            CreatedAt: DateTime.UtcNow
        );
    }

    private static string GenerateSecureKey(string chain)
    {
        var bytes = RandomNumberGenerator.GetBytes(32);
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string GeneratePublicKey(string chain)
    {
        var bytes = RandomNumberGenerator.GetBytes(33);
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string GenerateAddressHash(string walletId, string chain)
    {
        var data = $"{walletId}-{chain}-{DateTime.UtcNow.Ticks}";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
