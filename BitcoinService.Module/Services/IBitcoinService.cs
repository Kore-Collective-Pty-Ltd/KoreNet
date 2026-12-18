using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace BitcoinService.Module.Services;

public interface IBitcoinService
{
    Task<WalletInfo> CreateWalletAsync(string walletName, string walletType);
    Task<WalletInfo> GetWalletAsync(string walletId);
    Task<WalletBalance> GetBalanceAsync(string walletId);
    Task<string> GetNewAddressAsync(string walletId, string addressType);
    Task<IEnumerable<BitcoinAddress>> ListAddressesAsync(string walletId);
    Task<TransactionResult> SendToAddressAsync(SendRequest request);
    Task<TransactionResult> SendManyAsync(string walletId, Dictionary<string, decimal> recipients);
    Task<BitcoinTransaction> GetTransactionAsync(string txId);
    Task<IEnumerable<BitcoinTransaction>> ListTransactionsAsync(string walletId, int count, int skip);
    Task<IEnumerable<Utxo>> ListUnspentAsync(string walletId, int minConfirmations);
    Task<FeeEstimate> EstimateFeeAsync(int targetBlocks);
    Task<string> SignMessageAsync(string walletId, string address, string message);
    Task<bool> VerifyMessageAsync(string address, string signature, string message);
    Task<BlockInfo> GetBlockInfoAsync(string blockHash);
    Task<NetworkInfo> GetNetworkInfoAsync();
    Task<BitcoinServiceHealth> GetHealthAsync();
}

public record WalletInfo(
    string Id,
    string Name,
    string WalletType,
    DateTime CreatedAt,
    bool IsEncrypted);

public record WalletBalance(
    string WalletId,
    decimal? Confirmed,
    decimal? Unconfirmed,
    decimal? Immature,
    decimal? Total);

public record BitcoinAddress(
    string Address,
    string AddressType,
    string Label,
    DateTime CreatedAt,
    bool IsUsed);

public record SendRequest(
    string WalletId,
    string ToAddress,
    decimal Amount,
    decimal? FeeRate,
    string? Comment,
    bool SubtractFeeFromAmount);

// Fee is nullable: the broadcast RPCs return only a txid, so the settled fee is unknown
// at that point and must be reported as null rather than estimated.
public record TransactionResult(
    bool Success,
    string TxId,
    string Message,
    decimal? Fee,
    DateTime CreatedAt);

public record BitcoinTransaction(
    string TxId,
    string WalletId,
    decimal Amount,
    decimal? Fee,
    int Confirmations,
    string Category,
    DateTime Time,
    string Address,
    string BlockHash);

public record Utxo(
    string TxId,
    int Vout,
    string Address,
    decimal Amount,
    int Confirmations,
    bool Spendable);

// Null FeeRate/EstimatedFee means Bitcoin Core had insufficient data for the target; it is
// never replaced with a default rate.
public record FeeEstimate(
    int TargetBlocks,
    decimal? FeeRate,
    decimal? EstimatedFee,
    string FeeUnit);

public record BlockInfo(
    string Hash,
    int Height,
    int Confirmations,
    DateTime Time,
    int TxCount,
    long Size,
    string PreviousBlockHash);

// Every field below is populated only from a Bitcoin Core RPC response. Null means the node
// did not supply it (or was unreachable) - it does not mean zero.
public record NetworkInfo(
    string? Network,
    int? Version,
    string? SubVersion,
    int? ProtocolVersion,
    int? Connections,
    bool? NetworkActive,
    decimal? RelayFee);

// IsHealthy means "the Bitcoin node answered", not "the platform is healthy".
public record BitcoinServiceHealth(
    bool IsHealthy,
    string? Network,
    int? BlockHeight,
    int? Connections,
    bool? IsSynced,
    decimal? TotalBalance);
