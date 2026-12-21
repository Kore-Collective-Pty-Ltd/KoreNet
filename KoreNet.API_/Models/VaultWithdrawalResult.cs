using System;

namespace KoreNet.API.Models
{
    public class VaultWithdrawalResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string PdfPath { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }
}
