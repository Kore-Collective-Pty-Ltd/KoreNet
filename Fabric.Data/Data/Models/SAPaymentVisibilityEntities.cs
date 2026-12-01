// Migrated from KoreNet.SAPaymentVisibility.Module/Models/SAPaymentVisibilityModels.cs
// into the shared Fabric store. The original namespace is intentionally preserved
// so the module's services, controller, interceptor and telemetry keep compiling
// unchanged (resolved transitively via Common.Fabric -> Fabric.Data).
#nullable enable

using System;
using System.Text.Json.Serialization;

namespace KoreNet.SAPaymentVisibility.Module.Models;

[JsonConverter(typeof(JsonStringEnumConverter))]
public enum SAPaymentState
{
    INITIATED,
    SUBMITTED_TO_RAIL,
    ACKNOWLEDGED,
    CLEARING,
    COMPLIANCE_HELD,
    HOLD_RELEASED,
    SETTLED,
    POSTED,
    RECONCILED,
    RETURNED,
    FAILED,
    SUSPENDED
}

[JsonConverter(typeof(JsonStringEnumConverter))]
public enum PasaRailType
{
    SAMOS,
    EFT,
    RTC,
    PAYSHAP,
    SASWITCH
}

[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ComplianceHoldType
{
    FIC_SECTION_29,
    FIC_SECTION_29A,
    SARB_DIRECTIVE,
    AML_SCREENING,
    PEP_MATCH,
    OFAC_SDN,
    SANCTIONS_MATCH,
    FRAUD_SUSPECTED,
    SOURCE_OF_FUNDS,
    BENEFICIAL_OWNERSHIP,
    THRESHOLD_BREACH,
    MANUAL_OPS_REVIEW
}

[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ReturnReasonCategory
{
    INSUFFICIENT_FUNDS,
    ACCOUNT_CLOSED,
    ACCOUNT_NOT_FOUND,
    PAYMENT_STOPPED,
    REFER_TO_DRAWER,
    BENEFICIARY_DECEASED,
    TECHNICAL_ERROR,
    COMPLIANCE_REJECT,
    DUPLICATE_PAYMENT,
    AMOUNT_MISMATCH,
    AUTHORITY_REVOKED,
    BANK_SPECIFIC,
    TIMEOUT,
    UNKNOWN
}

public sealed class SAPaymentVisibilityEntry
{
    [JsonPropertyName("id")]
    public long Id { get; set; }

    [JsonPropertyName("kore_id")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("uetr")]
    public string Uetr { get; set; } = string.Empty;

    [JsonPropertyName("correlation_id")]
    public string CorrelationId { get; set; } = string.Empty;

    [JsonPropertyName("state")]
    public SAPaymentState State { get; set; }

    [JsonPropertyName("previous_state")]
    public SAPaymentState? PreviousState { get; set; }

    [JsonPropertyName("rail")]
    public PasaRailType Rail { get; set; }

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "ZAR";

    [JsonPropertyName("source_bank_swift")]
    public string SourceBankSwift { get; set; } = string.Empty;

    [JsonPropertyName("source_account")]
    public string SourceAccount { get; set; } = string.Empty;

    [JsonPropertyName("beneficiary_bank_swift")]
    public string BeneficiaryBankSwift { get; set; } = string.Empty;

    [JsonPropertyName("beneficiary_account")]
    public string BeneficiaryAccount { get; set; } = string.Empty;

    [JsonPropertyName("beneficiary_name")]
    public string BeneficiaryName { get; set; } = string.Empty;

    [JsonPropertyName("value_date")]
    public DateOnly ValueDate { get; set; }

    [JsonPropertyName("value_date_validated")]
    public bool ValueDateValidated { get; set; }

    [JsonPropertyName("rail_reference")]
    public string? RailReference { get; set; }

    [JsonPropertyName("samos_reference")]
    public string? SamosReference { get; set; }

    [JsonPropertyName("settlement_confirmed_at")]
    public DateTime? SettlementConfirmedAt { get; set; }

    [JsonPropertyName("ledger_posted_at")]
    public DateTime? LedgerPostedAt { get; set; }

    [JsonPropertyName("ledger_hash")]
    public string? LedgerHash { get; set; }

    [JsonPropertyName("debit_credit_balanced")]
    public bool? DebitCreditBalanced { get; set; }

    [JsonPropertyName("channel_synced")]
    public bool? ChannelSynced { get; set; }

    [JsonPropertyName("compliance_hold_type")]
    public ComplianceHoldType? ComplianceHoldType { get; set; }

    [JsonPropertyName("compliance_hold_at")]
    public DateTime? ComplianceHoldAt { get; set; }

    [JsonPropertyName("compliance_hold_released_at")]
    public DateTime? ComplianceHoldReleasedAt { get; set; }

    [JsonPropertyName("compliance_hold_released_by")]
    public string? ComplianceHoldReleasedBy { get; set; }

    [JsonPropertyName("return_reason_code")]
    public string? ReturnReasonCode { get; set; }

    [JsonPropertyName("return_reason_category")]
    public ReturnReasonCategory? ReturnReasonCategory { get; set; }

    [JsonPropertyName("return_reason_description")]
    public string? ReturnReasonDescription { get; set; }

    [JsonPropertyName("suspense_detected")]
    public bool SuspenseDetected { get; set; }

    [JsonPropertyName("suspense_account_id")]
    public string? SuspenseAccountId { get; set; }

    [JsonPropertyName("reconciled_at")]
    public DateTime? ReconciledAt { get; set; }

    [JsonPropertyName("audit_hash_chain")]
    public string AuditHashChain { get; set; } = string.Empty;

    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

public sealed class SAPaymentStateTransition
{
    [JsonPropertyName("id")]
    public long Id { get; set; }

    [JsonPropertyName("visibility_entry_id")]
    public long VisibilityEntryId { get; set; }

    [JsonPropertyName("kore_id")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("from_state")]
    public SAPaymentState FromState { get; set; }

    [JsonPropertyName("to_state")]
    public SAPaymentState ToState { get; set; }

    [JsonPropertyName("trigger")]
    public string Trigger { get; set; } = string.Empty;

    [JsonPropertyName("metadata_json")]
    public string MetadataJson { get; set; } = "{}";

    [JsonPropertyName("audit_hash")]
    public string AuditHash { get; set; } = string.Empty;

    [JsonPropertyName("previous_audit_hash")]
    public string PreviousAuditHash { get; set; } = string.Empty;

    [JsonPropertyName("transitioned_at")]
    public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;

    public SAPaymentVisibilityEntry? VisibilityEntry { get; set; }
}

public sealed class SAPaymentAuditRecord
{
    [JsonPropertyName("id")]
    public long Id { get; set; }

    [JsonPropertyName("kore_id")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("event_type")]
    public string EventType { get; set; } = string.Empty;

    [JsonPropertyName("event_data_json")]
    public string EventDataJson { get; set; } = "{}";

    [JsonPropertyName("hash")]
    public string Hash { get; set; } = string.Empty;

    [JsonPropertyName("previous_hash")]
    public string PreviousHash { get; set; } = string.Empty;

    [JsonPropertyName("blob_uri")]
    public string? BlobUri { get; set; }

    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public sealed class BankservAfricaReturnCode
{
    public string Code { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public ReturnReasonCategory Category { get; set; }
    public bool IsRetriable { get; set; }
    public int? RetryDelayMinutes { get; set; }
}

public sealed class SamosReconciliationRecord
{
    [JsonPropertyName("id")]
    public long Id { get; set; }

    [JsonPropertyName("kore_id")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("samos_reference")]
    public string SamosReference { get; set; } = string.Empty;

    [JsonPropertyName("sarb_daily_report_reference")]
    public string? SarbDailyReportReference { get; set; }

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "ZAR";

    [JsonPropertyName("settlement_date")]
    public DateOnly SettlementDate { get; set; }

    [JsonPropertyName("matched")]
    public bool Matched { get; set; }

    [JsonPropertyName("amount_discrepancy")]
    public decimal? AmountDiscrepancy { get; set; }

    [JsonPropertyName("reconciled_at")]
    public DateTime? ReconciledAt { get; set; }

    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public sealed class SuspenseDetectionRecord
{
    [JsonPropertyName("id")]
    public long Id { get; set; }

    [JsonPropertyName("kore_id")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("suspense_account_id")]
    public string SuspenseAccountId { get; set; } = string.Empty;

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "ZAR";

    [JsonPropertyName("reason")]
    public string Reason { get; set; } = string.Empty;

    [JsonPropertyName("detected_at")]
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("resolved_at")]
    public DateTime? ResolvedAt { get; set; }

    [JsonPropertyName("resolution_action")]
    public string? ResolutionAction { get; set; }

    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
