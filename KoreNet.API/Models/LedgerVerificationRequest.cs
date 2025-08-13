namespace KoreNet.API.Models
{
    public class LedgerVerificationRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public double Amount { get; set; }
    }

    public class SasfinVaultCreationRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public double InitialBalance { get; set; }
        public string VaultType { get; set; } = string.Empty;
    }
}
