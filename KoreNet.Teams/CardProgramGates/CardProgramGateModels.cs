using System.Text.Json.Serialization;

namespace KoreNet.Teams.CardProgramGates;

/// <summary>The two independent KoreOne production gates.</summary>
public enum CardProgramGateKind
{
    /// <summary>Gate A — BIN production go-live (trigger BIN_PRODUCTION_READY).</summary>
    BinGoLive,

    /// <summary>Gate B — KoreOne card activation (trigger CARD_ACTIVATION_READY).</summary>
    CardActivation,
}

/// <summary>Wire names for gate kinds and triggers.</summary>
public static class CardProgramGateNames
{
    public const string BinGoLive = "BIN_GO_LIVE";
    public const string CardActivation = "CARD_ACTIVATION";
    public const string BinTrigger = "BIN_PRODUCTION_READY";
    public const string CardTrigger = "CARD_ACTIVATION_READY";

    public static string ToWire(this CardProgramGateKind kind) => kind switch
    {
        CardProgramGateKind.BinGoLive => BinGoLive,
        CardProgramGateKind.CardActivation => CardActivation,
        _ => throw new ArgumentOutOfRangeException(nameof(kind)),
    };

    public static string Trigger(this CardProgramGateKind kind) => kind switch
    {
        CardProgramGateKind.BinGoLive => BinTrigger,
        _ => CardTrigger,
    };

    public static string PanelTitle(this CardProgramGateKind kind) => kind switch
    {
        CardProgramGateKind.BinGoLive => "BIN GO-LIVE APPROVAL",
        _ => "CARD ACTIVATION APPROVAL",
    };

    /// <summary>Prefix of the M365 configurationId — binds an approval to exactly one gate kind.</summary>
    public static string ConfigurationIdPrefix(this CardProgramGateKind kind) => kind switch
    {
        CardProgramGateKind.BinGoLive => "koreone-bin-golive:",
        _ => "koreone-card-activation:",
    };

    public static bool TryParse(string? value, out CardProgramGateKind kind)
    {
        var normalized = (value ?? string.Empty).Trim().Replace('-', '_').ToUpperInvariant();
        switch (normalized)
        {
            case BinGoLive:
            case "BIN":
                kind = CardProgramGateKind.BinGoLive;
                return true;
            case CardActivation:
            case "CARD":
            case "CARDS":
                kind = CardProgramGateKind.CardActivation;
                return true;
            default:
                kind = default;
                return false;
        }
    }
}

/// <summary>Approval states (spec §15).</summary>
public static class GateApprovalStates
{
    public const string NotRequested = "NOT_REQUESTED";
    public const string PendingApproval = "PENDING_APPROVAL";
    public const string Approved = "APPROVED";
    public const string Rejected = "REJECTED";
    public const string Expired = "EXPIRED";
    public const string Cancelled = "CANCELLED";

    /// <summary>States from which a fresh approval request may be raised after correction.</summary>
    public static bool AllowsNewRequest(string state) =>
        state is NotRequested or Rejected or Expired or Cancelled;
}

public static class GateReadinessStatuses
{
    public const string NotEvaluated = "NOT_EVALUATED";
    public const string Blocked = "BLOCKED";
    public const string Ready = "READY";
}

public static class GateExecutionStates
{
    public const string NotExecuted = "NOT_EXECUTED";
    public const string Executing = "EXECUTING";
    public const string ExecutedUnverified = "EXECUTED_UNVERIFIED";
    public const string Verified = "VERIFIED";
    public const string CompletedWithExceptions = "COMPLETED_WITH_EXCEPTIONS";
    public const string Failed = "FAILED";
}

public static class GateProductionStatuses
{
    public const string NotLive = "NOT_LIVE";
    public const string Live = "LIVE";
    public const string NotActivated = "NOT_ACTIVATED";
    public const string PartiallyActivated = "PARTIALLY_ACTIVATED";
    public const string Activated = "ACTIVATED";
}

