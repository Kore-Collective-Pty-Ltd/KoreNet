using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class NostroValidateRequest
    {
        public string VaultId { get; set; }
        public string BankName { get; set; }
        public string SwiftCode { get; set; }
        public string AccountNumber { get; set; }
        public string Currency { get; set; }
        public string Jurisdiction { get; set; }
        public double MinimumBalance { get; set; }
        public double MaximumBalance { get; set; }
    }

    public class NostroValidateResponse
    {
        public bool IsValid { get; set; }
        public bool IsCompliant { get; set; }
        public List<string> ValidationIssues { get; set; }
        public List<string> ComplianceIssues { get; set; }
        public string NostroAccountId { get; set; }
        public string Message { get; set; }
    }

    public class NostroAssignRequest
    {
        public string VaultId { get; set; }
        public string BankName { get; set; }
        public string SwiftCode { get; set; }
        public string AccountNumber { get; set; }
        public string Currency { get; set; }
        public string Jurisdiction { get; set; }
        public double InitialBalance { get; set; }
        public double MinimumBalance { get; set; }
        public double MaximumBalance { get; set; }
        public List<string> AuthorizedSigners { get; set; }
        public string IntermediaryBank { get; set; }
        public string IntermediarySwift { get; set; }
        public bool EnableAutoReconciliation { get; set; }
        public bool EnableRealTimeSettlement { get; set; }
    }

    public class NostroAssignResponse
    {
        public bool Success { get; set; }
        public string NostroAccountId { get; set; }
        public string VaultId { get; set; }
        public string BankName { get; set; }
        public string SwiftCode { get; set; }
        public string AccountNumber { get; set; }
        public string Currency { get; set; }
        public double InitialBalance { get; set; }
        public string Status { get; set; }
        public string Message { get; set; }
        public DateTime AssignedAt { get; set; }
    }

    public class NostroStatusResponse
    {
        public bool Success { get; set; }
        public string NostroAccountId { get; set; }
        public string VaultId { get; set; }
        public string BankName { get; set; }
        public string SwiftCode { get; set; }
        public string AccountNumber { get; set; }
        public string Currency { get; set; }
        public double CurrentBalance { get; set; }
        public double MinimumBalance { get; set; }
        public double MaximumBalance { get; set; }
        public string Status { get; set; }
        public bool IsActive { get; set; }
        public bool IsReconciled { get; set; }
        public DateTime LastReconciliationDate { get; set; }
        public DateTime LastTransactionDate { get; set; }
        public int PendingTransactions { get; set; }
        public double PendingAmount { get; set; }
        public List<string> AuthorizedSigners { get; set; }
        public string Message { get; set; }
    }

    public class NostroFundingDepositsRequest
    {
        public string SourceVaultId { get; set; }
        public string TargetNostroAccountId { get; set; }
        public double Amount { get; set; }
        public string Currency { get; set; }
        public string PaymentReference { get; set; }
        public string PaymentPurpose { get; set; }
        public bool GenerateSwiftMT103 { get; set; }
        public bool GeneratePACS008 { get; set; }
        public bool EnableT0Settlement { get; set; }
        public List<string> Signers { get; set; }
    }

    public class NostroFundingDepositsResponse
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; }
        public string PaymentId { get; set; }
        public string UETR { get; set; }
        public string SourceVaultId { get; set; }
        public string TargetNostroAccountId { get; set; }
        public double Amount { get; set; }
        public string Currency { get; set; }
        public string Status { get; set; }
        public string SwiftMT103 { get; set; }
        public string PACS008Message { get; set; }
        public string ComprehensivePdfPath { get; set; }
        public DateTime ExecutedAt { get; set; }
        public DateTime SettlementDate { get; set; }
        public string BeneficiaryAccountName { get; set; }
        public string BeneficiaryAccountNumber { get; set; }
        public string Message { get; set; }
    }

    public class PaymentActivateRequest
    {
        public string VaultId { get; set; }
        public string NostroAccountId { get; set; }
        public string PaymentType { get; set; }
        public double DailyLimit { get; set; }
        public double TransactionLimit { get; set; }
        public List<string> AllowedCurrencies { get; set; }
        public List<string> AllowedRails { get; set; }
        public bool RequireMultiSignature { get; set; }
        public int MultiSignatureThreshold { get; set; }
        public List<string> AuthorizedSigners { get; set; }
        public bool EnableAutoApproval { get; set; }
        public bool EnableComplianceChecks { get; set; }
    }

    public class PaymentActivateResponse
    {
        public bool Success { get; set; }
        public string AuthorizationId { get; set; }
        public string VaultId { get; set; }
        public string NostroAccountId { get; set; }
        public string PaymentType { get; set; }
        public double DailyLimit { get; set; }
        public double TransactionLimit { get; set; }
        public List<string> AllowedCurrencies { get; set; }
        public List<string> AllowedRails { get; set; }
        public string Status { get; set; }
        public bool IsActive { get; set; }
        public DateTime ActivatedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string Message { get; set; }
    }
}
