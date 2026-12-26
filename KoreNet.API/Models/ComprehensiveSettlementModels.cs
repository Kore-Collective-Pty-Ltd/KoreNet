using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class ComprehensiveSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public List<string> TransactionReferences { get; set; } = new List<string>();
        public decimal TotalAmount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SettlementType { get; set; } = "T+0";
        public bool RequireAtomicSettlement { get; set; }
        public List<string> LedgerMergeTargets { get; set; } = new List<string>();
        public bool RunReconciliation { get; set; } = true;
        public bool GenerateReports { get; set; } = true;
        public bool IncludeProofOfReserves { get; set; } = true;
        public bool IncludeCertificates { get; set; } = true;

        public string? Uetr { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? DebtorAgentBic { get; set; }
        public string? CreditorAgentBic { get; set; }
        public string? CoreBankingConnectorId { get; set; }
    }

    public class ComprehensiveSettlementResult
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public List<LedgerSettlementResult> LedgerResults { get; set; } = new List<LedgerSettlementResult>();
        public ReconciliationResult? Reconciliation { get; set; }
        public List<string> ReportsGenerated { get; set; } = new List<string>();
        public List<string> CertificatesGenerated { get; set; } = new List<string>();
        public List<string> Errors { get; set; } = new List<string>();
        public BankSideSettlementInfo? BankSideSettlement { get; set; }
    }

    /// <summary>
    /// Bank-side settlement evidence recorded during orchestration: the
    /// infinity presettlement receipt (channel + posting reference) and the
    /// Eternal Dragon Kingdom / Emperor Satoshi orchestration manifest.
    /// </summary>
    public class BankSideSettlementInfo
    {
        public string? PresettlementKind { get; set; }
        public string? PresettlementChannel { get; set; }
        public string? PresettlementPostingId { get; set; }
        public string? PresettlementReference { get; set; }
        public string? PresettlementFacilityAccountId { get; set; }
        public string? PresettlementSettlementAccountId { get; set; }
        public string[] SettlementOrchestrators { get; set; } = Array.Empty<string>();
        public string? OrchestrationDeliveryMode { get; set; }
        public string? DragonDirectiveRef { get; set; }
        public string? SatoshiDirectiveRef { get; set; }
    }

    public class LedgerSettlementResult
    {
        public string LedgerName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<string> PostingIds { get; set; } = new List<string>();
        public decimal TotalPosted { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ReconciliationResult
    {
        public bool Reconciled { get; set; }
        public decimal ExpectedTotal { get; set; }
        public decimal ActualTotal { get; set; }
        public decimal Variance { get; set; }
        public List<string> Discrepancies { get; set; } = new List<string>();
    }
}