/// <summary>Dashboard controls (spec §17). Execution controls appear only when eligible.</summary>
public static class GateControls
{
    public const string RequestApproval = "REQUEST_APPROVAL";
    public const string ViewApproval = "VIEW_APPROVAL";
    public const string RefreshDecision = "REFRESH_DECISION";
    public const string ViewEvidence = "VIEW_EVIDENCE";
    public const string ViewAuditTrail = "VIEW_AUDIT_TRAIL";
    public const string ExecuteGoLive = "EXECUTE_GO_LIVE";
    public const string ActivateEligibleCards = "ACTIVATE_ELIGIBLE_CARDS";
}

/// <summary>Mandatory requirement catalogue for each gate.</summary>
public static class GateRequirementCodes
{
    // Gate A — BIN production go-live
    public const string BinIinAllocation = "BIN_IIN_ALLOCATION";
    public const string IssuerSponsorshipAgreement = "ISSUER_SPONSORSHIP_AGREEMENT";
    public const string SchemeAuthorization = "SCHEME_AUTHORIZATION";
    public const string ProcessorProductionCertification = "PROCESSOR_PRODUCTION_CERTIFICATION";
    public const string KoreOneProgramRegistration = "KOREONE_PROGRAM_REGISTRATION";
    public const string BinIssuerMapping = "BIN_ISSUER_MAPPING";
    public const string ProductionSecurityChecks = "PRODUCTION_SECURITY_CHECKS";
    public const string PreproductionTests = "PREPRODUCTION_TESTS";
    public const string KoreOwnedFundingModel = "KORE_OWNED_FUNDING_MODEL";
    public const string SettlementArrangements = "SETTLEMENT_ARRANGEMENTS";

    // Gate B — card activation
    public const string BinProductionDeploymentVerified = "BIN_PRODUCTION_DEPLOYMENT_VERIFIED";
    public const string IssuerProcessorActivationPermitted = "ISSUER_PROCESSOR_ACTIVATION_PERMITTED";
    public const string CardholderIdentityVerified = "CARDHOLDER_IDENTITY_VERIFIED";
    public const string KycAmlSatisfied = "KYC_AML_SATISFIED";
    public const string CardLifecycleEligibility = "CARD_LIFECYCLE_ELIGIBILITY";
    public const string CardholderConsentRecorded = "CARDHOLDER_CONSENT_RECORDED";
    public const string KoreOwnedFundingAvailable = "KORE_OWNED_FUNDING_AVAILABLE";
    public const string FundingReservesAndLimits = "FUNDING_RESERVES_AND_LIMITS";
    public const string FraudSecurityControls = "FRAUD_SECURITY_CONTROLS";
    public const string ActivationBatchManifest = "ACTIVATION_BATCH_MANIFEST";

    /// <summary>Requirements whose evidence is supplied by the evidence register.</summary>
    public static readonly IReadOnlyList<(string Code, string Title)> BinEvidence = new[]
    {
        (BinIinAllocation, "Bank-issued BIN/IIN allocation"),
        (IssuerSponsorshipAgreement, "Executed issuer sponsorship agreement"),
        (SchemeAuthorization, "Visa/Mastercard authorization"),
        (ProcessorProductionCertification, "Processor production certification"),
        (KoreOneProgramRegistration, "Approved KoreOne program registration"),
        (BinIssuerMapping, "Valid BIN-to-issuer mapping"),
        (ProductionSecurityChecks, "Production security checks"),
        (PreproductionTests, "Successful preproduction tests"),
        (KoreOwnedFundingModel, "Kore-owned funding model documented"),
        (SettlementArrangements, "Settlement arrangements verified"),
    };

