using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Contracts.Enums;

/// <summary>
/// Actor type for Sentinel escalation actions.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ActorType
{
    SYSTEM,
    HUMAN
}

/// <summary>
/// Tier action types for Sentinel escalation workflow.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum TierActionType
{
    ENTER_TIER,
    CLOSE_CASE,
    PREP_TIER5_REGULATORY_PACK,
    MARK_READY_FOR_SUBMISSION,
    ABORT_AND_ROLLBACK
}

/// <summary>
/// Acknowledgment status for transaction cases.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum AckStatus
{
    ACK_RECEIVED,
    ACK_MISSING,
    ACK_PARTIAL,
    ACK_REJECTED
}

/// <summary>
/// Response classification from counterparty.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ResponseClassification
{
    CONFIRMED_DELAY,
    COMPLIANCE_REVIEW,
    UNEXPLAINED_NON_RESPONSE,
    WRITTEN_REFUSAL
}

/// <summary>
/// Materiality level for transaction cases.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum Materiality
{
    LOW,
    MEDIUM,
    HIGH
}

/// <summary>
/// Sentinel workflow states - authoritative state machine definition.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum SentinelState
{
    CASE_OPEN,
    TIER_0_OBSERVATION,
    TIER_1_TECH_NUDGE,
    TIER_2_OPS_ESCALATION,
    TIER_3_COMPLIANCE_NOTICE,
    TIER_4_EXEC_NOTICE,
    TIER_5_REGULATORY_READY_DRAFT,
    READY_FOR_SUBMISSION,
    CLOSED_ACK_RECEIVED,
    CLOSED_WRITTEN_POSITION,
    CLOSED_REMEDIATED,
    ABORTED_ROLLBACK,
    ERROR_REQUIRES_HUMAN
}

/// <summary>
/// Export format for dashboard views.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ExportFormat
{
    PDF,
    CSV
}

/// <summary>
/// Human gate mode for authorization.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum HumanGateMode
{
    SINGLE_STEP
}

/// <summary>
/// Dashboard view names.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum DashboardViewName
{
    OpsCockpit,
    BoardView,
    RegulatorView
}
