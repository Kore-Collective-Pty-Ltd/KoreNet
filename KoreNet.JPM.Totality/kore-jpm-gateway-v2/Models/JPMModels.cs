using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace KoreNet.JPM.Gateway.Models
{
    public enum PaymentRail
    {
        SWIFT,
        Fedwire,
        ACH,
        RTP,
        Internal,
        SEPA,
        CHAPS,
        TARGET2
    }

    public enum PaymentStatus
    {
        Pending,
        Initiated,
        Processing,
        Completed,
        Failed,
        Cancelled,
        Rejected,
        OnHold,
        Unknown
    }

    public enum RegulatorType
    {
        SARB,
        BoA,
        AFRA,
        ACB,
        BIS,
        FED,
        ECB,
        BOE,
        HKMA,
        MAS,
        FSA,
        FINMA,
        APRA
    }

    public enum TraceDepth
    {
        Minimal,
        Standard,
        Deep,
        Maximum
    }

    public enum VisibilityLevel
    {
        None,
        Limited,
        Standard,
        Full,
        GodMode
    }

    public enum APOState
    {
        PENDING,
        VISIBLE,
        DEPENDABLE,
        AVAILABLE,
        SPENDABLE
    }

    public enum AlertSeverity
    {
        Info,
        Warning,
        Critical,
        Emergency
    }

    public class JPMPaymentRequest
    {
        public string? PaymentId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public PaymentRail PaymentRail { get; set; } = PaymentRail.SWIFT;
        public string? BeneficiaryBIC { get; set; }
        public string? BeneficiaryABA { get; set; }
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string? OriginatorAccount { get; set; }
        public string? OriginatorName { get; set; }
        public string? OrderingCustomer { get; set; }
        public string? RemittanceInfo { get; set; }
        public List<string>? AuthorizedSigners { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class JPMSwiftPaymentRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string BeneficiaryBIC { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string? BeneficiaryAddress { get; set; }
        public string? OrderingCustomer { get; set; }
        public string? RemittanceInfo { get; set; }
        public string? ChargeBearer { get; set; }
        public string? Priority { get; set; }
        public string? IntermediaryBIC { get; set; }
    }

    public class JPMFedwirePaymentRequest
    {
        public decimal Amount { get; set; }
        public string BeneficiaryABA { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string? OriginatorABA { get; set; }
        public string? OriginatorAccount { get; set; }
        public string? OriginatorName { get; set; }
        public string? BusinessFunctionCode { get; set; }
        public string? TypeSubtype { get; set; }
        public string? ODMFI { get; set; }
    }

    public class JPMACHPaymentRequest
    {
        public decimal Amount { get; set; }
        public string? TransactionCode { get; set; }
        public string ReceivingDFI { get; set; } = string.Empty;
        public string ReceivingAccount { get; set; } = string.Empty;
        public string ReceiverName { get; set; } = string.Empty;
        public string? OriginatingDFI { get; set; }
        public string? OriginatingAccount { get; set; }
        public string? CompanyName { get; set; }
        public string? CompanyId { get; set; }
        public string? StandardEntryClass { get; set; }
        public DateTime? EffectiveDate { get; set; }
    }

    public class JPMRTPPaymentRequest
    {
        public decimal Amount { get; set; }
        public string CreditorAgent { get; set; } = string.Empty;
        public string CreditorAccount { get; set; } = string.Empty;
        public string CreditorName { get; set; } = string.Empty;
        public string? DebtorAgent { get; set; }
        public string? DebtorAccount { get; set; }
        public string? DebtorName { get; set; }
        public string? RemittanceInfo { get; set; }
        public string? CategoryPurpose { get; set; }
    }

    public class JPMPaymentResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string? IMAD { get; set; }
        public string? ACHTraceNumber { get; set; }
        public string? EndToEndId { get; set; }
        public string? TransactionReference { get; set; }
        public PaymentStatus Status { get; set; }
        public PaymentRail Rail { get; set; }
        public string? MT103Message { get; set; }
        public DateTime ProcessedAt { get; set; }
        public DateTime? EstimatedSettlement { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class JPMPaymentStatus
    {
        public string PaymentId { get; set; } = string.Empty;
        public PaymentStatus Status { get; set; }
        public string? Phase { get; set; }
        public DateTime LastUpdated { get; set; }
        public string? ErrorMessage { get; set; }
        public List<PaymentStatusEvent>? Events { get; set; }
    }

    public class PaymentStatusEvent
    {
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string? Details { get; set; }
    }

    public class JPMSwiftResponse
    {
        [JsonPropertyName("transactionReference")]
        public string? TransactionReference { get; set; }
        [JsonPropertyName("status")]
        public string? Status { get; set; }
    }

    public class JPMFedwireResponse
    {
        [JsonPropertyName("transactionReference")]
        public string? TransactionReference { get; set; }
        [JsonPropertyName("status")]
        public string? Status { get; set; }
    }

    public class JPMACHResponse
    {
        [JsonPropertyName("transactionReference")]
        public string? TransactionReference { get; set; }
        [JsonPropertyName("status")]
        public string? Status { get; set; }
    }

    public class JPMRTPResponse
    {
        [JsonPropertyName("transactionReference")]
        public string? TransactionReference { get; set; }
        [JsonPropertyName("status")]
        public string? Status { get; set; }
    }

    public class PaymentEvent
    {
        public string PaymentId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? Rail { get; set; }
        public DateTime Timestamp { get; set; }
        public object? Details { get; set; }
    }

    public class OmniViewBroadcastResult
    {
        public bool Success { get; set; }
        public string? BroadcastId { get; set; }
        public int TargetCount { get; set; }
        public List<string>? Targets { get; set; }
        public DateTime Timestamp { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class OmniViewVisibilityResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool IsVisible { get; set; }
        public VisibilityLevel VisibilityLevel { get; set; }
        public List<string>? ViewableBy { get; set; }
        public List<string>? Restrictions { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class OmniViewDashboardData
    {
        public int TotalTransactions { get; set; }
        public decimal TotalVolume { get; set; }
        public int ActiveAlerts { get; set; }
        public int SystemHealth { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class GodModeQuery
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public bool IncludeMetrics { get; set; }
        public bool IncludeAlerts { get; set; }
    }

    public class OmniViewTraceResult
    {
        public bool Success { get; set; }
        public string? TraceId { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public TraceDepth Depth { get; set; }
        public List<HummingbirdTrace>? HummingbirdTraces { get; set; }
        public List<SniffSniffTrace>? SniffSniffTraces { get; set; }
        public List<LedgerTrace>? LedgerTraces { get; set; }
        public List<DownstreamTrace>? DownstreamTraces { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class HummingbirdTrace
    {
        public int Level { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string TraceType { get; set; } = string.Empty;
        public string? Details { get; set; }
        public DateTime Timestamp { get; set; }
        public List<string>? Findings { get; set; }
    }

    public class SniffSniffTrace
    {
        public int Level { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string TraceType { get; set; } = string.Empty;
        public string? Details { get; set; }
        public DateTime Timestamp { get; set; }
        public PacketAnalysis? PacketAnalysis { get; set; }
    }

    public class PacketAnalysis
    {
        public int TotalPackets { get; set; }
        public int SuspiciousPackets { get; set; }
        public string? EncryptionStatus { get; set; }
        public bool IntegrityVerified { get; set; }
    }

    public class LedgerTrace
    {
        public int Level { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string TraceType { get; set; } = string.Empty;
        public string? Details { get; set; }
        public DateTime Timestamp { get; set; }
        public List<LedgerEntry>? LedgerEntries { get; set; }
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class DownstreamTrace
    {
        public string TransactionId { get; set; } = string.Empty;
        public string TraceType { get; set; } = string.Empty;
        public string? Details { get; set; }
        public DateTime Timestamp { get; set; }
        public List<TraceHop>? Hops { get; set; }
    }

    public class TraceHop
    {
        public int HopNumber { get; set; }
        public string System { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public TimeSpan Latency { get; set; }
    }

    public class SovereignAlert
    {
        public string AlertType { get; set; } = string.Empty;
        public AlertSeverity Severity { get; set; }
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public List<string>? AffectedEntities { get; set; }
        public List<string>? RecommendedActions { get; set; }
        public List<string>? EscalationPath { get; set; }
    }

    public class OmniViewAlertResult
    {
        public bool Success { get; set; }
        public string? AlertId { get; set; }
        public string? AlertType { get; set; }
        public AlertSeverity Severity { get; set; }
        public DateTime TriggeredAt { get; set; }
        public List<string>? NotificationsSent { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class OmniViewLedgerSnapshot
    {
        public string LedgerId { get; set; } = string.Empty;
        public DateTime AsOf { get; set; }
        public List<LedgerEntry>? Entries { get; set; }
        public decimal TotalDebits { get; set; }
        public decimal TotalCredits { get; set; }
        public decimal Balance { get; set; }
    }

    public class OmniViewAPOStateResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public APOState CurrentState { get; set; }
        public List<APOStateTransition>? StateHistory { get; set; }
        public TimeSpan EstimatedTimeToSpendable { get; set; }
        public List<string>? BlockingFactors { get; set; }
    }

    public class APOStateTransition
    {
        public APOState FromState { get; set; }
        public APOState ToState { get; set; }
        public DateTime TransitionedAt { get; set; }
        public string? Reason { get; set; }
    }

    public class CinematicReportRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string ReportType { get; set; } = "COMPREHENSIVE";
        public bool IncludeTraces { get; set; } = true;
        public bool IncludeVisuals { get; set; } = true;
        public bool IncludeLedgers { get; set; } = true;
    }

    public class OmniViewCinematicResult
    {
        public bool Success { get; set; }
        public string? ReportId { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string? ReportType { get; set; }
        public OmniViewTraceResult? TraceData { get; set; }
        public OmniViewAPOStateResult? APOState { get; set; }
        public OmniViewVisibilityResult? Visibility { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string? ReportUrl { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UVLICKAuthorizationResult
    {
        public bool IsAuthorized { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string? AuthorizationId { get; set; }
        public int RequiredSignatures { get; set; }
        public int ProvidedSignatures { get; set; }
        public List<string>? ValidSigners { get; set; }
        public bool IsHighValue { get; set; }
        public DateTime AuthorizedAt { get; set; }
        public string? Reason { get; set; }
    }

    public class UVLICKSignature
    {
        public string SignatureId { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string? Algorithm { get; set; }
        public DateTime SignedAt { get; set; }
    }

    public class UVLICKSignatureResult
    {
        public bool Success { get; set; }
        public string? SignatureId { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string? Signature { get; set; }
        public string? Algorithm { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UVLICKMultiSigResult
    {
        public bool IsValid { get; set; }
        public int ProvidedSignatures { get; set; }
        public int ValidSignatures { get; set; }
        public int RequiredThreshold { get; set; }
        public List<ValidatedSignature>? ValidatedSignatures { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? Reason { get; set; }
    }

    public class ValidatedSignature
    {
        public string SignatureId { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public DateTime ValidatedAt { get; set; }
    }

    public class UVLICKKeyResult
    {
        public bool Success { get; set; }
        public string? OldKeyId { get; set; }
        public string? NewKeyId { get; set; }
        public DateTime RotatedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UVLICKAuditResult
    {
        public string PaymentId { get; set; } = string.Empty;
        public List<AuditEntry>? AuditEntries { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class AuditEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string? Details { get; set; }
    }

    public class SovereignOverrideRequest
    {
        public string PaymentId { get; set; } = string.Empty;
        public string OverrideType { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public List<string>? ApprovedBy { get; set; }
    }

    public class UVLICKSovereignOverrideResult
    {
        public bool Success { get; set; }
        public string? OverrideId { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string? OverrideType { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string? ExecutedBy { get; set; }
        public string? Reason { get; set; }
    }

    public class ComplianceSignatureRequest
    {
        public bool RequireBaselIII { get; set; }
        public bool RequireFATF { get; set; }
        public bool RequireOFAC { get; set; }
        public bool RequireKYC { get; set; }
        public bool RequireAML { get; set; }
    }

    public class UVLICKComplianceResult
    {
        public bool Success { get; set; }
        public string? ComplianceId { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public List<ComplianceValidation>? Validations { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ComplianceValidation
    {
        public string Type { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ValidatedBy { get; set; }
    }

    public class RegulatorInfo
    {
        public string Name { get; set; } = string.Empty;
        public string Code { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
    }

    public class RegulatorReportRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public RegulatorType Regulator { get; set; }
        public string ReportType { get; set; } = "STANDARD";
    }

    public class RegulatorReportResult
    {
        public bool Success { get; set; }
        public string? ReportId { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public RegulatorType Regulator { get; set; }
        public RegulatorReport? Report { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RegulatorReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public RegulatorType Regulator { get; set; }
        public RegulatorInfo? RegulatorInfo { get; set; }
        public string ReportType { get; set; } = string.Empty;
        public List<ReportSection>? Sections { get; set; }
        public DateTime GeneratedAt { get; set; }
        public DateTime ValidUntil { get; set; }
        public List<ReportSignature>? Signatures { get; set; }
    }

    public class ReportSection
    {
        public string SectionId { get; set; } = string.Empty;
        public string SectionName { get; set; } = string.Empty;
        public object? Content { get; set; }
    }

    public class ReportSignature
    {
        public string SignerId { get; set; } = string.Empty;
        public string SignatureType { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
        public string Signature { get; set; } = string.Empty;
    }

    public class RegulatorComplianceResult
    {
        public bool Success { get; set; }
        public string? ValidationId { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public RegulatorType Regulator { get; set; }
        public RegulatorInfo? RegulatorInfo { get; set; }
        public List<ComplianceCheck>? ComplianceChecks { get; set; }
        public string? OverallStatus { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ComplianceCheck
    {
        public string CheckId { get; set; } = string.Empty;
        public string CheckName { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public string? Details { get; set; }
    }

    public class RegulatorSubmission
    {
        public string TransactionId { get; set; } = string.Empty;
        public RegulatorType Regulator { get; set; }
        public string SubmissionType { get; set; } = string.Empty;
        public Dictionary<string, object>? Data { get; set; }
    }

    public class RegulatorSubmissionResult
    {
        public bool Success { get; set; }
        public string? SubmissionId { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public RegulatorType Regulator { get; set; }
        public string? Status { get; set; }
        public string? ReportId { get; set; }
        public DateTime SubmittedAt { get; set; }
        public DateTime ExpectedResponseBy { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RegulatorQueryResult
    {
        public bool Success { get; set; }
        public string SubmissionId { get; set; } = string.Empty;
        public RegulatorType Regulator { get; set; }
        public string? Status { get; set; }
        public DateTime LastUpdated { get; set; }
        public Dictionary<string, object>? Details { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RegulatorMatrixResult
    {
        public bool Success { get; set; }
        public string? MatrixId { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public List<ApplicableRegulator>? ApplicableRegulators { get; set; }
        public int TotalRegulators { get; set; }
        public int CompliantCount { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ApplicableRegulator
    {
        public RegulatorType Regulator { get; set; }
        public RegulatorInfo? RegulatorInfo { get; set; }
        public bool IsApplicable { get; set; }
        public string ComplianceStatus { get; set; } = string.Empty;
        public List<string>? RequiredReports { get; set; }
        public Dictionary<string, DateTime>? Deadlines { get; set; }
    }

    public class HologramViewRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string ViewMode { get; set; } = "3D";
        public int Depth { get; set; } = 5;
    }

    public class RegulatorHologramResult
    {
        public bool Success { get; set; }
        public string? HologramId { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public List<HologramLayer>? Layers { get; set; }
        public string? ViewMode { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string? HologramUrl { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class HologramLayer
    {
        public string LayerId { get; set; } = string.Empty;
        public string LayerName { get; set; } = string.Empty;
        public string LayerType { get; set; } = string.Empty;
        public object? Data { get; set; }
    }
}