    /// <summary>
    /// Evidence-register requirements for card activation. The BIN deployment
    /// and batch-manifest requirements are derived by the gate itself.
    /// </summary>
    public static readonly IReadOnlyList<(string Code, string Title)> CardEvidence = new[]
    {
        (IssuerProcessorActivationPermitted, "Issuer/processor activation permitted"),
        (CardholderIdentityVerified, "Cardholder identity verified"),
        (KycAmlSatisfied, "KYC/AML requirements satisfied"),
        (CardLifecycleEligibility, "Card lifecycle eligibility confirmed"),
        (CardholderConsentRecorded, "Required cardholder consent recorded"),
        (KoreOwnedFundingAvailable, "Kore-owned funding availability verified"),
        (FundingReservesAndLimits, "Funding reserves and limits validated"),
        (FraudSecurityControls, "Fraud and security controls operational"),
    };
}

public enum RequirementOutcome
{
    Passed,
    Failed,
    Missing,
}

/// <summary>Evidence-register entry for one mandatory requirement.</summary>
public sealed record GateRequirementEvidence(
    string Code,
    RequirementOutcome Outcome,
    string? EvidenceReference,
    string? EvidenceSha256,
    string? Detail,
    DateTime? VerifiedAtUtc);

/// <summary>Evaluated requirement inside a readiness report.</summary>
public sealed record GateRequirementResult(
    [property: JsonPropertyName("code")] string Code,
    [property: JsonPropertyName("title")] string Title,
    [property: JsonPropertyName("outcome")] string Outcome,
    [property: JsonPropertyName("evidenceReference")] string? EvidenceReference,
    [property: JsonPropertyName("evidenceSha256")] string? EvidenceSha256,
    [property: JsonPropertyName("detail")] string? Detail,
    [property: JsonPropertyName("verifiedAtUtc")] DateTime? VerifiedAtUtc);

/// <summary>BIN production configuration under approval (no secrets).</summary>
public sealed class BinProductionConfiguration
{
    public string ProgramId { get; init; } = string.Empty;
    public string BinReference { get; init; } = string.Empty;
    public string IssuerReference { get; init; } = string.Empty;
    public string SchemeNetwork { get; init; } = string.Empty;
    public string ProcessorReference { get; init; } = string.Empty;
    public string ConfigurationVersion { get; init; } = string.Empty;

    /// <summary>Additional production settings; keys in the approved change scope may change without invalidating approval.</summary>
    public IReadOnlyDictionary<string, string> Settings { get; init; } = new Dictionary<string, string>();
}

/// <summary>Evidence bundle for Gate A.</summary>
public sealed class BinGoLiveEvidence
{
    public BinProductionConfiguration? Configuration { get; init; }
    public IReadOnlyList<GateRequirementEvidence> Requirements { get; init; } = Array.Empty<GateRequirementEvidence>();
}

/// <summary>One card in an activation batch. Only tokenised references — never PAN, CVV or PIN.</summary>
public sealed class CardActivationCandidate
{
    public string CardReference { get; init; } = string.Empty;
    public string CardholderReference { get; init; } = string.Empty;
    public bool Eligible { get; init; }
    public string? IneligibilityReason { get; init; }
}

/// <summary>Activation batch manifest for Gate B.</summary>
public sealed class CardActivationBatchManifest
{
    public string BatchId { get; init; } = string.Empty;
    public string ProgramId { get; init; } = string.Empty;
    public string BinReference { get; init; } = string.Empty;
    public string FundingSourceReference { get; init; } = string.Empty;

    /// <summary>Kore Collective's own-funds model: the funding source must be Kore-owned.</summary>
    public bool FundingSourceKoreOwned { get; init; }

    public decimal MaxAuthorizedExposure { get; init; }
    public string ExposureCurrency { get; init; } = string.Empty;
    public IReadOnlyList<CardActivationCandidate> Cards { get; init; } = Array.Empty<CardActivationCandidate>();
}

