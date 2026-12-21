using System.ComponentModel.DataAnnotations;

namespace Sentinel.Core.Models
{
    public class CryptoWallet
    {
        public string WalletId { get; set; } = string.Empty;
        public string WalletAddress { get; set; } = string.Empty;
        public string WalletType { get; set; } = string.Empty; // hot, cold, custody
        public string Blockchain { get; set; } = string.Empty; // bitcoin, ethereum, binance, solana
        public string Currency { get; set; } = string.Empty; // BTC, ETH, USDT, USDC, BNB, SOL
        public decimal Balance { get; set; }
        public decimal UsdValue { get; set; }
        public string Status { get; set; } = "active"; // active, locked, archived
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string OwnerId { get; set; } = string.Empty;
        public string CustodyProvider { get; set; } = "KoreVault";
        public bool IsMultiSig { get; set; }
        public int RequiredSignatures { get; set; } = 1;
        public List<string> Signers { get; set; } = new();
    }

    public class CryptoTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string TxHash { get; set; } = string.Empty;
        public string FromWalletId { get; set; } = string.Empty;
        public string FromAddress { get; set; } = string.Empty;
        public string ToWalletId { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Blockchain { get; set; } = string.Empty;
        public decimal Fee { get; set; }
        public string Status { get; set; } = "pending"; // pending, confirmed, failed
        public int Confirmations { get; set; }
        public int RequiredConfirmations { get; set; } = 6;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ConfirmedAt { get; set; }
        public string TransactionType { get; set; } = string.Empty; // send, receive, swap, stake
    }

    public class CryptoTransferRequest
    {
        [Required]
        public string FromWalletId { get; set; } = string.Empty;
        
        [Required]
        public string ToAddress { get; set; } = string.Empty;
        
        [Required]
        [Range(0.00000001, double.MaxValue)]
        public decimal Amount { get; set; }
        
        [Required]
        public string Currency { get; set; } = string.Empty;
        
        public decimal? Fee { get; set; }
        
        public string Priority { get; set; } = "medium"; // low, medium, high
        
        public List<string> Signers { get; set; } = new();
    }

    public class CryptoSwapRequest
    {
        [Required]
        public string WalletId { get; set; } = string.Empty;
        
        [Required]
        public string FromCurrency { get; set; } = string.Empty;
        
        [Required]
        public string ToCurrency { get; set; } = string.Empty;
        
        [Required]
        [Range(0.00000001, double.MaxValue)]
        public decimal Amount { get; set; }
        
        public decimal? SlippageTolerance { get; set; } = 0.5m;
        
        public string Exchange { get; set; } = "auto"; // auto, binance, uniswap, pancakeswap
    }

    public class CryptoPrice
    {
        public string Currency { get; set; } = string.Empty;
        public string Symbol { get; set; } = string.Empty;
        public decimal UsdPrice { get; set; }
        public decimal Change24h { get; set; }
        public decimal Volume24h { get; set; }
        public decimal MarketCap { get; set; }
        public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    }

    public class VaultSearchFilter
    {
        public string? VaultType { get; set; } // sovereign, institutional, personal, corporate
        public string? Region { get; set; } // africa, europe, asia, americas, middle_east
        public string? UseCase { get; set; } // trading, settlement, custody, liquidity, savings
        public string? Country { get; set; }
        public string? City { get; set; }
        public string? Currency { get; set; }
        public decimal? MinBalance { get; set; }
        public decimal? MaxBalance { get; set; }
        public string? Status { get; set; } // active, inactive, locked
        public bool? IsMultiSig { get; set; }
    }

    public class VaultSearchResult
    {
        public string VaultId { get; set; } = string.Empty;
        public string VaultName { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string City { get; set; } = string.Empty;
        public string UseCase { get; set; } = string.Empty;
        public List<string> SupportedCurrencies { get; set; } = new();
        public decimal TotalBalanceUsd { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string Owner { get; set; } = string.Empty;
        public bool IsMultiSig { get; set; }
        public List<string> Tags { get; set; } = new();
    }
}
