using System;
using System.Collections.Generic;

namespace Common.Fabric.ULL
{
    public class AssetLiquidity
    {
        public string AssetId { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public decimal Beta { get; set; }
        public decimal Lambda { get; set; }
    }

    public class LiquiditySourceSnapshot
    {
        public DateTimeOffset Timestamp { get; set; }
        public List<AssetLiquidity> Assets { get; set; } = new();
        public decimal SigmaQce { get; set; }
        public decimal GammaConsensusIntegral { get; set; }
    }

    public class ULLSnapshot
    {
        public Guid Id { get; set; }
        public DateTimeOffset Timestamp { get; set; }
        public decimal UllLiquid { get; set; }
        public decimal AggregatedLiquidity { get; set; }
    }

    public class GyroRebalanceDirective
    {
        public string I { get; set; } = string.Empty;
        public string J { get; set; } = string.Empty;
        public string K { get; set; } = string.Empty;
        public decimal DeltaLiquidity { get; set; }
    }

    public class ULLComplianceBroadcast
    {
        public Guid BroadcastId { get; set; }
        public DateTimeOffset Timestamp { get; set; }
        public CISComplianceData CISData { get; set; } = new();
        public BiometricVerificationData BiometricData { get; set; } = new();
        public KYCAMLComplianceData KYCAMLData { get; set; } = new();
        public OFACScreeningData OFACData { get; set; } = new();
        public SovereigntyComplianceData SovereigntyData { get; set; } = new();
        public ProofOfReservesData ReservesData { get; set; } = new();
        public TransactionMonitoringData TransactionMonitoring { get; set; } = new();
        public CreditRatingData CreditRating { get; set; } = new();
        public InsuranceBondData InsuranceBond { get; set; } = new();
        public AuditTrailData AuditTrail { get; set; } = new();
        public RegulatoryFilingData RegulatoryFiling { get; set; } = new();
        public SanctionsListData SanctionsList { get; set; } = new();
        public BeneficialOwnershipData BeneficialOwnership { get; set; } = new();
        public AntiFraudSecurityData AntiFraudSecurity { get; set; } = new();
        public UccFilingComplianceData UccFilings { get; set; } = new();
        public string BroadcastStatus { get; set; } = string.Empty;
        public List<string> Recipients { get; set; } = new();
    }

    public class CISComplianceData
    {
        public string CorporationName { get; set; } = string.Empty;
        public string RegistrationNumber { get; set; } = string.Empty;
        public DateTime DateOfIncorporation { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public string RegisteredAddress { get; set; } = string.Empty;
        public int BoardMemberCount { get; set; }
        public int NonExecutiveDirectorCount { get; set; }
        public string CertificationStatus { get; set; } = string.Empty;
        public DateTime CertificationDate { get; set; }
        public string CertifyingOfficer { get; set; } = string.Empty;
    }

    public class BiometricVerificationData
    {
        public bool BiometricsEnabled { get; set; }
        public List<BiometricRecord> Records { get; set; } = new();
        public string VerificationStatus { get; set; } = string.Empty;
        public DateTime LastVerificationDate { get; set; }
        public double AverageVerificationScore { get; set; }
    }

    public class BiometricRecord
    {
        public string OfficerId { get; set; } = string.Empty;
        public string OfficerName { get; set; } = string.Empty;
        public string BiometricType { get; set; } = string.Empty;
        public bool IsVerified { get; set; }
        public double VerificationScore { get; set; }
        public DateTime CaptureDate { get; set; }
    }

    public class KYCAMLComplianceData
    {
        public string KYCStatus { get; set; } = string.Empty;
        public string AMLStatus { get; set; } = string.Empty;
        public string RiskLevel { get; set; } = string.Empty;
        public DateTime LastKYCVerification { get; set; }
        public DateTime LastAMLScreening { get; set; }
        public List<string> ComplianceFlags { get; set; } = new();
        public bool SARBCompliant { get; set; }
        public bool FICRegistered { get; set; }
        public bool FATFCompliant { get; set; }
        public double ComplianceScore { get; set; }
    }

    public class OFACScreeningData
    {
        public string ScreeningStatus { get; set; } = string.Empty;
        public bool Cleared { get; set; }
        public DateTime LastScreeningDate { get; set; }
        public List<string> ScreeningResults { get; set; } = new();
        public bool SDNListMatch { get; set; }
        public bool ConsolidatedListMatch { get; set; }
        public bool SanctionsMatch { get; set; }
        public string RiskRating { get; set; } = string.Empty;
    }

