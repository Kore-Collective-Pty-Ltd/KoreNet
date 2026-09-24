using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class BitcoinTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public decimal FeeRate { get; set; }
    public string? WalletPassphrase { get; set; }
    public string? Memo { get; set; }
    public string? WalletId { get; set; }
    public string? SignedTransaction { get; set; }
    public List<string>? Signatures { get; set; }
    public List<string>? PublicKeys { get; set; }
    public string? SourceVaultId { get; set; }
}

public class EthereumTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public long GasLimit { get; set; } = 21000;
    public decimal GasPrice { get; set; }
    public string? SignedTransaction { get; set; }
    public string? SourceVaultId { get; set; }
    public string? Memo { get; set; }
}

public class BNBTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public long GasLimit { get; set; } = 21000;
    public string? SignedTransaction { get; set; }
    public string? SourceVaultId { get; set; }
    public string? Memo { get; set; }
}

public class SolanaTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public string? SignedTransaction { get; set; }
    public string? SourceVaultId { get; set; }
    public string? Memo { get; set; }
}

public class XRPTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public string? DestinationTag { get; set; }
    public string? SignedTransaction { get; set; }
    public string? SourceVaultId { get; set; }
    public string? Memo { get; set; }
    public string? Secret { get; set; }
}

public class CardanoTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public string? SignedTransaction { get; set; }
    public string? SourceVaultId { get; set; }
    public string? Memo { get; set; }
}

public class PolkadotTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public string? SignedTransaction { get; set; }
    public string? SourceVaultId { get; set; }
    public string? Memo { get; set; }
}

public class PolygonTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public long GasLimit { get; set; } = 21000;
    public string? SignedTransaction { get; set; }
    public string? SourceVaultId { get; set; }
    public string? Memo { get; set; }
}

public class StablecoinTransferRequest
{
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public string Network { get; set; } = "Ethereum";
    public string? SourceVaultId { get; set; }
    public string? Memo { get; set; }
    public string? ContractAddress { get; set; }
    public string? SignedTransaction { get; set; }
}

public class CBDCTransferRequest
{
    public decimal Amount { get; set; }
    public string CBDCType { get; set; } = string.Empty;
    public string FromAccount { get; set; } = string.Empty;
    public string ToAccount { get; set; } = string.Empty;
    public string? Memo { get; set; }
    public string? Reference { get; set; }
}

public class BlockchainTransferResult
{
    public bool Success { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
    public string Blockchain { get; set; } = string.Empty;
    public string Network { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Asset { get; set; } = string.Empty;
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public long GasUsed { get; set; }
    public decimal GasPrice { get; set; }
    public int Confirmations { get; set; }
    public int RequiredConfirmations { get; set; }
    public DateTime ProcessedTimestamp { get; set; }
    public DateTime EstimatedConfirmation { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Provider { get; set; } = string.Empty;
    public string? DestinationTag { get; set; }
}

public class StablecoinTransferResult
{
    public bool Success { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
    public string Stablecoin { get; set; } = string.Empty;
    public string Network { get; set; } = string.Empty;
    public string TokenSymbol { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public DateTime ProcessedTimestamp { get; set; }
    public DateTime EstimatedConfirmation { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Provider { get; set; } = string.Empty;
}

public class CBDCTransferResult
{
    public bool Success { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
    public string CBDCType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string FromAccount { get; set; } = string.Empty;
    public string ToAccount { get; set; } = string.Empty;
    public string CentralBank { get; set; } = string.Empty;
    public DateTime ProcessedTimestamp { get; set; }
    public DateTime EstimatedSettlement { get; set; }
    public bool InstantSettlement { get; set; }
    public string TransferId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}
