namespace BitcoinService.Module.Services;

public interface IBitcoinServiceService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Wallet Operations
    Task<CreateWalletResult> CreateWalletAsync(CreateWalletRequest request);
    Task<WalletInfo> GetWalletAsync(string walletId);
    Task<WalletBalance> GetBalanceAsync(string walletId);
    Task<IEnumerable<WalletInfo>> ListWalletsAsync(string? userId = null);
    
    // Address Operations
    Task<AddressResult> GenerateAddressAsync(string walletId, string label = "");
    Task<AddressInfo> GetAddressInfoAsync(string address);
    Task<bool> ValidateAddressAsync(string address);
    Task<IEnumerable<AddressInfo>> ListAddressesAsync(string walletId);
    
    // Transaction Operations
    Task<TransactionResult> SendTransactionAsync(SendTransactionRequest request);
    Task<TransactionInfo> GetTransactionAsync(string txId);
    Task<IEnumerable<TransactionInfo>> ListTransactionsAsync(string walletId, int limit = 50, int offset = 0);
    Task<TransactionFee> EstimateFeeAsync(EstimateFeeRequest request);
    Task<string> SignTransactionAsync(SignTransactionRequest request);
    Task<BroadcastResult> BroadcastTransactionAsync(string signedTx);
    
    // UTXO Operations
    Task<IEnumerable<UTXO>> GetUTXOsAsync(string walletId);
    Task<UTXO> GetUTXOAsync(string txId, int vout);
    
    // Block Operations
    Task<BlockInfo> GetBlockAsync(string blockHash);
    Task<BlockInfo> GetBlockByHeightAsync(long height);
    Task<long> GetBlockCountAsync();
    Task<string> GetBestBlockHashAsync();
    
    // Network Operations
    Task<NetworkInfo> GetNetworkInfoAsync();
    Task<MempoolInfo> GetMempoolInfoAsync();
    Task<decimal> GetDifficultyAsync();
    
    // Multi-Signature Operations
    Task<MultiSigAddress> CreateMultiSigAddressAsync(CreateMultiSigRequest request);
    Task<string> SignMultiSigTransactionAsync(SignMultiSigRequest request);
    
    // Lightning Network
    Task<LightningInvoice> CreateLightningInvoiceAsync(CreateLightningInvoiceRequest request);
    Task<LightningPaymentResult> PayLightningInvoiceAsync(string invoice);
    Task<LightningChannelInfo> GetLightningChannelAsync(string channelId);
}

// Request/Response Records
public record CreateWalletRequest(string UserId, string Name, string WalletType = "HD", string? Passphrase = null);
public record CreateWalletResult(bool Success, string WalletId, string? Mnemonic, string? ErrorMessage);
public record WalletInfo(string WalletId, string UserId, string Name, string WalletType, DateTime CreatedAt, bool IsActive);
public record WalletBalance(string WalletId, decimal Confirmed, decimal Unconfirmed, decimal Total, int UtxoCount);

public record AddressResult(bool Success, string Address, string? DerivationPath, string? ErrorMessage);
public record AddressInfo(string Address, string WalletId, string Label, string ScriptType, decimal Balance, int TxCount, DateTime CreatedAt);

public record SendTransactionRequest(string FromWalletId, string ToAddress, decimal Amount, decimal? FeeRate = null, string? Memo = null, bool ReplaceByFee = false);
public record TransactionResult(bool Success, string? TxId, string? RawTx, decimal? Fee, string? ErrorMessage);
public record TransactionInfo(string TxId, string WalletId, string Type, decimal Amount, decimal Fee, int Confirmations, DateTime Timestamp, string Status, IEnumerable<TxInput> Inputs, IEnumerable<TxOutput> Outputs);
public record TxInput(string TxId, int Vout, string Address, decimal Amount);
public record TxOutput(string Address, decimal Amount, int Index);
public record TransactionFee(decimal EstimatedFee, decimal FeeRate, int EstimatedSize, string Priority);
public record EstimateFeeRequest(string FromWalletId, string ToAddress, decimal Amount, string Priority = "medium");
public record SignTransactionRequest(string WalletId, string UnsignedTx, string? Passphrase = null);
public record BroadcastResult(bool Success, string? TxId, string? ErrorMessage);

public record UTXO(string TxId, int Vout, string Address, decimal Amount, int Confirmations, string ScriptPubKey, bool IsSpendable);

public record BlockInfo(string Hash, long Height, DateTime Timestamp, int TxCount, decimal Size, string PreviousHash, string NextHash, string MerkleRoot, long Nonce, decimal Difficulty);

public record NetworkInfo(string Network, string Version, long Connections, bool TestNet, decimal RelayFee, string BestBlockHash, long Blocks);
public record MempoolInfo(int Size, long Bytes, decimal MinFee, decimal MaxFee);

public record CreateMultiSigRequest(int RequiredSignatures, IEnumerable<string> PublicKeys, string? Label = null);
public record MultiSigAddress(string Address, string RedeemScript, int RequiredSignatures, IEnumerable<string> PublicKeys);
public record SignMultiSigRequest(string UnsignedTx, string PrivateKey, string RedeemScript);

public record CreateLightningInvoiceRequest(decimal Amount, string Description, int ExpirySeconds = 3600);
public record LightningInvoice(string PaymentRequest, string PaymentHash, decimal Amount, DateTime ExpiresAt);
public record LightningPaymentResult(bool Success, string? PaymentHash, string? Preimage, decimal? Fee, string? ErrorMessage);
public record LightningChannelInfo(string ChannelId, string RemoteNodeId, decimal LocalBalance, decimal RemoteBalance, bool IsActive);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, string Network, long BlockHeight, int Connections);
