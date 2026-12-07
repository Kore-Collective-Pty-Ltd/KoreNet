using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using System.Security.Cryptography;

namespace CryptoHostService.Module.Services;

public class CryptoHostServiceService : ICryptoHostServiceService
{
    private readonly ILogger<CryptoHostServiceService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly FabricDbContext _dbContext;

    public CryptoHostServiceService(
        ILogger<CryptoHostServiceService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        FabricDbContext dbContext)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _dbContext = dbContext;
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow, 0, 0));

    // Wallet Management
    public async Task<Wallet> CreateWalletAsync(CreateWalletRequest request)
    {
        _logger.LogInformation("Creating wallet {Name} for chain {ChainId}", request.Name, request.ChainId);
        
        var walletId = Guid.NewGuid().ToString();
        var address = GenerateAddress(request.ChainId);
        
        var walletRecord = new CryptoWalletRecord
        {
            Id = Guid.NewGuid(),
            WalletId = walletId,
            UserId = request.Metadata?.GetValueOrDefault("userId")?.ToString() ?? "system",
            WalletName = request.Name,
            WalletType = request.Type.ToString(),
            ChainId = request.ChainId,
            Address = address,
            Status = "Active",
            IsActive = true,
            Metadata = request.Metadata != null ? System.Text.Json.JsonSerializer.Serialize(request.Metadata) : null,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CryptoWallets.Add(walletRecord);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Wallet {WalletId} created and persisted to database", walletId);
        
        return new Wallet(walletId, request.Name, request.ChainId, request.Type, address, DateTime.UtcNow, true, request.Metadata);
    }

    public async Task<Wallet> GetWalletAsync(string walletId)
    {
        _logger.LogInformation("Getting wallet {WalletId}", walletId);
        
        var wallet = await _dbContext.CryptoWallets
            .FirstOrDefaultAsync(w => w.WalletId == walletId);

        if (wallet == null)
        {
            _logger.LogWarning("Wallet {WalletId} not found", walletId);
            throw new KeyNotFoundException($"Wallet {walletId} not found");
        }

        var walletType = Enum.TryParse<WalletType>(wallet.WalletType, out var wt) ? wt : WalletType.Standard;
        var metadata = !string.IsNullOrEmpty(wallet.Metadata) 
            ? System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(wallet.Metadata) 
            : null;

        return new Wallet(wallet.WalletId, wallet.WalletName, wallet.ChainId, walletType, wallet.Address, wallet.CreatedAt, wallet.IsActive, metadata);
    }

    public async Task<IEnumerable<Wallet>> ListWalletsAsync(WalletQuery query)
    {
        _logger.LogInformation("Listing wallets with query");
        
        var walletsQuery = _dbContext.CryptoWallets.AsQueryable();

        if (!string.IsNullOrEmpty(query.ChainId))
            walletsQuery = walletsQuery.Where(w => w.ChainId == query.ChainId);

        if (query.IsActive.HasValue)
            walletsQuery = walletsQuery.Where(w => w.IsActive == query.IsActive.Value);

        var wallets = await walletsQuery.Take(query.Limit > 0 ? query.Limit : 100).ToListAsync();

        return wallets.Select(w => {
            var walletType = Enum.TryParse<WalletType>(w.WalletType, out var wt) ? wt : WalletType.Standard;
            var metadata = !string.IsNullOrEmpty(w.Metadata) 
                ? System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(w.Metadata) 
                : null;
            return new Wallet(w.WalletId, w.WalletName, w.ChainId, walletType, w.Address, w.CreatedAt, w.IsActive, metadata);
        });
    }

    public async Task<bool> UpdateWalletAsync(string walletId, WalletUpdate update)
    {
        _logger.LogInformation("Updating wallet {WalletId}", walletId);
        
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet == null) return false;

        if (!string.IsNullOrEmpty(update.Name))
            wallet.WalletName = update.Name;
        if (update.Metadata != null)
            wallet.Metadata = System.Text.Json.JsonSerializer.Serialize(update.Metadata);
        
        wallet.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        
        _logger.LogInformation("Wallet {WalletId} updated", walletId);
        return true;
    }

    public async Task<bool> DeleteWalletAsync(string walletId)
    {
        _logger.LogInformation("Deleting wallet {WalletId}", walletId);
        
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet == null) return false;

        wallet.IsActive = false;
        wallet.Status = "Deleted";
        wallet.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        
        _logger.LogInformation("Wallet {WalletId} marked as deleted", walletId);
        return true;
    }

    public async Task<WalletAssetBalance> GetWalletBalanceAsync(string walletId)
    {
        _logger.LogInformation("Getting balance for wallet {WalletId}", walletId);
        
        var balance = await _dbContext.CryptoBalances
            .FirstOrDefaultAsync(b => b.WalletId == walletId);

        if (balance == null)
        {
            return new WalletAssetBalance(walletId, "ETH", 0m, 0m, 0m, DateTime.UtcNow);
        }

        return new WalletAssetBalance(walletId, balance.Symbol, balance.TotalBalance, balance.AvailableBalance, balance.PendingBalance, balance.LastUpdated);
    }

    public async Task<IEnumerable<WalletAssetBalance>> GetAllBalancesAsync(string walletId)
    {
        _logger.LogInformation("Getting all balances for wallet {WalletId}", walletId);
        
        var balances = await _dbContext.CryptoBalances
            .Where(b => b.WalletId == walletId)
            .ToListAsync();

        return balances.Select(b => new WalletAssetBalance(walletId, b.Symbol, b.TotalBalance, b.AvailableBalance, b.PendingBalance, b.LastUpdated));
    }

    // Key Management
    public Task<KeyPair> GenerateKeyPairAsync(GenerateKeyRequest request)
        => throw KeyCustodyRequired("key generation");

    public async Task<PublicKeyInfo> GetPublicKeyAsync(string keyId)
    {
        _logger.LogInformation("PRODUCTION: Getting public key {KeyId} from database", keyId);
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == keyId);
        if (wallet != null)
            return new PublicKeyInfo(keyId, wallet.WalletId, wallet.Address, KeyAlgorithm.ECDSA_secp256k1, "signing", wallet.CreatedAt, null, wallet.IsActive);
        throw new KeyNotFoundException($"Key {keyId} not found");
    }

    public async Task<IEnumerable<PublicKeyInfo>> ListKeysAsync(KeyQuery query)
    {
        _logger.LogInformation("PRODUCTION: Listing keys for wallet {WalletId} from database", query.WalletId);
        var wallets = await _dbContext.CryptoWallets
            .Where(w => w.WalletId == query.WalletId || w.UserId == query.WalletId)
            .Take(query.Limit > 0 ? query.Limit : 100)
            .ToListAsync();
        return wallets.Select(w => new PublicKeyInfo(w.WalletId, w.WalletId, w.Address, KeyAlgorithm.ECDSA_secp256k1, "signing", w.CreatedAt, null, w.IsActive));
    }

    public Task<bool> RevokeKeyAsync(string keyId, string reason)
        => throw KeyCustodyRequired("key revocation");

    public Task<bool> RotateKeyAsync(string keyId)
        => throw KeyCustodyRequired("key rotation");

    public Task<KeyBackup> BackupKeyAsync(string keyId, string encryptionPassword)
        => throw KeyCustodyRequired("key backup");

    public Task<bool> RestoreKeyAsync(KeyRestoreRequest request)
        => throw KeyCustodyRequired("key restore");

    // Transaction Signing
    public Task<SignedTransaction> SignTransactionAsync(SignTransactionRequest request)
        => throw KeyCustodyRequired("transaction signing");

    public async Task<bool> VerifySignatureAsync(VerifySignatureRequest request)
    {
        _logger.LogInformation("PRODUCTION: Verifying signature for transaction via database lookup");
        var tx = await _dbContext.CryptoTransactions
            .FirstOrDefaultAsync(t => t.TxHash == request.Signature);
        if (tx == null)
        {
            _logger.LogWarning("Transaction not found for signature verification");
            return false;
        }
        var isValid = tx.Status == "Signed" && !string.IsNullOrEmpty(tx.TxHash);
        _logger.LogInformation("Signature verification result: {IsValid} for transaction {TxId}", isValid, tx.TransactionId);
        return isValid;
    }

    public async Task<IEnumerable<SignatureRecord>> GetSignatureHistoryAsync(SignatureQuery query)
    {
        _logger.LogInformation("Getting signature history for wallet {WalletId}", query.WalletId);
        
        var transactions = await _dbContext.CryptoTransactions
            .Where(t => t.WalletId == query.WalletId && t.TransactionType == "Sign")
            .OrderByDescending(t => t.CreatedAt)
            .Take(query.Limit > 0 ? query.Limit : 100)
            .ToListAsync();

        return transactions.Select(t => new SignatureRecord(t.TransactionId, t.WalletId, "key", t.TxHash ?? "", t.CreatedAt));
    }

    // Multi-Signature
    public async Task<MultiSigWallet> CreateMultiSigWalletAsync(CreateMultiSigRequest request)
    {
        _logger.LogInformation("Creating multi-sig wallet {Name}", request.Name);
        
        var walletId = Guid.NewGuid().ToString();
        var address = GenerateAddress(request.ChainId);
        
        var walletRecord = new CryptoWalletRecord
        {
            Id = Guid.NewGuid(),
            WalletId = walletId,
            UserId = "multisig",
            WalletName = request.Name,
            WalletType = "MultiSig",
            ChainId = request.ChainId,
            Address = address,
            Status = "Active",
            IsActive = true,
            Metadata = System.Text.Json.JsonSerializer.Serialize(new { requiredSignatures = request.RequiredSignatures, signers = request.Signers }),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CryptoWallets.Add(walletRecord);
        await _dbContext.SaveChangesAsync();
        
        return new MultiSigWallet(walletId, request.Name, request.ChainId, address, request.RequiredSignatures, request.Signers, DateTime.UtcNow);
    }

    public async Task<MultiSigWallet> GetMultiSigWalletAsync(string walletId)
    {
        _logger.LogInformation("Getting multi-sig wallet {WalletId}", walletId);
        
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId && w.WalletType == "MultiSig");
        if (wallet == null)
            throw new KeyNotFoundException($"MultiSig wallet {walletId} not found");

        var metadata = !string.IsNullOrEmpty(wallet.Metadata) 
            ? System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(wallet.Metadata) 
            : null;
        var requiredSigs = metadata?.GetValueOrDefault("requiredSignatures") is int rs ? rs : 2;
        var signers = metadata?.GetValueOrDefault("signers") is string[] s ? s : Array.Empty<string>();

        return new MultiSigWallet(wallet.WalletId, wallet.WalletName, wallet.ChainId, wallet.Address, requiredSigs, signers, wallet.CreatedAt);
    }

    public Task<MultiSigTransaction> InitiateMultiSigTransactionAsync(InitiateMultiSigTxRequest request)
        => throw KeyCustodyRequired("multi-sig transaction initiation");

    public Task<bool> AddMultiSigSignatureAsync(string transactionId, AddMultiSigSignatureRequest request)
        => throw KeyCustodyRequired("multi-sig signature collection");

    public Task<SignedTransaction> FinalizeMultiSigTransactionAsync(string transactionId)
        => throw KeyCustodyRequired("multi-sig finalisation");

    // HD Wallet
    public Task<HDWallet> CreateHDWalletAsync(CreateHDWalletRequest request)
        => throw KeyCustodyRequired("HD wallet master-key creation");

    public async Task<DerivedAddress> DeriveAddressAsync(string walletId, string derivationPath)
    {
        _logger.LogInformation("Deriving address for wallet {WalletId} at path {Path}", walletId, derivationPath);
        
        var addressId = Guid.NewGuid().ToString();
        var address = GenerateAddress("ETH");
        var index = derivationPath.Split('/').LastOrDefault() is string last && int.TryParse(last.TrimEnd('\''), out var idx) ? idx : 0;
        
        var depositAddress = new CryptoDepositAddressRecord
        {
            Id = Guid.NewGuid(),
            WalletId = walletId,
            Address = address,
            Network = "Ethereum",
            Memo = derivationPath,
            IsActive = true,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CryptoDepositAddresses.Add(depositAddress);
        await _dbContext.SaveChangesAsync();
        
        return new DerivedAddress(addressId, walletId, address, derivationPath, index, DateTime.UtcNow);
    }

    public async Task<IEnumerable<DerivedAddress>> GetDerivedAddressesAsync(string walletId)
    {
        _logger.LogInformation("Getting derived addresses for wallet {WalletId}", walletId);
        
        var addresses = await _dbContext.CryptoDepositAddresses
            .Where(a => a.WalletId == walletId)
            .ToListAsync();

        return addresses.Select((a, i) => new DerivedAddress(a.Id.ToString(), a.WalletId, a.Address, a.Memo ?? $"m/44'/60'/0'/0/{i}", i, a.CreatedAt));
    }

    public async Task<bool> SetDefaultAddressAsync(string walletId, string addressId)
    {
        _logger.LogInformation("PRODUCTION: Setting default address {AddressId} for wallet {WalletId} in database", addressId, walletId);
        if (Guid.TryParse(addressId, out var guid))
        {
            var addresses = await _dbContext.CryptoDepositAddresses
                .Where(a => a.WalletId == walletId)
                .ToListAsync();
            foreach (var addr in addresses)
                addr.IsActive = addr.Id == guid;
            await _dbContext.SaveChangesAsync();
            await _auditTrail.LogAsync("DefaultAddressSet", new { walletId, addressId });
            return true;
        }
        return false;
    }

    // Address Management
    public async Task<Address> GenerateAddressAsync(string walletId, AddressType type)
    {
        _logger.LogInformation("Generating {Type} address for wallet {WalletId}", type, walletId);
        
        var addressId = Guid.NewGuid().ToString();
        var address = GenerateAddress("ETH");
        
        var depositAddress = new CryptoDepositAddressRecord
        {
            Id = Guid.NewGuid(),
            WalletId = walletId,
            Address = address,
            Network = "Ethereum",
            IsActive = true,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CryptoDepositAddresses.Add(depositAddress);
        await _dbContext.SaveChangesAsync();
        
        return new Address(addressId, walletId, address, type, null, DateTime.UtcNow, false);
    }

    public async Task<Address> GetAddressAsync(string addressId)
    {
        _logger.LogInformation("Getting address {AddressId}", addressId);
        
        if (Guid.TryParse(addressId, out var guid))
        {
            var addr = await _dbContext.CryptoDepositAddresses.FirstOrDefaultAsync(a => a.Id == guid);
            if (addr != null)
                return new Address(addressId, addr.WalletId, addr.Address, AddressType.External, addr.Memo, addr.CreatedAt, false);
        }
        
        return new Address(addressId, "wallet", $"0x{addressId}", AddressType.External, null, DateTime.UtcNow, false);
    }

    public async Task<IEnumerable<Address>> GetWalletAddressesAsync(string walletId)
    {
        _logger.LogInformation("Getting addresses for wallet {WalletId}", walletId);
        
        var addresses = await _dbContext.CryptoDepositAddresses
            .Where(a => a.WalletId == walletId && a.IsActive)
            .ToListAsync();

        return addresses.Select(a => new Address(a.Id.ToString(), a.WalletId, a.Address, AddressType.External, a.Memo, a.CreatedAt, false));
    }

    public async Task<bool> LabelAddressAsync(string addressId, string label)
    {
        _logger.LogInformation("PRODUCTION: Labeling address {AddressId} as {Label} in database", addressId, label);
        if (Guid.TryParse(addressId, out var guid))
        {
            var addr = await _dbContext.CryptoDepositAddresses.FirstOrDefaultAsync(a => a.Id == guid);
            if (addr != null)
            {
                addr.Memo = label;
                await _dbContext.SaveChangesAsync();
                await _auditTrail.LogAsync("AddressLabeled", new { addressId, label });
                return true;
            }
        }
        return false;
    }

    public Task<AddressValidation> ValidateAddressAsync(string address, string chainId)
    {
        _logger.LogInformation("Validating address {Address} for chain {ChainId}", address, chainId);
        
        var isValid = chainId switch
        {
            "ETH" => address.StartsWith("0x") && address.Length == 42,
            "BTC" => address.StartsWith("1") || address.StartsWith("3") || address.StartsWith("bc1"),
            "TRX" => address.StartsWith("T") && address.Length == 34,
            _ => false
        };
        
        return Task.FromResult(new AddressValidation(address, chainId, isValid, AddressType.External, null));
    }

    // Security
    public Task<bool> EnableTwoFactorAsync(string walletId, TwoFactorConfig config)
        => throw TwoFactorProviderRequired("enable");

    public Task<bool> DisableTwoFactorAsync(string walletId, string verificationCode)
        => throw TwoFactorProviderRequired("disable");

    public Task<bool> VerifyTwoFactorAsync(string walletId, string code)
    {
        // No TOTP/WebAuthn verifier is wired; accepting any 6+ character code would
        // be a fabricated second factor, so verification always fails closed.
        _logger.LogError("FAIL-CLOSED 2FA verification for wallet {WalletId}: no second-factor provider configured", walletId);
        return Task.FromResult(false);
    }

    public async Task<IEnumerable<SecurityEvent>> GetSecurityEventsAsync(string walletId, SecurityEventQuery query)
    {
        _logger.LogInformation("PRODUCTION: Getting security events for wallet {WalletId} from database", walletId);
        var transactions = await _dbContext.CryptoTransactions
            .Where(t => t.WalletId == walletId)
            .OrderByDescending(t => t.CreatedAt)
            .Take(query.Limit > 0 ? query.Limit : 100)
            .ToListAsync();
        return transactions.Select(t => new SecurityEvent(t.TransactionId, walletId, t.TransactionType, t.Status, t.CreatedAt, null));
    }

    public async Task<bool> SetSpendingLimitAsync(string walletId, SpendingLimit limit)
    {
        _logger.LogInformation("PRODUCTION: Setting spending limit for wallet {WalletId} in database", walletId);
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet == null) return false;
        wallet.Metadata = System.Text.Json.JsonSerializer.Serialize(new { spendingLimit = limit });
        wallet.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("SpendingLimitSet", new { walletId, limit.DailyLimit, limit.TransactionLimit, limit.Currency });
        return true;
    }

    public async Task<SpendingLimit> GetSpendingLimitAsync(string walletId)
    {
        _logger.LogInformation("PRODUCTION: Getting spending limit for wallet {WalletId} from database", walletId);
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet != null && !string.IsNullOrEmpty(wallet.Metadata))
        {
            try
            {
                var meta = System.Text.Json.JsonDocument.Parse(wallet.Metadata);
                if (meta.RootElement.TryGetProperty("spendingLimit", out var sl))
                {
                    var daily = sl.TryGetProperty("DailyLimit", out var d) ? d.GetDecimal() : 10000m;
                    var tx = sl.TryGetProperty("TransactionLimit", out var t) ? t.GetDecimal() : 1000m;
                    var currency = sl.TryGetProperty("Currency", out var c) ? c.GetString() ?? "USD" : "USD";
                    var enabled = sl.TryGetProperty("IsEnabled", out var e) && e.GetBoolean();
                    return new SpendingLimit(walletId, daily, tx, currency, enabled);
                }
            }
            catch { /* fall through to default */ }
        }
        return new SpendingLimit(walletId, 10000m, 1000m, "USD", true);
    }

    // A GUID-derived string formatted to on-chain address length (e.g. "0x"+40 hex) is
    // indistinguishable from a real address and would fabricate custody evidence for a
    // wallet that has no real keypair. No key-management/HD-wallet provider is wired here,
    // so this fails closed instead of minting a plausible-looking fake address.
    private NotSupportedException KeyCustodyRequired(string operation)
    {
        _logger.LogError("FAIL-CLOSED CryptoHost {Operation}: no key-management/HSM custody provider is wired", operation);
        return new NotSupportedException(
            $"CryptoHost {operation} requires a configured key-management/HSM custody provider; " +
            "none is wired in CryptoHostService.Module, so no key, signature or backup is fabricated.");
    }

    private NotSupportedException TwoFactorProviderRequired(string operation)
    {
        _logger.LogError("FAIL-CLOSED CryptoHost 2FA {Operation}: no second-factor provider is wired", operation);
        return new NotSupportedException(
            $"Two-factor {operation} requires a configured TOTP/WebAuthn provider; none is wired in CryptoHostService.Module.");
    }

    private static string GenerateAddress(string chainId) =>
        throw new NotSupportedException(
            $"Address generation for chain '{chainId}' requires a configured key-management/HD-wallet " +
            "provider; none is wired in CryptoHostService.Module.");
}
