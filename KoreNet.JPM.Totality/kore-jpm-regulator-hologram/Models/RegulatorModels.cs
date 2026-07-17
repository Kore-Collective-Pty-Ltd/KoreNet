using System;
using System.Collections.Generic;

namespace KoreNet.JPM.RegulatorHologram.Models
{
    public enum ReportStatus
    {
        Draft,
        Generated,
        Validated,
        Submitted,
        Accepted,
        Rejected
    }

    public enum SubmissionStatus
    {
        Pending,
        Submitted,
        Acknowledged,
        Processing,
        Accepted,
        Rejected
    }

    public class RegulatorHologram
    {
        public string HologramId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public List<HologramLayer> Layers { get; set; } = new();
        public string OverallStatus { get; set; } = string.Empty;
        public decimal ComplianceScore { get; set; }
        public DateTime ExpiresAt { get; set; }
    }

    public class HologramLayer
    {
        public string LayerId { get; set; } = string.Empty;
        public string LayerName { get; set; } = string.Empty;
        public int Order { get; set; }
        public bool Visible { get; set; }
        public Dictionary<string, object>? Data { get; set; }
    }

    public class HologramResult
    {
        public bool Success { get; set; }
        public string HologramId { get; set; } = string.Empty;
        public RegulatorHologram? Hologram { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RegulatorMatrix
    {
        public string TransactionId { get; set; } = string.Empty;
        public List<string> ApplicableRegulators { get; set; } = new();
        public List<string> Jurisdictions { get; set; } = new();
        public List<RegulatorDetail> RegulatorDetails { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class RegulatorDetail
    {
        public string RegulatorCode { get; set; } = string.Empty;
        public string RegulatorName { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string[]? RequiredReports { get; set; }
    }

    public class RegulatorMatrixResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public RegulatorMatrix? Matrix { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RegulatorAlert
    {
        public string AlertId { get; set; } = string.Empty;
        public string AlertType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
    }

    public class ComplianceStatus
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool BaselIIICompliant { get; set; }
        public bool FATFCompliant { get; set; }
        public bool OFACCleared { get; set; }
        public bool AMLVerified { get; set; }
        public bool KYCVerified { get; set; }
        public bool AllCompliant { get; set; }
        public decimal ComplianceScore { get; set; }
        public DateTime ValidatedAt { get; set; }
        public ComplianceDetails? Details { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ComplianceDetails
    {
        public BaselIIIResult? BaselIII { get; set; }
        public FATFResult? FATF { get; set; }
        public OFACResult? OFAC { get; set; }
        public AMLResult? AML { get; set; }
        public KYCResult? KYC { get; set; }
    }

    public class ComplianceStatusResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public ComplianceStatus? Status { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BaselIIIResult
    {
        public string EntityId { get; set; } = string.Empty;
        public bool Compliant { get; set; }
        public decimal LCR { get; set; }
        public decimal LCRMinimum { get; set; }
        public bool LCRCompliant { get; set; }
        public decimal NSFR { get; set; }
        public decimal NSFRMinimum { get; set; }
        public bool NSFRCompliant { get; set; }
        public decimal LeverageRatio { get; set; }
        public decimal LeverageRatioMinimum { get; set; }
        public bool LeverageRatioCompliant { get; set; }
        public decimal CET1Ratio { get; set; }
        public decimal CET1Minimum { get; set; }
        public bool CET1Compliant { get; set; }
        public decimal Tier1Ratio { get; set; }
        public decimal Tier1Minimum { get; set; }
        public bool Tier1Compliant { get; set; }
        public decimal TotalCapitalRatio { get; set; }
        public decimal TotalCapitalMinimum { get; set; }
        public bool TotalCapitalCompliant { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class FATFResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool Compliant { get; set; }
        public bool OriginatorInfoComplete { get; set; }
        public bool BeneficiaryInfoComplete { get; set; }
        public PartyInfo? OriginatorInfo { get; set; }
        public PartyInfo? BeneficiaryInfo { get; set; }
        public decimal ThresholdAmount { get; set; }
        public decimal TransactionAmount { get; set; }
        public bool TravelRuleApplicable { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class PartyInfo
    {
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string? Address { get; set; }
        public string? IdentificationNumber { get; set; }
        public DateTime? DateOfBirth { get; set; }
        public string? PlaceOfBirth { get; set; }
    }

    public class OFACResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool Cleared { get; set; }
        public string? ScreeningId { get; set; }
        public string[]? ListsChecked { get; set; }
        public int MatchesFound { get; set; }
        public List<SanctionsMatch>? Matches { get; set; }
        public int RiskScore { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class AMLResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool Verified { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
        public int RiskScore { get; set; }
        public string[]? ChecksPerformed { get; set; }
        public List<AMLFlag>? Flags { get; set; }
        public string? CertificateNumber { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class AMLFlag
    {
        public string FlagType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }

    public class KYCResult
    {
        public string EntityId { get; set; } = string.Empty;
        public bool Verified { get; set; }
        public string VerificationLevel { get; set; } = string.Empty;
        public string[]? DocumentsVerified { get; set; }
        public bool IdentityVerified { get; set; }
        public bool AddressVerified { get; set; }
        public bool BeneficialOwnersVerified { get; set; }
        public bool PEPScreeningComplete { get; set; }
        public string? PEPStatus { get; set; }
        public DateTime LastVerificationDate { get; set; }
        public DateTime NextReviewDate { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SanctionsScreeningResult
    {
        public string ScreeningId { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public string? EntityName { get; set; }
        public string? EntityType { get; set; }
        public string? CountryCode { get; set; }
        public bool Cleared { get; set; }
        public int MatchCount { get; set; }
        public List<SanctionsMatch>? Matches { get; set; }
        public string[]? ListsScreened { get; set; }
        public int RiskScore { get; set; }
        public DateTime ScreenedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SanctionsMatch
    {
        public string MatchId { get; set; } = string.Empty;
        public string MatchType { get; set; } = string.Empty;
        public int MatchScore { get; set; }
        public string ListName { get; set; } = string.Empty;
        public string MatchedName { get; set; } = string.Empty;
        public string SanctionedName { get; set; } = string.Empty;
        public string SanctionType { get; set; } = string.Empty;
        public DateTime EffectiveDate { get; set; }
        public Dictionary<string, object>? Details { get; set; }
    }

    public class SanctionsList
    {
        public string ListId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Source { get; set; } = string.Empty;
        public DateTime LastUpdated { get; set; }
        public int EntryCount { get; set; }
        public bool Active { get; set; }
    }

    public class SanctionsUpdateResult
    {
        public bool Success { get; set; }
        public DateTime UpdatedAt { get; set; }
        public ListUpdateInfo[]? ListsUpdated { get; set; }
        public DateTime NextScheduledUpdate { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ListUpdateInfo
    {
        public string ListId { get; set; } = string.Empty;
        public int EntriesAdded { get; set; }
        public int EntriesRemoved { get; set; }
        public int EntriesModified { get; set; }
    }

    public class JurisdictionInfo
    {
        public string Code { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string PrimaryRegulator { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string TimeZone { get; set; } = string.Empty;
        public TransactionLimits? TransactionLimits { get; set; }
    }

    public class TransactionLimits
    {
        public decimal DailyLimit { get; set; }
        public decimal SingleTransactionLimit { get; set; }
        public decimal RequiresApprovalAbove { get; set; }
    }

    public class JurisdictionComplianceResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public string JurisdictionCode { get; set; } = string.Empty;
        public bool Compliant { get; set; }
        public List<ComplianceCheck>? Checks { get; set; }
        public List<string>? RequiredApprovals { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ComplianceCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public string? Details { get; set; }
    }

    public class RegulatoryReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string RegulatorCode { get; set; } = string.Empty;
        public string ReportingPeriod { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public ReportStatus Status { get; set; }
        public DateTime GeneratedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime DueDate { get; set; }
        public string? SubmissionId { get; set; }
        public List<ReportSection>? Sections { get; set; }
        public ReportMetadata? Metadata { get; set; }
    }

    public class ReportSection
    {
        public string SectionId { get; set; } = string.Empty;
        public string SectionName { get; set; } = string.Empty;
        public int Order { get; set; }
        public Dictionary<string, object>? Data { get; set; }
    }

    public class ReportMetadata
    {
        public string Version { get; set; } = string.Empty;
        public string GeneratedBy { get; set; } = string.Empty;
        public string Classification { get; set; } = string.Empty;
        public TimeSpan RetentionPeriod { get; set; }
    }

    public class ReportRequest
    {
        public string ReportType { get; set; } = string.Empty;
        public string RegulatorCode { get; set; } = string.Empty;
        public string ReportingPeriod { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public DateTime? DueDate { get; set; }
    }

    public class ReportResult
    {
        public bool Success { get; set; }
        public string ReportId { get; set; } = string.Empty;
        public RegulatoryReport? Report { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ReportSummary
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string RegulatorCode { get; set; } = string.Empty;
        public ReportStatus Status { get; set; }
        public DateTime GeneratedAt { get; set; }
        public DateTime DueDate { get; set; }
    }

    public class ReportSubmission
    {
        public string SubmissionId { get; set; } = string.Empty;
        public string ReportId { get; set; } = string.Empty;
        public string RegulatorCode { get; set; } = string.Empty;
        public DateTime SubmittedAt { get; set; }
        public SubmissionStatus Status { get; set; }
        public string? AcknowledgementId { get; set; }
        public DateTime ExpectedResponseDate { get; set; }
    }

    public class SubmissionResult
    {
        public bool Success { get; set; }
        public string SubmissionId { get; set; } = string.Empty;
        public ReportSubmission? Submission { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ReportTemplate
    {
        public string TemplateId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Frequency { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }
}
