using System.Collections.Generic;

namespace Common.Fabric.Payments
{
    public class WiseBeneficiaryRequest
    {
        public string AccountHolder { get; set; } = "";
        public string Iban { get; set; } = "";
        public string SwiftBic { get; set; } = "";
        public string AccountNumber { get; set; } = "";
        public string SortCode { get; set; } = "";
        public string BankName { get; set; } = "";
        public string BankAddress { get; set; } = "";
        public string Currency { get; set; } = "GBP";
        public decimal Amount { get; set; }
        public string Reference { get; set; } = "";
        public bool FlashSettle { get; set; }
        public bool Anchoring { get; set; }
        public string SourceBridge { get; set; } = "vale";
        public string PayoutRoute { get; set; } = "boc->wise-gbp";
        public List<string> Signers { get; set; } = new();
        public bool ApprovedExecution { get; set; }
        public bool DryRun { get; set; }
    }
}
