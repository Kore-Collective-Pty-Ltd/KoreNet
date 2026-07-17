using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.API.Data
{
    [Table("EscrowSettlements")]
    public class EscrowSettlementEntity
    {
        [Key]
        public string EscrowId { get; set; } = string.Empty;
        
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        
        public string BeneficiaryAccountName { get; set; } = string.Empty;
        public string BeneficiaryAccountNumber { get; set; } = string.Empty;
        public string BeneficiaryBankName { get; set; } = string.Empty;
        public string BeneficiaryRoutingNumber { get; set; } = string.Empty;
        
        public string EscrowContractHash { get; set; } = string.Empty;
        public string TreasuryHoldId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string BankInstructionReference { get; set; } = string.Empty;
        public string ClientPortalRef { get; set; } = string.Empty;
        
        public string FinalStatus { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        
        public bool VaultDebitSucceeded { get; set; }
        public bool SwiftDispatchSucceeded { get; set; }
        public bool BankCreditConfirmed { get; set; }
        
        public string TreasurySignerName { get; set; } = string.Empty;
        public string TreasurySignature { get; set; } = string.Empty;
        public DateTime? TreasurySignedAt { get; set; }
        
        public string LegalSignerName { get; set; } = string.Empty;
        public string LegalSignature { get; set; } = string.Empty;
        public DateTime? LegalSignedAt { get; set; }
        
        public string ComprehensivePdfPath { get; set; } = string.Empty;
        
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
    }
}
