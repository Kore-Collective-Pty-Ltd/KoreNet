using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models
{
    public enum ExodusLedgerEntryType
    {
        SOVEREIGN_TRANSACTION,
        UCC_FILING,
        CBDC_TRANSACTION,
        IMF_COMPLIANCE,
        DIGITAL_BEARER_BOND,
        WORLD_BANK_TRANSACTION,
        BIS_SETTLEMENT,
        FATF_COMPLIANCE
    }

    public enum SovereignLevel
    {
        STANDARD,
        HIGH,
        CRITICAL,
        ULTRA_CRITICAL
    }

    public enum NetworkSyncStatus
    {
        PENDING_SYNC,
        SYNCED,
        SYNC_FAILED,
        SYNC_PARTIAL
    }

    public class ExodusLedgerEntry
    {
        public string LedgerEntryId { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public string AssetId { get; set; } = string.Empty;
        public ExodusLedgerEntryType EntryType { get; set; }
        public SovereignLevel SovereignLevel { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? FromEntity { get; set; }
        public string? ToEntity { get; set; }
        public List<string> ComplianceFrameworks { get; set; } = new();
        public string QuantumSignature { get; set; } = string.Empty;
        public string ImmutableHash { get; set; } = string.Empty;
        public string? QuantumProof { get; set; }
        public DateTime CreatedAt { get; set; }
        public string ValidatedBy { get; set; } = string.Empty;
        public ValidationLevel ValidationLevel { get; set; }
        public NetworkSyncStatus NetworkSyncStatus { get; set; }
        public DateTime? LastSyncAttempt { get; set; }
        public List<ComplianceValidationResult>? ComplianceValidations { get; set; }
        
        public UCCFilingData? UCCFilingData { get; set; }
        public CBDCTransactionData? CBDCData { get; set; }
        public IMFComplianceData? IMFData { get; set; }
        public DigitalBearerBondData? DigitalBondData { get; set; }
    }

    public class UCCFilingData
    {
        public string FilingType { get; set; } = string.Empty;
        public string DebtorName { get; set; } = string.Empty;
        public string SecuredPartyName { get; set; } = string.Empty;
        public string CollateralDescription { get; set; } = string.Empty;
        public string FilingJurisdiction { get; set; } = string.Empty;
        public string FilingNumber { get; set; } = string.Empty;
    }

    public class CBDCTransactionData
    {
        public string CBDCNetwork { get; set; } = string.Empty;
        public string CBDCCurrency { get; set; } = string.Empty;
        public string CentralBankId { get; set; } = string.Empty;
        public string ISO20022MessageType { get; set; } = string.Empty;
        public bool CrossBorderCompliance { get; set; }
    }

    public class IMFComplianceData
    {
        public string IMFMemberCountry { get; set; } = string.Empty;
        public decimal? SDRAllocation { get; set; }
        public string? BalanceOfPayments { get; set; }
        public bool FiscalMonitoring { get; set; }
        public string? FinancialStabilityAssessment { get; set; }
    }

    public class DigitalBearerBondData
    {
        public string BondId { get; set; } = string.Empty;
        public string Issuer { get; set; } = string.Empty;
        public decimal FaceValue { get; set; }
        public decimal CouponRate { get; set; }
        public DateTime MaturityDate { get; set; }
        public string BondType { get; set; } = string.Empty;
        public bool QuantumSecured { get; set; }
        public List<string> BearerRights { get; set; } = new();
    }

    public class SovereignTransactionRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string AssetId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string FromEntity { get; set; } = string.Empty;
        public string ToEntity { get; set; } = string.Empty;
    }

    public class UCCFilingRequest
    {
        public string AssetId { get; set; } = string.Empty;
        public string FilingType { get; set; } = string.Empty;
        public string DebtorName { get; set; } = string.Empty;
        public string SecuredPartyName { get; set; } = string.Empty;
        public string CollateralDescription { get; set; } = string.Empty;
        public string FilingJurisdiction { get; set; } = string.Empty;
    }

    public class CBDCTransactionRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string AssetId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string CBDCNetwork { get; set; } = string.Empty;
        public string CBDCCurrency { get; set; } = string.Empty;
        public string CentralBankId { get; set; } = string.Empty;
        public string ISO20022MessageType { get; set; } = string.Empty;
        public bool CrossBorderCompliance { get; set; }
    }

    public class IMFComplianceRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string AssetId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string IMFMemberCountry { get; set; } = string.Empty;
        public decimal? SDRAllocation { get; set; }
        public string? BalanceOfPayments { get; set; }
        public bool FiscalMonitoring { get; set; }
        public string? FinancialStabilityAssessment { get; set; }
    }

    public class DigitalBearerBondRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string Issuer { get; set; } = string.Empty;
        public decimal FaceValue { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal CouponRate { get; set; }
        public DateTime MaturityDate { get; set; }
        public string BondType { get; set; } = string.Empty;
        public List<string> BearerRights { get; set; } = new();
    }

    public class ExodusLedgerValidationResult
    {
        public bool IsValid { get; set; }
        public string ValidationMessage { get; set; } = string.Empty;
        public bool QuantumSignatureValid { get; set; }
        public bool ImmutableHashValid { get; set; }
        public bool QuantumProofValid { get; set; }
        public bool ComplianceValid { get; set; }
        public DateTime ValidationTimestamp { get; set; }
        public string ValidatedBy { get; set; } = string.Empty;
    }

    public class ExodusLedgerSyncResult
    {
        public bool SyncSuccessful { get; set; }
        public List<NetworkSyncResult> NetworkResults { get; set; } = new();
        public int TotalEntriesSynced { get; set; }
        public DateTime SyncTimestamp { get; set; }
        public DateTime NextSyncScheduled { get; set; }
    }

    public class NetworkSyncResult
    {
        public string NetworkName { get; set; } = string.Empty;
        public bool SyncSuccessful { get; set; }
        public int EntriesSynced { get; set; }
        public TimeSpan SyncDuration { get; set; }
        public DateTime LastSyncTime { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ComplianceValidationResult
    {
        public string Framework { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public string ValidationMessage { get; set; } = string.Empty;
        public double ValidationScore { get; set; }
        public DateTime ValidatedAt { get; set; }
    }
}