/// <summary>Evidence bundle for Gate B.</summary>
public sealed class CardActivationEvidence
{
    public CardActivationBatchManifest? Manifest { get; init; }
    public IReadOnlyList<GateRequirementEvidence> Requirements { get; init; } = Array.Empty<GateRequirementEvidence>();
}

/// <summary>Card-activation summary carried in the readiness report and approval request.</summary>
public sealed record CardBatchSummary(
    [property: JsonPropertyName("batchId")] string BatchId,
    [property: JsonPropertyName("binReference")] string BinReference,
    [property: JsonPropertyName("eligibleCards")] int EligibleCards,
    [property: JsonPropertyName("ineligibleCards")] int IneligibleCards,
    [property: JsonPropertyName("fundingSourceReference")] string FundingSourceReference,
    [property: JsonPropertyName("maxAuthorizedExposure")] decimal MaxAuthorizedExposure,
    [property: JsonPropertyName("exposureCurrency")] string ExposureCurrency);

/// <summary>Immutable readiness report. <see cref="ReportSha256"/> covers every other field.</summary>
public sealed record GateReadinessReport
{
    [JsonPropertyName("reportId")] public Guid ReportId { get; init; }
    [JsonPropertyName("gateKind")] public string GateKind { get; init; } = string.Empty;
    [JsonPropertyName("trigger")] public string Trigger { get; init; } = string.Empty;
    [JsonPropertyName("programId")] public string ProgramId { get; init; } = string.Empty;
    [JsonPropertyName("status")] public string Status { get; init; } = GateReadinessStatuses.Blocked;
    [JsonPropertyName("requirements")] public IReadOnlyList<GateRequirementResult> Requirements { get; init; } = Array.Empty<GateRequirementResult>();
    [JsonPropertyName("blockers")] public IReadOnlyList<string> Blockers { get; init; } = Array.Empty<string>();
    [JsonPropertyName("configurationId")] public string? ConfigurationId { get; init; }
    [JsonPropertyName("binReference")] public string? BinReference { get; init; }
    [JsonPropertyName("configurationVersion")] public string? ConfigurationVersion { get; init; }
    [JsonPropertyName("configurationSha256")] public string? ConfigurationSha256 { get; init; }
    [JsonPropertyName("approvedChangeScope")] public IReadOnlyList<string> ApprovedChangeScope { get; init; } = Array.Empty<string>();
    [JsonPropertyName("scopeBindingSha256")] public string? ScopeBindingSha256 { get; init; }
    [JsonPropertyName("cardBatch")] public CardBatchSummary? CardBatch { get; init; }
    [JsonPropertyName("evaluatedAtUtc")] public DateTime EvaluatedAtUtc { get; init; }
    [JsonPropertyName("correlationId")] public Guid CorrelationId { get; init; }
    [JsonPropertyName("reportSha256")] public string ReportSha256 { get; init; } = string.Empty;

    [JsonIgnore] public bool IsReady => Status == GateReadinessStatuses.Ready;
}

/// <summary>Approval integrity record (spec §16).</summary>
public sealed class ApprovalIntegrityRecord
{
    [JsonPropertyName("approvalReference")] public string? ApprovalReference { get; init; }
    [JsonPropertyName("approvalType")] public string ApprovalType { get; init; } = string.Empty;
    [JsonPropertyName("requestedBy")] public string? RequestedBy { get; init; }
    [JsonPropertyName("authorizedApprover")] public string AuthorizedApprover { get; init; } = string.Empty;
    [JsonPropertyName("configurationId")] public string? ConfigurationId { get; init; }
    [JsonPropertyName("configurationSha256")] public string? ConfigurationSha256 { get; init; }
    [JsonPropertyName("environment")] public string? Environment { get; init; }
    [JsonPropertyName("createdAtUtc")] public DateTime? CreatedAtUtc { get; init; }
    [JsonPropertyName("expiresAtUtc")] public DateTime? ExpiresAtUtc { get; init; }
    [JsonPropertyName("decision")] public string? Decision { get; init; }
    [JsonPropertyName("decidedAtUtc")] public DateTime? DecidedAtUtc { get; init; }
    [JsonPropertyName("correlationId")] public Guid? CorrelationId { get; init; }
    [JsonPropertyName("auditReceipt")] public string? AuditReceipt { get; init; }
    [JsonPropertyName("auditChainValid")] public bool? AuditChainValid { get; init; }
}

