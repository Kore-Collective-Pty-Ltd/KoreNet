namespace CryptoHostService.Module.Services;

public interface ICryptoHostServiceService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Wallet Management
    Task<Wallet> CreateWalletAsync(CreateWalletRequest request);
    Task<Wallet> GetWalletAsync(string walletId);
    Task<IEnumerable<Wallet>> ListWalletsAsync(WalletQuery query);
    Task<bool> UpdateWalletAsync(string walletId, WalletUpdate update);
    Task<bool> DeleteWalletAsync(string walletId);
    Task<WalletAssetBalance> GetWalletBalanceAsync(string walletId);
    Task<IEnumerable<WalletAssetBalance>> GetAllBalancesAsync(string walletId);
    
    // Key Management
    Task<KeyPair> GenerateKeyPairAsync(GenerateKeyRequest request);
    Task<PublicKeyInfo> GetPublicKeyAsync(string keyId);
    Task<IEnumerable<PublicKeyInfo>> ListKeysAsync(KeyQuery query);
    Task<bool> RevokeKeyAsync(string keyId, string reason);
    Task<bool> RotateKeyAsync(string keyId);
    Task<KeyBackup> BackupKeyAsync(string keyId, string encryptionPassword);
    Task<bool> RestoreKeyAsync(KeyRestoreRequest request);
    
    // Transaction Signing
    Task<SignedTransaction> SignTransactionAsync(SignTransactionRequest request);
    Task<bool> VerifySignatureAsync(VerifySignatureRequest request);
    Task<IEnumerable<SignatureRecord>> GetSignatureHistoryAsync(SignatureQuery query);
    
    // Multi-Signature
    Task<MultiSigWallet> CreateMultiSigWalletAsync(CreateMultiSigRequest request);
    Task<MultiSigWallet> GetMultiSigWalletAsync(string walletId);
    Task<MultiSigTransaction> InitiateMultiSigTransactionAsync(InitiateMultiSigTxRequest request);
    Task<bool> AddMultiSigSignatureAsync(string transactionId, AddMultiSigSignatureRequest request);
    Task<SignedTransaction> FinalizeMultiSigTransactionAsync(string transactionId);
    
    // HD Wallet
    Task<HDWallet> CreateHDWalletAsync(CreateHDWalletRequest request);
    Task<DerivedAddress> DeriveAddressAsync(string walletId, string derivationPath);
    Task<IEnumerable<DerivedAddress>> GetDerivedAddressesAsync(string walletId);
    Task<bool> SetDefaultAddressAsync(string walletId, string addressId);
    
    // Address Management
    Task<Address> GenerateAddressAsync(string walletId, AddressType type);
    Task<Address> GetAddressAsync(string addressId);
    Task<IEnumerable<Address>> GetWalletAddressesAsync(string walletId);
    Task<bool> LabelAddressAsync(string addressId, string label);
    Task<AddressValidation> ValidateAddressAsync(string address, string chainId);
    
    // Security
    Task<bool> EnableTwoFactorAsync(string walletId, TwoFactorConfig config);
    Task<bool> DisableTwoFactorAsync(string walletId, string verificationCode);
    Task<bool> VerifyTwoFactorAsync(string walletId, string code);
    Task<IEnumerable<SecurityEvent>> GetSecurityEventsAsync(string walletId, SecurityEventQuery query);
    Task<bool> SetSpendingLimitAsync(string walletId, SpendingLimit limit);
    Task<SpendingLimit> GetSpendingLimitAsync(string walletId);
}

// Wallet Types
public record CreateWalletRequest(string Name, string ChainId, WalletType Type, Dictionary<string, object>? Metadata = null);
public record Wallet(string WalletId, string Name, string ChainId, WalletType Type, string PrimaryAddress, DateTime CreatedAt, bool IsActive, Dictionary<string, object>? Metadata);
public record WalletQuery(string? ChainId = null, WalletType? Type = null, bool? IsActive = null, int Limit = 100);
public record WalletUpdate(string? Name = null, Dictionary<string, object>? Metadata = null);
public record WalletAssetBalance(string WalletId, string Asset, decimal Balance, decimal PendingBalance, decimal LockedBalance, DateTime LastUpdated);
public enum WalletType { Standard, MultiSig, HD, Hardware, Custodial }