    public class SovereigntyComplianceData
    {
        public string SovereigntyStatus { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public double ComplianceScore { get; set; }
        public DateTime LastValidationDate { get; set; }
        public List<string> RecognizedJurisdictions { get; set; } = new();
        public List<string> RegulatoryAuthorities { get; set; } = new();
        public List<string> CrossBorderPermissions { get; set; } = new();
        public List<string> InternationalTreaties { get; set; } = new();
        public string SovereignEntityClassification { get; set; } = string.Empty;
        public bool MultiJurisdictionalCompliance { get; set; }
        public Dictionary<string, double> JurisdictionScores { get; set; } = new();
    }

    public class ProofOfReservesData
    {
        public string AttestationStatus { get; set; } = string.Empty;
        public bool IsAttested { get; set; }
        public DateTime LastAuditDate { get; set; }
        public string AuditorName { get; set; } = string.Empty;
        public string AuditorFirm { get; set; } = string.Empty;
        public List<ReserveAsset> ReservesByAsset { get; set; } = new();
        public decimal TotalReservesUSD { get; set; }
        public double ReserveCoverageRatio { get; set; }
        public double CollateralizationLevel { get; set; }
        public string ReserveProofType { get; set; } = string.Empty;
        public string BlockchainProofHash { get; set; } = string.Empty;
        public DateTime NextAuditDate { get; set; }
    }

    public class ReserveAsset
    {
        public string AssetType { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public decimal ValueUSD { get; set; }
        public string CustodianName { get; set; } = string.Empty;
        public string StorageLocation { get; set; } = string.Empty;
        public bool IsVerified { get; set; }
        public DateTime LastVerificationDate { get; set; }
    }

    public class TransactionMonitoringData
    {
        public bool RealTimeMonitoringEnabled { get; set; }
        public string MonitoringStatus { get; set; } = string.Empty;
        public DateTime LastMonitoringUpdate { get; set; }
        public List<TransactionAlert> ActiveAlerts { get; set; } = new();
        public List<TransactionPattern> DetectedPatterns { get; set; } = new();
        public decimal TotalTransactionVolume24h { get; set; }
        public int TransactionCount24h { get; set; }
        public double AverageTransactionSize { get; set; }
        public List<string> HighRiskCountries { get; set; } = new();
        public double SuspiciousActivityScore { get; set; }
        public bool AutomaticBlockingEnabled { get; set; }
        public int BlockedTransactionsCount { get; set; }
    }

    public class TransactionAlert
    {
        public string AlertId { get; set; } = string.Empty;
        public string AlertType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Description { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string AssignedTo { get; set; } = string.Empty;
    }

    public class TransactionPattern
    {
        public string PatternType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public double Confidence { get; set; }
        public int OccurrenceCount { get; set; }
        public DateTime FirstDetected { get; set; }
        public DateTime LastDetected { get; set; }
    }

    public class CreditRatingData
    {
        public string CreditRating { get; set; } = string.Empty;
        public string RatingAgency { get; set; } = string.Empty;
        public DateTime RatingDate { get; set; }
        public string Outlook { get; set; } = string.Empty;
        public double CreditScore { get; set; }
        public string FinancialHealthStatus { get; set; } = string.Empty;
        public decimal TotalAssets { get; set; }
        public decimal TotalLiabilities { get; set; }
        public decimal NetWorth { get; set; }
        public double DebtToEquityRatio { get; set; }
        public double CurrentRatio { get; set; }
        public double QuickRatio { get; set; }
        public decimal AnnualRevenue { get; set; }
        public decimal NetIncome { get; set; }
        public double ProfitMargin { get; set; }
        public double ROE { get; set; }
        public double ROA { get; set; }
        public List<string> RatingHistory { get; set; } = new();
    }

    public class InsuranceBondData
    {
        public bool InsuranceCoverageActive { get; set; }
        public List<InsurancePolicy> Policies { get; set; } = new();
        public List<BondCoverage> Bonds { get; set; } = new();
        public decimal TotalInsuranceCoverage { get; set; }
        public decimal TotalBondCoverage { get; set; }
        public DateTime LastReviewDate { get; set; }
        public DateTime NextRenewalDate { get; set; }
        public string CoverageStatus { get; set; } = string.Empty;
    }

