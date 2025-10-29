namespace KoreNet.API.Models
{
    public class BeneficiaryDetails
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountHolderName { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public BeneficiaryContact Contact { get; set; } = new();
    }

    public class BeneficiaryContact
    {
        public string Name { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
    }
}