// Key Types
public record GenerateKeyRequest(string WalletId, KeyAlgorithm Algorithm, string Purpose, DateTime? ExpiresAt = null);
public record KeyPair(string KeyId, string WalletId, string PublicKey, KeyAlgorithm Algorithm, string Purpose, DateTime CreatedAt, DateTime? ExpiresAt);
public record PublicKeyInfo(string KeyId, string WalletId, string PublicKey, KeyAlgorithm Algorithm, string Purpose, DateTime CreatedAt, DateTime? ExpiresAt, bool IsActive);
public record KeyQuery(string? WalletId = null, KeyAlgorithm? Algorithm = null, bool? IsActive = null, int Limit = 100);
public record KeyBackup(string KeyId, string EncryptedData, string Algorithm, DateTime BackedUpAt);
public record KeyRestoreRequest(string WalletId, string EncryptedData, string DecryptionPassword);
public enum KeyAlgorithm { ECDSA_secp256k1, ECDSA_secp256r1, Ed25519, RSA }

// Transaction Types
public record SignTransactionRequest(string WalletId, string KeyId, string UnsignedTransaction, string ChainId);
public record SignedTransaction(string TransactionId, string SignedData, string Signature, string PublicKey, DateTime SignedAt);
public record VerifySignatureRequest(string Data, string Signature, string PublicKey, KeyAlgorithm Algorithm);
public record SignatureRecord(string SignatureId, string WalletId, string KeyId, string TransactionHash, DateTime SignedAt);
public record SignatureQuery(string? WalletId = null, string? KeyId = null, DateTime? From = null, DateTime? To = null, int Limit = 100);

// Multi-Sig Types
public record CreateMultiSigRequest(string Name, string ChainId, int RequiredSignatures, IEnumerable<string> Signers);
public record MultiSigWallet(string WalletId, string Name, string ChainId, string Address, int RequiredSignatures, IEnumerable<string> Signers, DateTime CreatedAt);
public record InitiateMultiSigTxRequest(string WalletId, string UnsignedTransaction, string InitiatorId);
public record MultiSigTransaction(string TransactionId, string WalletId, string UnsignedTransaction, int RequiredSignatures, int CurrentSignatures, IEnumerable<string> Signers, MultiSigState State, DateTime CreatedAt);
public record AddMultiSigSignatureRequest(string SignerId, string Signature);
public enum MultiSigState { Pending, PartiallySignedReady, Finalized, Expired, Cancelled }

// HD Wallet Types
public record CreateHDWalletRequest(string Name, string ChainId, string? Mnemonic = null, string? Passphrase = null);
public record HDWallet(string WalletId, string Name, string ChainId, string MasterPublicKey, DateTime CreatedAt);
public record DerivedAddress(string AddressId, string WalletId, string Address, string DerivationPath, int Index, DateTime DerivedAt);

// Address Types
public record Address(string AddressId, string WalletId, string AddressValue, AddressType Type, string? Label, DateTime CreatedAt, bool IsDefault);
public record AddressValidation(string Address, string ChainId, bool IsValid, AddressType? Type, string? ErrorMessage);
public enum AddressType { External, Internal, Change, Contract }

// Security Types
public record TwoFactorConfig(TwoFactorMethod Method, string? Secret = null);
public record SecurityEvent(string EventId, string WalletId, string EventType, string Description, DateTime Timestamp, string? IPAddress);
public record SecurityEventQuery(string? EventType = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record SpendingLimit(string WalletId, decimal DailyLimit, decimal TransactionLimit, string Currency, bool IsEnabled);
public enum TwoFactorMethod { TOTP, SMS, Email, Hardware }

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveWallets, int TotalKeys);