    public class InsurancePolicy
    {
        public string PolicyNumber { get; set; } = string.Empty;
        public string InsuranceProvider { get; set; } = string.Empty;
        public string PolicyType { get; set; } = string.Empty;
        public decimal CoverageAmount { get; set; }
        public DateTime EffectiveDate { get; set; }
        public DateTime ExpirationDate { get; set; }
        public decimal AnnualPremium { get; set; }
        public bool IsActive { get; set; }
    }

    public class BondCoverage
    {
        public string BondNumber { get; set; } = string.Empty;
        public string BondProvider { get; set; } = string.Empty;
        public string BondType { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public DateTime IssueDate { get; set; }
        public DateTime MaturityDate { get; set; }
        public bool IsActive { get; set; }
    }

    public class AuditTrailData
    {
        public bool AuditTrailEnabled { get; set; }
        public string AuditStatus { get; set; } = string.Empty;
        public DateTime LastAuditDate { get; set; }
        public DateTime NextAuditDate { get; set; }
        public string AuditorName { get; set; } = string.Empty;
        public string AuditFirm { get; set; } = string.Empty;
        public List<AuditRecord> RecentAudits { get; set; } = new();
        public List<ComplianceEvent> ComplianceHistory { get; set; } = new();
        public int TotalAuditRecords { get; set; }
        public double AuditComplianceScore { get; set; }
        public List<string> AuditFindings { get; set; } = new();
        public List<string> RemediationActions { get; set; } = new();
    }

    public class AuditRecord
    {
        public string AuditId { get; set; } = string.Empty;
        public string AuditType { get; set; } = string.Empty;
        public DateTime AuditDate { get; set; }
        public string Auditor { get; set; } = string.Empty;
        public string Result { get; set; } = string.Empty;
        public double ComplianceScore { get; set; }
        public List<string> Findings { get; set; } = new();
    }

    public class ComplianceEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Description { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class RegulatoryFilingData
    {
        public bool FilingsUpToDate { get; set; }
        public string FilingStatus { get; set; } = string.Empty;
        public List<RegulatoryFiling> RecentFilings { get; set; } = new();
        public List<RegulatoryFiling> UpcomingFilings { get; set; } = new();
        public int TotalFilingsCompleted { get; set; }
        public int PendingFilingsCount { get; set; }
        public DateTime LastFilingDate { get; set; }
        public DateTime NextFilingDeadline { get; set; }
        public List<string> RegulatoryBodies { get; set; } = new();
        public double ComplianceRate { get; set; }
    }

    public class RegulatoryFiling
    {
        public string FilingId { get; set; } = string.Empty;
        public string FilingType { get; set; } = string.Empty;
        public string RegulatoryBody { get; set; } = string.Empty;
        public DateTime FilingDate { get; set; }
        public DateTime Deadline { get; set; }
        public string Status { get; set; } = string.Empty;
        public string ConfirmationNumber { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
    }

    public class SanctionsListData
    {
        public bool SanctionsMonitoringActive { get; set; }
        public DateTime LastUpdateDate { get; set; }
        public string UpdateFrequency { get; set; } = string.Empty;
        public List<SanctionsListSource> MonitoredLists { get; set; } = new();
        public List<SanctionsMatch> RecentMatches { get; set; } = new();
        public int TotalListsMonitored { get; set; }
        public int TotalEntriesMonitored { get; set; }
        public bool AutomaticScreeningEnabled { get; set; }
        public double MatchThreshold { get; set; }
    }

    public class SanctionsListSource
    {
        public string ListName { get; set; } = string.Empty;
        public string IssuingAuthority { get; set; } = string.Empty;
        public DateTime LastUpdated { get; set; }
        public int EntryCount { get; set; }
        public string ListType { get; set; } = string.Empty;
    }

    public class SanctionsMatch
    {
        public string MatchId { get; set; } = string.Empty;
        public DateTime MatchDate { get; set; }
        public string EntityName { get; set; } = string.Empty;
        public string ListName { get; set; } = string.Empty;
        public double MatchScore { get; set; }
        public string MatchType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Resolution { get; set; } = string.Empty;
    }