/// <summary>Evidence completeness counts — passed versus mandatory requirements.</summary>
public sealed record EvidenceCompleteness(
    [property: JsonPropertyName("passed")] int Passed,
    [property: JsonPropertyName("mandatory")] int Mandatory,
    [property: JsonPropertyName("complete")] bool Complete);

/// <summary>One approval panel on the dashboard (spec §17).</summary>
public sealed class GateApprovalPanel
{
    [JsonPropertyName("title")] public string Title { get; init; } = string.Empty;
    [JsonPropertyName("gateKind")] public string GateKind { get; init; } = string.Empty;
    [JsonPropertyName("programId")] public string ProgramId { get; init; } = string.Empty;
    [JsonPropertyName("readinessStatus")] public string ReadinessStatus { get; init; } = GateReadinessStatuses.NotEvaluated;
    [JsonPropertyName("approvalStatus")] public string ApprovalStatus { get; init; } = GateApprovalStates.NotRequested;
    [JsonPropertyName("approvalStatusReason")] public string? ApprovalStatusReason { get; init; }
    [JsonPropertyName("assignedApprover")] public string AssignedApprover { get; init; } = string.Empty;
    [JsonPropertyName("approvalReference")] public string? ApprovalReference { get; init; }
    [JsonPropertyName("requestTimestampUtc")] public DateTime? RequestTimestampUtc { get; init; }
    [JsonPropertyName("expiryTimestampUtc")] public DateTime? ExpiryTimestampUtc { get; init; }
    [JsonPropertyName("evidenceCompleteness")] public EvidenceCompleteness EvidenceCompleteness { get; init; } = new(0, 0, false);
    [JsonPropertyName("executionEligible")] public bool ExecutionEligible { get; init; }
    [JsonPropertyName("executionBlockers")] public IReadOnlyList<string> ExecutionBlockers { get; init; } = Array.Empty<string>();
    [JsonPropertyName("executionState")] public string ExecutionState { get; init; } = GateExecutionStates.NotExecuted;
    [JsonPropertyName("productionStatus")] public string ProductionStatus { get; init; } = string.Empty;
    [JsonPropertyName("productionReceipt")] public string? ProductionReceipt { get; init; }
    [JsonPropertyName("teamsDeepLink")] public string? TeamsDeepLink { get; init; }
    [JsonPropertyName("approvalIntegrity")] public ApprovalIntegrityRecord? ApprovalIntegrity { get; init; }
    [JsonPropertyName("controls")] public IReadOnlyList<string> Controls { get; init; } = Array.Empty<string>();
}

/// <summary>Approval dashboard with both prominent panels.</summary>
public sealed class CardProgramApprovalDashboard
{
    [JsonPropertyName("programId")] public string ProgramId { get; init; } = string.Empty;
    [JsonPropertyName("generatedAtUtc")] public DateTime GeneratedAtUtc { get; init; }
    [JsonPropertyName("binGoLive")] public GateApprovalPanel BinGoLive { get; init; } = new();
    [JsonPropertyName("cardActivation")] public GateApprovalPanel CardActivation { get; init; } = new();
}

/// <summary>Stored readiness report plus integrity verification.</summary>
public sealed class GateEvidenceView
{
    [JsonPropertyName("gateKind")] public string GateKind { get; init; } = string.Empty;
    [JsonPropertyName("programId")] public string ProgramId { get; init; } = string.Empty;
    [JsonPropertyName("report")] public GateReadinessReport? Report { get; init; }
    [JsonPropertyName("reportIntegrityValid")] public bool ReportIntegrityValid { get; init; }
}

