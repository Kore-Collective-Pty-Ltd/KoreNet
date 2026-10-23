using Common.Fabric.Audit;
using Common.Fabric.Logging;
using CryptoHostService.Module.Services.Custody;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace CryptoHostService.Module.Services;

public class CryptoHostServiceService : ICryptoHostServiceService
{
    private readonly ILogger<CryptoHostServiceService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly FabricDbContext _dbContext;
    private readonly KeyVaultKeyStore _keyStore;

    public CryptoHostServiceService(
        ILogger<CryptoHostServiceService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        FabricDbContext dbContext,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _dbContext = dbContext;
        // Custody gate: IsConfigured=false means every key-minting/signing path
        // fails closed via KeyVaultKeyStore.Client() rather than fabricating
        // keys, addresses or signatures.
        _keyStore = new KeyVaultKeyStore(configuration, logger);
    }

    private static string WalletCustodyName(string walletId) =>
        KeyVaultKeyStore.CustodyName("cryptohost", walletId);

    private static string KeyCustodyName(string keyId) =>
        KeyVaultKeyStore.CustodyName("cryptohost-key", keyId);

    private static string HdSeedCustodyName(string walletId) =>
        KeyVaultKeyStore.CustodyName("cryptohost-hd", walletId, "seed");

    private static string HdChildCustodyName(string walletId, string derivationPath) =>
        KeyVaultKeyStore.CustodyName("cryptohost-hd", walletId, "p", derivationPath);

