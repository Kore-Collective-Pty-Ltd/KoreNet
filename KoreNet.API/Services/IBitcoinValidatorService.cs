using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IBitcoinValidatorService
    {
        Task<bool> ValidateTransactionAsync(string transactionId);
        Task<decimal> GetBalanceAsync(string address);
        Task<string> CreateTransactionAsync(string fromAddress, string toAddress, decimal amount);
        Task<bool> BroadcastTransactionAsync(string signedTransaction);
        
        Task<BitcoinTransactionResult> CreateBitcoinTransactionAsync(string toAddress, double amountBTC, string currency);
        Task<BitcoinTransactionStatusResult> GetTransactionStatusAsync(string txId);
        Task<bool> IsValidatorRunningAsync();
        Task<BitcoinFeeEstimateResult> EstimateDynamicFeeAsync(string priority);
        Task<BitcoinUtxoConsolidationResult> ConsolidateUtxosAsync(int minUtxoCount);
        Task<BitcoinAddressValidationResult> ValidateBitcoinAddressAsync(string address);
        Task<BitcoinWalletBalanceResult> GetWalletBalanceAsync();
        Task<BitcoinMempoolInfoResult> GetMempoolInfoAsync();
        Task<BitcoinTransactionResult> CreateBitcoinTransactionWithCustomFeeAsync(string toAddress, double amountBTC, string currency, int feeRate);
    }

    public class BitcoinTransactionResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class BitcoinTransactionStatusResult
    {
        public string Status { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public double Amount { get; set; }
        public double Fee { get; set; }
    }

    public class BitcoinFeeEstimateResult
    {
        public bool Success { get; set; }
        public string Priority { get; set; } = string.Empty;
        public double RecommendedFeeRate { get; set; }
        public string EstimatedConfirmationTime { get; set; } = string.Empty;
        public System.DateTime Timestamp { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class BitcoinUtxoConsolidationResult
    {
        public bool Success { get; set; }
        public int ConsolidatedUtxoCount { get; set; }
        public double TotalAmountConsolidated { get; set; }
        public string ConsolidationTxHash { get; set; } = string.Empty;
        public double EstimatedFeeSaved { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class BitcoinAddressValidationResult
    {
        public string Address { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public string AddressType { get; set; } = string.Empty;
        public bool Success { get; set; }
    }

    public class BitcoinWalletBalanceResult
    {
        public bool Success { get; set; }
        public double ConfirmedBalance { get; set; }
        public double UnconfirmedBalance { get; set; }
        public double TotalBalance { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class BitcoinMempoolInfoResult
    {
        public bool Success { get; set; }
        public int TransactionCount { get; set; }
        public long MempoolSizeBytes { get; set; }
        public double MinimumFeeRate { get; set; }
        public string Error { get; set; } = string.Empty;
    }
}
