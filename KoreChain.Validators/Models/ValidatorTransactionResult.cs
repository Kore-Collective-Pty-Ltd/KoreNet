using System;

namespace KoreChain.Validators.Services
{
    public class ValidatorTransactionResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockNumber { get; set; } = string.Empty;
        public string GasUsed { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }
}
