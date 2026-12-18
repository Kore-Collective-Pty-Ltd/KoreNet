using System.ComponentModel.DataAnnotations;

namespace Sentinel.Core.Models
{
    public class Card
    {
        public string CardId { get; set; } = string.Empty;
        public string CardNumber { get; set; } = string.Empty;
        public string CardHolderName { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty; // capitec, wise, morrison, tyme
        public string CardProvider { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty; // MM/YY
        public string Status { get; set; } = "inactive"; // inactive, active, paired, suspended, expired
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ActivatedAt { get; set; }
        public List<CardBalance> Balances { get; set; } = new();
        public string PairedVaultId { get; set; } = string.Empty;
        public string PairedAccountNumber { get; set; } = string.Empty;
        public decimal DailySpendLimit { get; set; } = 50000m;
        public decimal MonthlySpendLimit { get; set; } = 500000m;
        public decimal CurrentDailySpend { get; set; }
        public decimal CurrentMonthlySpend { get; set; }
    }

    public class CardBalance
    {
        public string Currency { get; set; } = "USD";
        public decimal Balance { get; set; }
        public decimal AvailableBalance { get; set; }
        public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    }

    public class CardPairingRequest
    {
        [Required]
        public string CardNumber { get; set; } = string.Empty;
        
        [Required]
        public string CardHolderName { get; set; } = string.Empty;
        
        [Required]
        public string CVV { get; set; } = string.Empty;
        
        [Required]
        public string ExpiryDate { get; set; } = string.Empty;
        
        [Required]
        public string CardType { get; set; } = string.Empty;
        
        [Required]
        public string VaultId { get; set; } = string.Empty;
        
        public string AccountNumber { get; set; } = string.Empty;
        
        public decimal DailySpendLimit { get; set; } = 50000m;
        
        public decimal MonthlySpendLimit { get; set; } = 500000m;
    }

    public class CardLoadRequest
    {
        [Required]
        public string CardId { get; set; } = string.Empty;
        
        [Required]
        [Range(0.01, double.MaxValue)]
        public decimal Amount { get; set; }
        
        [Required]
        public string Currency { get; set; } = "USD";
        
        [Required]
        public string FundingVaultId { get; set; } = string.Empty;
        
        public string Reference { get; set; } = string.Empty;
    }

    public class CardTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string CardId { get; set; } = string.Empty;
        public string CardNumber { get; set; } = string.Empty;
        public string MerchantName { get; set; } = string.Empty;
        public string MerchantCategory { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string TransactionType { get; set; } = string.Empty; // purchase, withdrawal, refund, load
        public DateTime TransactionDate { get; set; } = DateTime.UtcNow;
        public string Status { get; set; } = "completed"; // pending, completed, declined, reversed
        public string AuthorizationCode { get; set; } = string.Empty;
        public string Location { get; set; } = string.Empty;
    }
}