    public class BeneficialOwnershipData
    {
        public bool TransparencyCompliant { get; set; }
        public string DisclosureStatus { get; set; } = string.Empty;
        public DateTime LastUpdateDate { get; set; }
        public List<BeneficialOwner> BeneficialOwners { get; set; } = new();
        public List<OwnershipStructure> OwnershipChain { get; set; } = new();
        public double TotalOwnershipPercentage { get; set; }
        public bool UltimateBeneficialOwnerIdentified { get; set; }
        public string VerificationStatus { get; set; } = string.Empty;
        public List<string> VerificationDocuments { get; set; } = new();
    }

    public class BeneficialOwner
    {
        public string OwnerId { get; set; } = string.Empty;
        public string FullName { get; set; } = string.Empty;
        public string Nationality { get; set; } = string.Empty;
        public DateTime DateOfBirth { get; set; }
        public string IdentificationNumber { get; set; } = string.Empty;
        public double OwnershipPercentage { get; set; }
        public string OwnershipType { get; set; } = string.Empty;
        public bool IsPoliticallyExposed { get; set; }
        public DateTime VerificationDate { get; set; }
    }

    public class OwnershipStructure
    {
        public string EntityName { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public double OwnershipPercentage { get; set; }
        public int Level { get; set; }
        public string ParentEntity { get; set; } = string.Empty;
    }

    public class AntiFraudSecurityData
    {
        public bool FraudDetectionActive { get; set; }
        public string SecurityStatus { get; set; } = string.Empty;
        public DateTime LastSecurityAudit { get; set; }
        public List<SecurityIncident> RecentIncidents { get; set; } = new();
        public List<FraudAlert> ActiveFraudAlerts { get; set; } = new();
        public int TotalIncidentsReported { get; set; }
        public int ResolvedIncidentsCount { get; set; }
        public double FraudRiskScore { get; set; }
        public List<string> SecurityMeasures { get; set; } = new();
        public bool MultiFactorAuthEnabled { get; set; }
        public bool EncryptionEnabled { get; set; }
        public bool IntrusionDetectionEnabled { get; set; }
        public DateTime LastPenetrationTest { get; set; }
    }

    public class SecurityIncident
    {
        public string IncidentId { get; set; } = string.Empty;
        public string IncidentType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public DateTime DetectedDate { get; set; }
        public DateTime ResolvedDate { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string ImpactAssessment { get; set; } = string.Empty;
        public List<string> RemediationSteps { get; set; } = new();
    }

    public class FraudAlert
    {
        public string AlertId { get; set; } = string.Empty;
        public string AlertType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public double RiskScore { get; set; }
        public string Description { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool RequiresInvestigation { get; set; }
    }

    public class UccFilingComplianceData
    {
        public bool UccFilingsPresent { get; set; }
        public string ValidationStatus { get; set; } = string.Empty;
        public int TotalFilingsCount { get; set; }
        public int ActiveFilingsCount { get; set; }
        public List<UccFilingSummary> Filings { get; set; } = new();
        public decimal TotalCollateralValue { get; set; }
        public string TotalCollateralCurrency { get; set; } = string.Empty;
        public DateTime LastValidationDate { get; set; }
        public double AverageNameMatchScore { get; set; }
        public bool AllFilingsVerified { get; set; }
        public int FilingsRequiringReview { get; set; }
        public List<string> SupportedJurisdictions { get; set; } = new();
        public string CollateralCoverageStatus { get; set; } = string.Empty;
    }

    public class UccFilingSummary
    {
        public string FilingId { get; set; } = string.Empty;
        public string FilingNumber { get; set; } = string.Empty;
        public DateTime FilingDate { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public string StateCode { get; set; } = string.Empty;
        public string DebtorName { get; set; } = string.Empty;
        public string AssigneeName { get; set; } = string.Empty;
        public decimal CollateralValue { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string VerificationStatus { get; set; } = string.Empty;
        public double CisNameMatchScore { get; set; }
        public DateTime ExpiryDate { get; set; }
        public int DaysUntilExpiry { get; set; }
        public bool IsActive { get; set; }
        public bool RequiresManualReview { get; set; }
    }

    public class LiquidityAmountResult
    {
        public decimal TotalLiquidity { get; set; }
    }

    public class ComplianceScoreResult
    {
        public double Score { get; set; }
    }
}
