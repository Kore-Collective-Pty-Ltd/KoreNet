namespace KoreNet.API.Models
{
    public class CryptoWithdrawalRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string Cryptocurrency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string? Network { get; set; }
        public string? Priority { get; set; }
        public string? IdempotencyKey { get; set; }
        public string? Operator { get; set; }
        public string? Memo { get; set; }
        public bool BypassBitcoinCore { get; set; }
        public bool UseHotWallet { get; set; }
        public bool SuperadminOverride { get; set; }
        public bool MfaVerified { get; set; }
        public bool ZeroTrustBypass { get; set; }
        public string? SignedBy { get; set; }

        /// <summary>Maker-checker approval authorising this exact withdrawal — required by the gate.</summary>
        public string? ApprovalRequestId { get; set; }
    }
}