/// <summary>Gate audit trail — the M365 approval hash chain.</summary>
public sealed class GateAuditView
{
    [JsonPropertyName("gateKind")] public string GateKind { get; init; } = string.Empty;
    [JsonPropertyName("programId")] public string ProgramId { get; init; } = string.Empty;
    [JsonPropertyName("approvalReference")] public string? ApprovalReference { get; init; }
    [JsonPropertyName("chainValid")] public bool? ChainValid { get; init; }
    [JsonPropertyName("events")] public IReadOnlyList<KoreNet.Shared.Teams.Interfaces.M365ApprovalAuditEventDto> Events { get; init; }
        = Array.Empty<KoreNet.Shared.Teams.Interfaces.M365ApprovalAuditEventDto>();
}

/// <summary>Outcome for one card in an activation run.</summary>
public sealed class CardActivationOutcome
{
    [JsonPropertyName("cardReference")] public string CardReference { get; set; } = string.Empty;
    [JsonPropertyName("status")] public string Status { get; set; } = string.Empty;
    [JsonPropertyName("idempotencyKey")] public string IdempotencyKey { get; set; } = string.Empty;
    [JsonPropertyName("approvalReference")] public string? ApprovalReference { get; set; }
    [JsonPropertyName("processorReference")] public string? ProcessorReference { get; set; }
    [JsonPropertyName("receiptId")] public string? ReceiptId { get; set; }
    [JsonPropertyName("failureCode")] public string? FailureCode { get; set; }
    [JsonPropertyName("detail")] public string? Detail { get; set; }
    [JsonPropertyName("updatedAtUtc")] public DateTime UpdatedAtUtc { get; set; }
}

public static class CardActivationOutcomeStatuses
{
    public const string Activated = "ACTIVATED";
    public const string Unverified = "UNVERIFIED";
    public const string Failed = "FAILED";
    public const string OutcomeUnknown = "OUTCOME_UNKNOWN";
    public const string NotEligible = "NOT_ELIGIBLE";
}

/// <summary>Result of an execution attempt.</summary>
public sealed class GateExecutionResult
{
    [JsonPropertyName("gateKind")] public string GateKind { get; init; } = string.Empty;
    [JsonPropertyName("programId")] public string ProgramId { get; init; } = string.Empty;
    [JsonPropertyName("executed")] public bool Executed { get; init; }
    [JsonPropertyName("refused")] public bool Refused { get; init; }
    [JsonPropertyName("blockers")] public IReadOnlyList<string> Blockers { get; init; } = Array.Empty<string>();
    [JsonPropertyName("executionState")] public string ExecutionState { get; init; } = GateExecutionStates.NotExecuted;
    [JsonPropertyName("productionStatus")] public string ProductionStatus { get; init; } = string.Empty;
    [JsonPropertyName("approvalReference")] public string? ApprovalReference { get; init; }
    [JsonPropertyName("productionReceipt")] public ProductionExecutionReceipt? ProductionReceipt { get; init; }
    [JsonPropertyName("cardOutcomes")] public IReadOnlyList<CardActivationOutcome> CardOutcomes { get; init; } = Array.Empty<CardActivationOutcome>();
    [JsonPropertyName("correlationId")] public Guid CorrelationId { get; init; }
}

/// <summary>Result of one automated workflow pass (spec §18).</summary>
public sealed class GateWorkflowAdvanceResult
{
    [JsonPropertyName("programId")] public string ProgramId { get; init; } = string.Empty;
    [JsonPropertyName("steps")] public IReadOnlyList<string> Steps { get; init; } = Array.Empty<string>();
    [JsonPropertyName("dashboard")] public CardProgramApprovalDashboard? Dashboard { get; init; }
    [JsonPropertyName("correlationId")] public Guid CorrelationId { get; init; }
}