    private static string AddressCustodyName(string addressId) =>
        KeyVaultKeyStore.CustodyName("cryptohost-addr", addressId);

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow, 0, 0));

    /// <summary>
    /// Mint a real chain key, vault the private material under a custody-named
    /// secret, and return the derived address. Fails closed when no key-custody
    /// backend is configured or the chain has no supported address scheme.
    /// </summary>
    private async Task<string> GenerateCustodiedAddressAsync(string chainId, string custodyName, string walletId, CancellationToken ct = default)
    {
        var (address, algorithm, privateKeyHex, publicKeyHex) = ChainCrypto.GenerateChainKey(chainId);
        await _keyStore.PutAsync(custodyName, new
        {
            algorithm,
            privateKeyHex,
            publicKeyHex,
            walletId,
            chainId,
            address,
            status = "active",
            createdUtc = DateTime.UtcNow
        }, new Dictionary<string, string> { ["walletId"] = walletId, ["chainId"] = chainId }, ct);

        await _auditTrail.LogAsync("CustodialKey.Minted", new
        {
            custodyName,
            walletId,
            chainId,
            algorithm,
            address,
            timestamp = DateTime.UtcNow
        });
        return address;
    }

    /// <summary>Fetch custodied key material. Returns null when absent — callers decide closed behaviour.</summary>
    private async Task<(string Algorithm, byte[] PrivateKey, string PublicKeyHex)?> GetCustodiedKeyAsync(string custodyName, CancellationToken ct)
    {
        using var doc = await _keyStore.GetAsync(custodyName, ct);
        if (doc is null) return null;
        var root = doc.RootElement;
        if (!root.TryGetProperty("privateKeyHex", out var privProp) || privProp.GetString() is not { } privHex)
            return null;
        var algorithm = root.TryGetProperty("algorithm", out var a) ? a.GetString() ?? "secp256k1" : "secp256k1";
        var publicKeyHex = root.TryGetProperty("publicKeyHex", out var p) ? p.GetString() ?? string.Empty : string.Empty;
        return (algorithm, ChainCrypto.UnHex(privHex), publicKeyHex);
    }

    private static Dictionary<string, JsonElement> MetadataMap(string? metadata)
    {
        var map = new Dictionary<string, JsonElement>();
        if (string.IsNullOrWhiteSpace(metadata)) return map;
        try
        {
            using var doc = JsonDocument.Parse(metadata);
            foreach (var prop in doc.RootElement.EnumerateObject())
                map[prop.Name] = prop.Value.Clone();
        }
        catch (JsonException) { /* unparseable metadata treated as empty */ }
        return map;
    }

    private static string SerializeMetadata(Dictionary<string, JsonElement> map) =>
        JsonSerializer.Serialize(map);

    // Wallet Management
    public async Task<Wallet> CreateWalletAsync(CreateWalletRequest request)
    {
        _logger.LogInformation("Creating wallet {Name} for chain {ChainId}", request.Name, request.ChainId);

        var walletId = Guid.NewGuid().ToString();
        var address = await GenerateCustodiedAddressAsync(request.ChainId, WalletCustodyName(walletId), walletId);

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

    private static string AlgorithmName(KeyAlgorithm algorithm) => algorithm switch
    {
        KeyAlgorithm.ECDSA_secp256k1 => "secp256k1",
        KeyAlgorithm.ECDSA_secp256r1 => "secp256r1",
        KeyAlgorithm.Ed25519 => "ed25519",
        KeyAlgorithm.RSA => "rsa",
        _ => throw new NotSupportedException($"Key algorithm '{algorithm}' is not supported.")
    };

    /// <summary>Generate real key material for an algorithm. Returns (privateKeyBytes, publicKeyBytes-for-storage, publicKey-display).</summary>
    private static (byte[] PrivateKey, byte[] PublicKey, string PublicKeyDisplay) GenerateKeyMaterial(string algorithm)
    {
        switch (algorithm)
        {
            case "secp256k1":
            {
                var k = ChainCrypto.GenerateSecp256k1();
                return (k.PrivateKey, k.PublicUncompressed, ChainCrypto.Hex(k.PublicUncompressed));
            }
            case "ed25519":
            {
                var priv = new Org.BouncyCastle.Crypto.Parameters.Ed25519PrivateKeyParameters(new Org.BouncyCastle.Security.SecureRandom());
                var pub = priv.GeneratePublicKey().GetEncoded();
                return (priv.GetEncoded(), pub, ChainCrypto.Hex(pub));
            }
            case "secp256r1":
            {
                using var ecdsa = ECDsa.Create(ECCurve.NamedCurves.nistP256);
                var pub = ecdsa.ExportSubjectPublicKeyInfo();
                return (ecdsa.ExportPkcs8PrivateKey(), pub, ChainCrypto.Hex(pub));
            }
            case "rsa":
            {
                using var rsa = RSA.Create(2048);
                var pub = rsa.ExportSubjectPublicKeyInfo();
                return (rsa.ExportPkcs8PrivateKey(), pub, Convert.ToBase64String(pub));
            }
            default:
                throw new NotSupportedException($"Key algorithm '{algorithm}' is not supported.");
        }
    }

    // Key Management
    public async Task<KeyPair> GenerateKeyPairAsync(GenerateKeyRequest request)
    {
        _logger.LogInformation("Generating key pair for wallet {WalletId}", request.WalletId);

        var keyId = Guid.NewGuid().ToString();
        var algorithm = AlgorithmName(request.Algorithm);
        var (privateKey, _, publicKeyDisplay) = GenerateKeyMaterial(algorithm);

        await _keyStore.PutAsync(KeyCustodyName(keyId), new
        {
            algorithm,
            privateKeyHex = ChainCrypto.Hex(privateKey),
            publicKeyHex = publicKeyDisplay,
            walletId = request.WalletId,
            purpose = request.Purpose,
            status = "active",
            createdUtc = DateTime.UtcNow,
            expiresAtUtc = request.ExpiresAt
        }, new Dictionary<string, string> { ["walletId"] = request.WalletId, ["purpose"] = request.Purpose }, CancellationToken.None);

        await _auditTrail.LogAsync("KeyPairGenerated", new { keyId, walletId = request.WalletId, algorithm, custody = "keyvault" });

        return new KeyPair(keyId, request.WalletId, publicKeyDisplay, request.Algorithm, request.Purpose, DateTime.UtcNow, request.ExpiresAt);
    }

    public async Task<PublicKeyInfo> GetPublicKeyAsync(string keyId)
    {
        _logger.LogInformation("Getting public key {KeyId} from key custody", keyId);
        using var doc = await _keyStore.GetAsync(KeyCustodyName(keyId), CancellationToken.None);
        if (doc is null)
        {
            await _auditTrail.LogAsync("PublicKey.NotFound", new { keyId });
            throw new KeyNotFoundException($"No custodied key exists for key id '{keyId}'.");
        }
        var root = doc.RootElement;
        var algorithm = root.TryGetProperty("algorithm", out var a) ? AlgorithmParse(a.GetString() ?? "secp256k1") : KeyAlgorithm.ECDSA_secp256k1;
        var walletId = root.TryGetProperty("walletId", out var w) ? w.GetString() ?? string.Empty : string.Empty;
        var publicKey = root.TryGetProperty("publicKeyHex", out var p) ? p.GetString() ?? string.Empty : string.Empty;
        var purpose = root.TryGetProperty("purpose", out var pu) ? pu.GetString() ?? "signing" : "signing";
        var active = root.TryGetProperty("status", out var s) && s.GetString() == "active";
        var created = root.TryGetProperty("createdUtc", out var c) && c.TryGetDateTime(out var cdt) ? cdt : DateTime.UtcNow;
        return new PublicKeyInfo(keyId, walletId, publicKey, algorithm, purpose, created, null, active);
    }

    private static KeyAlgorithm AlgorithmParse(string name) => name switch
    {
        "secp256k1" => KeyAlgorithm.ECDSA_secp256k1,
        "secp256r1" => KeyAlgorithm.ECDSA_secp256r1,
        "ed25519" => KeyAlgorithm.Ed25519,
        "rsa" => KeyAlgorithm.RSA,
        _ => KeyAlgorithm.ECDSA_secp256k1
    };

    public async Task<IEnumerable<PublicKeyInfo>> ListKeysAsync(KeyQuery query)
    {
        _logger.LogInformation("Listing custodied keys for wallet {WalletId}", query.WalletId);
        var secrets = await _keyStore.ListAsync("cryptohost-key-", CancellationToken.None);
        var results = new List<PublicKeyInfo>();
        foreach (var (name, tags) in secrets)
        {
            if (!string.IsNullOrWhiteSpace(query.WalletId)
                && (!tags.TryGetValue("walletId", out var w) || w != query.WalletId))
                continue;
            using var doc = await _keyStore.GetAsync(name, CancellationToken.None);
            if (doc is null) continue;
            var root = doc.RootElement;
            var algorithm = AlgorithmParse(root.TryGetProperty("algorithm", out var a) ? a.GetString() ?? "secp256k1" : "secp256k1");
            if (query.Algorithm.HasValue && algorithm != query.Algorithm.Value) continue;
            var active = root.TryGetProperty("status", out var s) && s.GetString() == "active";
            if (query.IsActive.HasValue && active != query.IsActive.Value) continue;
            results.Add(new PublicKeyInfo(
                name["cryptohost-key-".Length..],
                root.TryGetProperty("walletId", out var wid) ? wid.GetString() ?? string.Empty : string.Empty,
                root.TryGetProperty("publicKeyHex", out var p) ? p.GetString() ?? string.Empty : string.Empty,
                algorithm,
                root.TryGetProperty("purpose", out var pu) ? pu.GetString() ?? "signing" : "signing",
                DateTime.UtcNow, null, active));
            if (results.Count >= (query.Limit > 0 ? query.Limit : 100)) break;
        }
        return results;
    }

    public async Task<bool> RevokeKeyAsync(string keyId, string reason)
    {
        _logger.LogInformation("Revoking key {KeyId} for reason: {Reason}", keyId, reason);
        var custodyName = KeyCustodyName(keyId);
        using var doc = await _keyStore.GetAsync(custodyName, CancellationToken.None);
        if (doc is null) return false;

        var payload = MetadataMap(doc.RootElement.GetRawText());
        payload["status"] = JsonDocument.Parse("\"revoked\"").RootElement;
        payload["revokedReason"] = JsonDocument.Parse(JsonSerializer.Serialize(reason ?? string.Empty)).RootElement;
        payload["revokedUtc"] = JsonDocument.Parse(JsonSerializer.Serialize(DateTime.UtcNow)).RootElement;
        await _keyStore.PutAsync(custodyName, payload, null, CancellationToken.None);
        await _auditTrail.LogAsync("KeyRevoked", new { keyId, reason });
        return true;
    }

    public async Task<bool> RotateKeyAsync(string keyId)
    {
        _logger.LogInformation("Rotating key {KeyId}", keyId);
        var custodyName = KeyCustodyName(keyId);
        var existing = await GetCustodiedKeyAsync(custodyName, CancellationToken.None);
        if (existing is null) return false;

        var (privateKey, _, publicKeyDisplay) = GenerateKeyMaterial(existing.Value.Algorithm);
        await _keyStore.PutAsync(custodyName, new
        {
            algorithm = existing.Value.Algorithm,
            privateKeyHex = ChainCrypto.Hex(privateKey),
            publicKeyHex = publicKeyDisplay,
            status = "active",
            rotatedUtc = DateTime.UtcNow,
            previousPublicKeyHex = existing.Value.PublicKeyHex
        }, null, CancellationToken.None);
        await _auditTrail.LogAsync("KeyRotated", new { keyId, algorithm = existing.Value.Algorithm });
        return true;
    }

    public async Task<KeyBackup> BackupKeyAsync(string keyId, string encryptionPassword)
    {
        _logger.LogInformation("Backing up key {KeyId}", keyId);
        var existing = await GetCustodiedKeyAsync(KeyCustodyName(keyId), CancellationToken.None)
            ?? await GetCustodiedKeyAsync(WalletCustodyName(keyId), CancellationToken.None);
        if (existing is null)
            throw new KeyNotFoundException($"No custodied key exists for key id '{keyId}'.");

        var salt = RandomNumberGenerator.GetBytes(16);
        var nonce = RandomNumberGenerator.GetBytes(12);
        var key = Rfc2898DeriveBytes.Pbkdf2(encryptionPassword, salt, 210_000, HashAlgorithmName.SHA256, 32);
        var plaintext = JsonSerializer.SerializeToUtf8Bytes(new
        {
            algorithm = existing.Value.Algorithm,
            privateKeyHex = ChainCrypto.Hex(existing.Value.PrivateKey),
            publicKeyHex = existing.Value.PublicKeyHex
        });
        var ciphertext = new byte[plaintext.Length];
        var tag = new byte[16];
        using (var gcm = new AesGcm(key, 16))
            gcm.Encrypt(nonce, plaintext, ciphertext, tag);
        CryptographicOperations.ZeroMemory(key);

        var blob = JsonSerializer.Serialize(new
        {
            v = 1,
            kdf = "PBKDF2-SHA256-210000",
            salt = Convert.ToBase64String(salt),
            nonce = Convert.ToBase64String(nonce),
            tag = Convert.ToBase64String(tag),
            ciphertext = Convert.ToBase64String(ciphertext)
        });
        await _auditTrail.LogAsync("KeyBackedUp", new { keyId, algorithm = existing.Value.Algorithm });
        return new KeyBackup(keyId, blob, "AES-256-GCM", DateTime.UtcNow);
    }

    public async Task<bool> RestoreKeyAsync(KeyRestoreRequest request)
    {
        _logger.LogInformation("Restoring key for wallet {WalletId}", request.WalletId);
        try
        {
            using var blob = JsonDocument.Parse(request.EncryptedData);
            var root = blob.RootElement;
            var salt = Convert.FromBase64String(root.GetProperty("salt").GetString()!);
            var nonce = Convert.FromBase64String(root.GetProperty("nonce").GetString()!);
            var tag = Convert.FromBase64String(root.GetProperty("tag").GetString()!);
            var ciphertext = Convert.FromBase64String(root.GetProperty("ciphertext").GetString()!);

            var key = Rfc2898DeriveBytes.Pbkdf2(request.DecryptionPassword, salt, 210_000, HashAlgorithmName.SHA256, 32);
            var plaintext = new byte[ciphertext.Length];
            using (var gcm = new AesGcm(key, 16))
                gcm.Decrypt(nonce, ciphertext, tag, plaintext);
            CryptographicOperations.ZeroMemory(key);

            using var keyDoc = JsonDocument.Parse(plaintext);
            var kr = keyDoc.RootElement;
            await _keyStore.PutAsync(WalletCustodyName(request.WalletId), new
            {
                algorithm = kr.TryGetProperty("algorithm", out var a) ? a.GetString() : "secp256k1",
                privateKeyHex = kr.GetProperty("privateKeyHex").GetString(),
                publicKeyHex = kr.TryGetProperty("publicKeyHex", out var p) ? p.GetString() : string.Empty,
                walletId = request.WalletId,
                status = "active",
                restoredUtc = DateTime.UtcNow
            }, new Dictionary<string, string> { ["walletId"] = request.WalletId }, CancellationToken.None);

            await _auditTrail.LogAsync("KeyRestored", new { walletId = request.WalletId });
            return true;
        }
        catch (CryptographicException)
        {
            await _auditTrail.LogAsync("KeyRestore.Failed", new { walletId = request.WalletId, reason = "decryption failed - bad password or corrupt backup" });
            return false;
        }
        catch (JsonException)
        {
            await _auditTrail.LogAsync("KeyRestore.Failed", new { walletId = request.WalletId, reason = "malformed backup payload" });
            return false;
        }
    }

    // Transaction Signing
    public async Task<SignedTransaction> SignTransactionAsync(SignTransactionRequest request)
    {
        _logger.LogInformation("Signing transaction for wallet {WalletId}", request.WalletId);

        // Resolve signing material: explicit key id first, then the wallet's primary custody key.
        var key = !string.IsNullOrWhiteSpace(request.KeyId)
            ? await GetCustodiedKeyAsync(KeyCustodyName(request.KeyId), CancellationToken.None)
              ?? await GetCustodiedKeyAsync(WalletCustodyName(request.WalletId), CancellationToken.None)
            : await GetCustodiedKeyAsync(WalletCustodyName(request.WalletId), CancellationToken.None);

        if (key is null)
        {
            await _auditTrail.LogAsync("SignTransaction.Refused", new { request.WalletId, request.KeyId, reason = "NO_CUSTODY_KEY" });
            throw new InvalidOperationException(
                $"PRODUCTION ERROR: no custodied key exists for wallet '{request.WalletId}' (key '{request.KeyId}'). " +
                "Refusing to sign — a fabricated signature would assert a transaction the key never approved.");
        }

        var payload = Encoding.UTF8.GetBytes(request.UnsignedTransaction);
        var (signatureHex, publicKeyHex) = ChainCrypto.SignPayload(
            key.Value.Algorithm, key.Value.PrivateKey, payload, request.ChainId);

        var txId = Guid.NewGuid().ToString();
        var signedData = $"{request.UnsignedTransaction}.sig.{signatureHex}";
        var txHash = ChainCrypto.Hex(SHA256.HashData(Encoding.UTF8.GetBytes(signedData)));

        var txRecord = new CryptoTransactionRecord
        {
            Id = Guid.NewGuid(),
            TransactionId = txId,
            TxHash = txHash,
            WalletId = request.WalletId,
            TransactionType = "Sign",
            Status = "Signed",
            Network = request.ChainId ?? string.Empty,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CryptoTransactions.Add(txRecord);
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("TransactionSigned", new { txId, request.WalletId, keyId = request.KeyId, algorithm = key.Value.Algorithm, txHash });

        return new SignedTransaction(txId, signedData, signatureHex, publicKeyHex, DateTime.UtcNow);
    }

    public async Task<bool> VerifySignatureAsync(VerifySignatureRequest request)
    {
        _logger.LogInformation("Verifying signature cryptographically ({Algorithm})", request.Algorithm);
        try
        {
            var algorithm = AlgorithmName(request.Algorithm);
            var signature = ChainCrypto.UnHex(request.Signature);
            byte[] publicKey;
            try { publicKey = ChainCrypto.UnHex(request.PublicKey); }
            catch (FormatException) { publicKey = Convert.FromBase64String(request.PublicKey); }

            var valid = ChainCrypto.VerifyPayload(algorithm, publicKey, Encoding.UTF8.GetBytes(request.Data), signature);
            await _auditTrail.LogAsync("SignatureVerified", new { algorithm, valid });
            return valid;
        }
        catch (Exception ex) when (ex is FormatException or NotSupportedException or ArgumentException)
        {
            _logger.LogWarning(ex, "Signature verification could not run: malformed inputs");
            await _auditTrail.LogAsync("SignatureVerify.Rejected", new { request.Algorithm, error = ex.Message });
            return false;
        }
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
        var address = await GenerateCustodiedAddressAsync(request.ChainId, WalletCustodyName(walletId), walletId);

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

        var metadata = MetadataMap(wallet.Metadata);
        var requiredSigs = metadata.TryGetValue("requiredSignatures", out var rsEl) && rsEl.ValueKind == JsonValueKind.Number
            ? rsEl.GetInt32()
            : 2;
        var signers = metadata.TryGetValue("signers", out var sEl) && sEl.ValueKind == JsonValueKind.Array
            ? sEl.EnumerateArray().Select(e => e.ToString()).ToArray()
            : Array.Empty<string>();

        return new MultiSigWallet(wallet.WalletId, wallet.WalletName, wallet.ChainId, wallet.Address, requiredSigs, signers, wallet.CreatedAt);
    }

    private sealed record MultiSigTxState(
        string UnsignedTransaction,
        string InitiatorId,
        int RequiredSignatures,
        List<string> Signers,
        List<(string SignerId, string Signature)> Collected);

    private static MultiSigTxState ReadMultiSigState(CryptoTransactionRecord tx)
    {
        var map = MetadataMap(tx.Metadata);
        var required = map.TryGetValue("requiredSignatures", out var rsEl) && rsEl.ValueKind == JsonValueKind.Number ? rsEl.GetInt32() : 2;
        var signers = map.TryGetValue("signers", out var sEl) && sEl.ValueKind == JsonValueKind.Array
            ? sEl.EnumerateArray().Select(e => e.ToString()).ToList()
            : new List<string>();
        var collected = map.TryGetValue("collected", out var cEl) && cEl.ValueKind == JsonValueKind.Array
            ? cEl.EnumerateArray().Select(e => (
                e.TryGetProperty("signerId", out var sid) ? sid.GetString() ?? string.Empty : string.Empty,
                e.TryGetProperty("signature", out var sig) ? sig.GetString() ?? string.Empty : string.Empty))
              .Where(t => t.Item1.Length > 0).ToList()
            : new List<(string, string)>();
        var unsigned = map.TryGetValue("unsignedTransaction", out var u) ? u.GetString() ?? string.Empty : string.Empty;
        var initiator = map.TryGetValue("initiatorId", out var i) ? i.GetString() ?? string.Empty : string.Empty;
        return new MultiSigTxState(unsigned, initiator, required, signers, collected);
    }

    private static void WriteMultiSigState(CryptoTransactionRecord tx, MultiSigTxState state)
    {
        tx.Metadata = JsonSerializer.Serialize(new
        {
            unsignedTransaction = state.UnsignedTransaction,
            initiatorId = state.InitiatorId,
            requiredSignatures = state.RequiredSignatures,
            signers = state.Signers,
            collected = state.Collected.Select(c => new { signerId = c.SignerId, signature = c.Signature })
        });
    }

    public async Task<MultiSigTransaction> InitiateMultiSigTransactionAsync(InitiateMultiSigTxRequest request)
    {
        _logger.LogInformation("Initiating multi-sig transaction for wallet {WalletId}", request.WalletId);

        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == request.WalletId && w.WalletType == "MultiSig");
        if (wallet is null)
            throw new KeyNotFoundException($"MultiSig wallet '{request.WalletId}' not found.");

        var meta = MetadataMap(wallet.Metadata);
        var required = meta.TryGetValue("requiredSignatures", out var rsEl) && rsEl.ValueKind == JsonValueKind.Number ? rsEl.GetInt32() : 2;
        var signers = meta.TryGetValue("signers", out var sEl) && sEl.ValueKind == JsonValueKind.Array
            ? sEl.EnumerateArray().Select(e => e.ToString()).ToList()
            : new List<string>();
        if (signers.Count > 0 && !signers.Contains(request.InitiatorId))
        {
            await _auditTrail.LogAsync("MultiSig.Initiate.Refused", new { request.WalletId, request.InitiatorId, reason = "INITIATOR_NOT_A_SIGNER" });
            throw new UnauthorizedAccessException($"Initiator '{request.InitiatorId}' is not a registered signer for wallet '{request.WalletId}'.");
        }

        var txId = Guid.NewGuid().ToString();
        var txRecord = new CryptoTransactionRecord
        {
            Id = Guid.NewGuid(),
            TransactionId = txId,
            WalletId = request.WalletId,
            TransactionType = "MultiSig",
            Status = "Pending",
            Network = wallet.ChainId,
            CreatedAt = DateTime.UtcNow
        };
        WriteMultiSigState(txRecord, new MultiSigTxState(request.UnsignedTransaction, request.InitiatorId, required, signers, new()));

        _dbContext.CryptoTransactions.Add(txRecord);
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("MultiSig.Initiated", new { txId, request.WalletId, request.InitiatorId, required });

        return new MultiSigTransaction(txId, request.WalletId, request.UnsignedTransaction, required, 0, signers, MultiSigState.Pending, DateTime.UtcNow);
    }

    public async Task<bool> AddMultiSigSignatureAsync(string transactionId, AddMultiSigSignatureRequest request)
    {
        _logger.LogInformation("Adding signature to multi-sig transaction {TransactionId}", transactionId);

        var tx = await _dbContext.CryptoTransactions
            .FirstOrDefaultAsync(t => t.TransactionId == transactionId && t.TransactionType == "MultiSig");
        if (tx is null || tx.Status == "Finalized" || tx.Status == "Cancelled")
        {
            await _auditTrail.LogAsync("MultiSig.Signature.Refused", new { transactionId, request.SignerId, reason = "TX_NOT_SIGNABLE" });
            return false;
        }

        var state = ReadMultiSigState(tx);
        if (state.Signers.Count > 0 && !state.Signers.Contains(request.SignerId))
        {
            await _auditTrail.LogAsync("MultiSig.Signature.Refused", new { transactionId, request.SignerId, reason = "NOT_A_SIGNER" });
            return false;
        }
        if (state.Collected.Any(c => c.SignerId == request.SignerId))
        {
            await _auditTrail.LogAsync("MultiSig.Signature.Refused", new { transactionId, request.SignerId, reason = "DUPLICATE_SIGNER" });
            return false;
        }

        state.Collected.Add((request.SignerId, request.Signature));
        tx.Status = state.Collected.Count >= state.RequiredSignatures ? "ReadyToFinalize" : "PartiallySigned";
        WriteMultiSigState(tx, state);
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("MultiSigSignatureAdded", new { transactionId, signer = request.SignerId, collected = state.Collected.Count, required = state.RequiredSignatures });
        return true;
    }

    public async Task<SignedTransaction> FinalizeMultiSigTransactionAsync(string transactionId)
    {
        _logger.LogInformation("Finalizing multi-sig transaction {TransactionId}", transactionId);

        var tx = await _dbContext.CryptoTransactions
            .FirstOrDefaultAsync(t => t.TransactionId == transactionId && t.TransactionType == "MultiSig");
        if (tx is null)
            throw new KeyNotFoundException($"MultiSig transaction '{transactionId}' not found.");
        if (tx.Status == "Finalized")
            return new SignedTransaction(transactionId, tx.Metadata ?? string.Empty, tx.TxHash ?? string.Empty, string.Empty, tx.ConfirmedAt ?? tx.CreatedAt);

        var state = ReadMultiSigState(tx);
        // Quorum gate — never finalise below the required signature count.
        if (state.Collected.Count < state.RequiredSignatures)
        {
            await _auditTrail.LogAsync("MultiSig.Finalize.Refused", new { transactionId, collected = state.Collected.Count, required = state.RequiredSignatures, reason = "QUORUM_NOT_MET" });
            throw new InvalidOperationException(
                $"Quorum not met for multi-sig transaction '{transactionId}': " +
                $"{state.Collected.Count}/{state.RequiredSignatures} signatures collected.");
        }

        var key = await GetCustodiedKeyAsync(WalletCustodyName(tx.WalletId), CancellationToken.None);
        if (key is null)
        {
            await _auditTrail.LogAsync("MultiSig.Finalize.Refused", new { transactionId, reason = "NO_CUSTODY_KEY" });
            throw new InvalidOperationException(
                $"PRODUCTION ERROR: no custodied key for wallet '{tx.WalletId}'. Refusing to finalize — " +
                "a fabricated signature would assert a release the key never approved.");
        }

        var payload = Encoding.UTF8.GetBytes(state.UnsignedTransaction);
        var (signatureHex, publicKeyHex) = ChainCrypto.SignPayload(key.Value.Algorithm, key.Value.PrivateKey, payload, tx.Network);
        var signedData = $"{state.UnsignedTransaction}.msig.{signatureHex}";
        tx.TxHash = ChainCrypto.Hex(SHA256.HashData(Encoding.UTF8.GetBytes(signedData)));
        tx.Status = "Finalized";
        tx.ConfirmedAt = DateTime.UtcNow;
        WriteMultiSigState(tx, state);
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("MultiSig.Finalized", new { transactionId, txHash = tx.TxHash, signers = state.Collected.Select(c => c.SignerId) });

        return new SignedTransaction(transactionId, signedData, signatureHex, publicKeyHex, DateTime.UtcNow);
    }

    // HD Wallet
    public async Task<HDWallet> CreateHDWalletAsync(CreateHDWalletRequest request)
    {
        _logger.LogInformation("Creating HD wallet {Name}", request.Name);

        // Real BIP32 root: random 32-byte seed (or caller-supplied mnemonic entropy),
        // custodied in Key Vault; the reported master key is the real serialised xpub.
        var seed = request.Mnemonic is { Length: > 0 } mnemonic
            ? SHA256.HashData(Encoding.UTF8.GetBytes(mnemonic + (request.Passphrase ?? string.Empty)))
            : RandomNumberGenerator.GetBytes(32);

        var walletId = Guid.NewGuid().ToString();
        var master = ChainCrypto.Bip32Master(seed);
        var masterPublicKey = master.ToXpub();

        await _keyStore.PutAsync(HdSeedCustodyName(walletId), new
        {
            seedHex = ChainCrypto.Hex(seed),
            masterXpub = masterPublicKey,
            walletId,
            chainId = request.ChainId,
            status = "active",
            createdUtc = DateTime.UtcNow
        }, new Dictionary<string, string> { ["walletId"] = walletId }, CancellationToken.None);

        var walletRecord = new CryptoWalletRecord
        {
            Id = Guid.NewGuid(),
            WalletId = walletId,
            UserId = "hd",
            WalletName = request.Name,
            WalletType = "HD",
            ChainId = request.ChainId,
            Address = masterPublicKey,
            Status = "Active",
            IsActive = true,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CryptoWallets.Add(walletRecord);
        await _dbContext.SaveChangesAsync();
        
        return new HDWallet(walletId, request.Name, request.ChainId, masterPublicKey, DateTime.UtcNow);
    }

    public async Task<DerivedAddress> DeriveAddressAsync(string walletId, string derivationPath)
    {
        _logger.LogInformation("Deriving address for wallet {WalletId} at path {Path}", walletId, derivationPath);

        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet is null)
            throw new KeyNotFoundException($"Wallet '{walletId}' not found.");

        // Fetch the wallet's custodied HD seed; an HD wallet always has one.
        using var seedDoc = await _keyStore.GetAsync(HdSeedCustodyName(walletId), CancellationToken.None);
        if (seedDoc is null || !seedDoc.RootElement.TryGetProperty("seedHex", out var seedProp) || seedProp.GetString() is not { } seedHex)
        {
            await _auditTrail.LogAsync("HD.Derive.Refused", new { walletId, derivationPath, reason = "NO_HD_SEED" });
            throw new InvalidOperationException(
                $"PRODUCTION ERROR: wallet '{walletId}' has no custodied HD seed. " +
                "Refusing to derive — an address with no derivation path behind it fabricates custody.");
        }

        var scheme = ChainCrypto.SchemeFor(wallet.ChainId);
        if (scheme == ChainCrypto.ChainScheme.Solana)
            throw new NotSupportedException("HD derivation for Solana requires SLIP-0010 (ed25519); not supported by this BIP32 path.");

        var node = ChainCrypto.Bip32DerivePath(ChainCrypto.UnHex(seedHex), derivationPath);
        var pubUncompressed = ChainCrypto.Secp256k1PublicFromPrivate(node.PrivateKey, compressed: false);
        var address = scheme switch
        {
            ChainCrypto.ChainScheme.Evm => ChainCrypto.EvmAddress(pubUncompressed),
            ChainCrypto.ChainScheme.Bitcoin => ChainCrypto.BitcoinBech32Address(node.PublicCompressed),
            ChainCrypto.ChainScheme.Tron => ChainCrypto.TronAddress(pubUncompressed),
            _ => throw new NotSupportedException($"HD derivation for chain '{wallet.ChainId}' is not supported.")
        };

        var addressId = Guid.NewGuid().ToString();
        var index = derivationPath.Split('/').LastOrDefault() is string last && int.TryParse(last.TrimEnd('\''), out var idx) ? idx : 0;

        await _keyStore.PutAsync(HdChildCustodyName(walletId, derivationPath), new
        {
            algorithm = "secp256k1",
            privateKeyHex = ChainCrypto.Hex(node.PrivateKey),
            publicKeyHex = ChainCrypto.Hex(node.PublicCompressed),
            derivationPath,
            walletId,
            address,
            status = "active",
            createdUtc = DateTime.UtcNow
        }, new Dictionary<string, string> { ["walletId"] = walletId }, CancellationToken.None);

        var depositAddress = new CryptoDepositAddressRecord
        {
            Id = Guid.NewGuid(),
            WalletId = walletId,
            Address = address,
            Network = wallet.ChainId,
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

        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet is null)
            throw new KeyNotFoundException($"Wallet '{walletId}' not found.");

        var addressId = Guid.NewGuid().ToString();
        var address = await GenerateCustodiedAddressAsync(wallet.ChainId, AddressCustodyName(addressId), walletId);

        var depositAddress = new CryptoDepositAddressRecord
        {
            Id = Guid.NewGuid(),
            WalletId = walletId,
            Address = address,
            Network = wallet.ChainId,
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

        // Fail closed: never hand back a fabricated address.
        throw new KeyNotFoundException($"Address '{addressId}' not found.");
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

        try
        {
            var scheme = ChainCrypto.SchemeFor(chainId);
            var a = (address ?? string.Empty).Trim();
            var isValid = scheme switch
            {
                // EVM: 0x + 40 hex; mixed-case must carry a valid EIP-55 checksum.
                ChainCrypto.ChainScheme.Evm => ValidateEvmAddress(a),
                // BTC: base58check (P2PKH 0x00 / P2SH 0x05) with real checksum, or bech32 prefix.
                ChainCrypto.ChainScheme.Bitcoin => ValidateBitcoinAddress(a),
                // TRX: base58check with 0x41 prefix — full checksum verification.
                ChainCrypto.ChainScheme.Tron => ChainCrypto.Base58CheckDecode(a) is { } p && p.Length == 21 && p[0] == 0x41,
                // SOL: base58-decodes to a 32-byte ed25519 public key.
                ChainCrypto.ChainScheme.Solana => SafeBase58Length(a) == 32,
                _ => false
            };
            return Task.FromResult(new AddressValidation(address, chainId, isValid, AddressType.External,
                isValid ? null : $"Address failed {chainId} format/checksum validation."));
        }
        catch (NotSupportedException ex)
        {
            return Task.FromResult(new AddressValidation(address, chainId, false, null, ex.Message));
        }
    }

    private static bool ValidateEvmAddress(string a)
    {
        if (!a.StartsWith("0x", StringComparison.OrdinalIgnoreCase) || a.Length != 42) return false;
        var hex = a[2..];
        if (hex.Any(c => !Uri.IsHexDigit(c))) return false;
        if (hex == hex.ToLowerInvariant() || hex == hex.ToUpperInvariant()) return true;
        // mixed case → EIP-55 checksum must hold
        var lower = hex.ToLowerInvariant();
        var hashHex = Convert.ToHexString(ChainCrypto.Keccak256(Encoding.ASCII.GetBytes(lower))).ToLowerInvariant();
        for (var i = 0; i < 40; i++)
            if (hex[i] is >= 'a' and <= 'f' && char.ToUpperInvariant(hex[i]) == hex[i] != (hashHex[i] < '8'))
                return false;
        return true;
    }

    private static bool ValidateBitcoinAddress(string a)
    {
        if (ChainCrypto.Base58CheckDecode(a) is { } payload && payload.Length == 21 && (payload[0] == 0x00 || payload[0] == 0x05))
            return true;
        return a.StartsWith("bc1q", StringComparison.Ordinal) && a.Length is >= 42 and <= 62;
    }

    private static int SafeBase58Length(string a)
    {
        try { return ChainCrypto.Base58Decode(a).Length; }
        catch { return -1; }
    }

    // Security — real RFC-6238 TOTP backed by a per-wallet secret held in wallet metadata.
    // Non-TOTP methods have no verification provider wired in this module: they are
    // refused at enable time rather than being "enabled" but unverifiable.
    public async Task<bool> EnableTwoFactorAsync(string walletId, TwoFactorConfig config)
    {
        _logger.LogInformation("Enabling 2FA for wallet {WalletId}", walletId);
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet is null) return false;

        if (config.Method != TwoFactorMethod.TOTP)
        {
            await _auditTrail.LogAsync("TwoFactor.Refused", new { walletId, method = config.Method, reason = "NO_PROVIDER_WIRED" });
            return false;
        }

        var secret = !string.IsNullOrWhiteSpace(config.Secret) ? config.Secret : ChainCrypto.GenerateTotpSecret();
        var metadata = MetadataMap(wallet.Metadata);
        metadata["twoFactor"] = JsonDocument.Parse(JsonSerializer.Serialize(new
        {
            method = "TOTP",
            secret,
            enabledUtc = DateTime.UtcNow
        })).RootElement;
        wallet.Metadata = SerializeMetadata(metadata);
        wallet.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("TwoFactorEnabled", new { walletId, method = config.Method });
        return true;
    }

    public async Task<bool> DisableTwoFactorAsync(string walletId, string verificationCode)
    {
        _logger.LogInformation("Disabling 2FA for wallet {WalletId}", walletId);
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet is null) return false;

        var metadata = MetadataMap(wallet.Metadata);
        if (!metadata.TryGetValue("twoFactor", out var tf)
            || !tf.TryGetProperty("secret", out var secretProp)
            || secretProp.GetString() is not { } secret)
            return false;

        // Disabling a live factor requires a live proof — never bypass the code check.
        if (!ChainCrypto.VerifyTotp(secret, verificationCode))
        {
            await _auditTrail.LogAsync("TwoFactor.Disable.Refused", new { walletId, reason = "BAD_CODE" });
            return false;
        }

        metadata.Remove("twoFactor");
        wallet.Metadata = SerializeMetadata(metadata);
        wallet.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("TwoFactorDisabled", new { walletId });
        return true;
    }

    public async Task<bool> VerifyTwoFactorAsync(string walletId, string code)
    {
        _logger.LogInformation("Verifying 2FA TOTP for wallet {WalletId}", walletId);
        var wallet = await _dbContext.CryptoWallets.FirstOrDefaultAsync(w => w.WalletId == walletId);
        if (wallet == null || !wallet.IsActive)
        {
            _logger.LogWarning("Wallet {WalletId} not found or inactive for 2FA verification", walletId);
            return false;
        }

        var metadata = MetadataMap(wallet.Metadata);
        if (!metadata.TryGetValue("twoFactor", out var tf)
            || !tf.TryGetProperty("secret", out var secretProp)
            || secretProp.GetString() is not { } secret)
            return false;

        var isValid = ChainCrypto.VerifyTotp(secret, code);
        await _auditTrail.LogAsync("TwoFactor.Verified", new { walletId, valid = isValid });
        return isValid;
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

}
