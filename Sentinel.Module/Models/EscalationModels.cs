using Sentinel.Module.Enums;

namespace Sentinel.Module.Models;

/// <summary>
/// Request to create an escalation task.
/// </summary>
public class CreateEscalationTaskRequest
{
    /// <summary>Transaction ID</summary>
    public Guid TransactionId { get; set; }

    /// <summary>Type of escalation task</summary>
    public EscalationTaskType TaskType { get; set; }

    /// <summary>Severity of the escalation</summary>
    public Severity Severity { get; set; }

    /// <summary>Escalation tier</summary>
    public int EscalationTier { get; set; }

    /// <summary>Task description</summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>When the task is due</summary>
    public DateTime? DueByUtc { get; set; }

    /// <summary>Assigned owner</summary>
    public string? AssignedTo { get; set; }

    /// <summary>Target entity (bank/provider name)</summary>
    public string? TargetEntity { get; set; }

    /// <summary>Target contact email</summary>
    public string? TargetContactEmail { get; set; }

    /// <summary>Trigger evidence ID</summary>
    public Guid? TriggerEvidenceId { get; set; }

    /// <summary>Trigger expected evidence ID</summary>
    public Guid? TriggerExpectedEvidenceId { get; set; }

    /// <summary>Whether human approval is required</summary>
    public bool RequiresApproval { get; set; }

    /// <summary>Correlation ID</summary>
    public Guid CorrelationId { get; set; }
}

/// <summary>
/// Result of escalation task processing.
/// </summary>
public class EscalationTaskResult
{
    /// <summary>Task ID</summary>
    public Guid TaskId { get; set; }

    /// <summary>Whether processing was successful</summary>
    public bool Success { get; set; }

    /// <summary>New task status</summary>
    public EscalationTaskStatus NewStatus { get; set; }

    /// <summary>Error message if failed</summary>
    public string? ErrorMessage { get; set; }

    /// <summary>Generated incident pack ID if applicable</summary>
    public Guid? IncidentPackId { get; set; }
}

/// <summary>
/// Result of escalation tier change.
/// </summary>
public class EscalationResult
{
    /// <summary>Whether escalation was successful</summary>
    public bool Success { get; set; }

    /// <summary>Previous escalation tier</summary>
    public int PreviousTier { get; set; }

    /// <summary>New escalation tier</summary>
    public int NewTier { get; set; }

    /// <summary>Created escalation task ID</summary>
    public Guid? TaskId { get; set; }

    /// <summary>Sentinel event ID</summary>
    public Guid? EventId { get; set; }

    /// <summary>Error message if failed</summary>
    public string? ErrorMessage { get; set; }

    /// <summary>Whether human gate is required for next tier</summary>
    public bool HumanGateRequired { get; set; }
}

/// <summary>
/// Configuration for an escalation tier.
/// </summary>
public class EscalationTierConfig
{
    /// <summary>Tier number (0-5)</summary>
    public int Tier { get; set; }

    /// <summary>Tier name</summary>
    public string Name { get; set; } = string.Empty;

    /// <summary>Tier description</summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>SLA duration in hours</summary>
    public int SlaHours { get; set; }

    /// <summary>Whether this tier is auto-triggered</summary>
    public bool AutoTriggered { get; set; }

    /// <summary>Whether human gate is required</summary>
    public bool HumanGateRequired { get; set; }

    /// <summary>Required actor for human gate</summary>
    public string? RequiredActor { get; set; }

    /// <summary>Actions to take at this tier</summary>
    public List<string> Actions { get; set; } = new();

    /// <summary>Tone for communications</summary>
    public string Tone { get; set; } = "neutral_technical";
}

/// <summary>
/// Static escalation tier configurations.
/// Per KoreNet Sentinel 6-tier escalation system.
/// </summary>
public static class EscalationTierConfigs
{
    /// <summary>Get tier configuration by tier number.</summary>
    public static EscalationTierConfig GetConfig(int tier)
    {
        return tier switch
        {
            0 => Tier0Observation,
            1 => Tier1TechnicalNudge,
            2 => Tier2OperationsEscalation,
            3 => Tier3ComplianceNotice,
            4 => Tier4ExecutiveNotice,
            5 => Tier5RegulatoryReadiness,
            _ => Tier0Observation
        };
    }

    /// <summary>Tier 0: OBSERVATION</summary>
    public static EscalationTierConfig Tier0Observation => new()
    {
        Tier = 0,
        Name = "OBSERVATION",
        Description = "Auto-triggered when posted_internal AND external_ack_missing",
        SlaHours = 24,
        AutoTriggered = true,
        HumanGateRequired = false,
        Actions = new List<string> { "start_ack_timer", "correlate_ids", "passive_poll_external" },
        Tone = "neutral_technical"
    };

    /// <summary>Tier 1: TECHNICAL_NUDGE</summary>
    public static EscalationTierConfig Tier1TechnicalNudge => new()
    {
        Tier = 1,
        Name = "TECHNICAL_NUDGE",
        Description = "Auto-triggered on SLA breach from Tier 0",
        SlaHours = 48,
        AutoTriggered = true,
        HumanGateRequired = false,
        Actions = new List<string> { "generate_technical_inquiry_pack", "notify_ops_light" },
        Tone = "neutral_technical"
    };

    /// <summary>Tier 2: OPERATIONS_ESCALATION</summary>
    public static EscalationTierConfig Tier2OperationsEscalation => new()
    {
        Tier = 2,
        Name = "OPERATIONS_ESCALATION",
        Description = "Auto-triggered on repeated non-response",
        SlaHours = 72,
        AutoTriggered = true,
        HumanGateRequired = false,
        Actions = new List<string> { "compile_ops_evidence_pack", "request_block_classification" },
        Tone = "formal_inquiry"
    };

    /// <summary>Tier 3: COMPLIANCE_NOTICE</summary>
    public static EscalationTierConfig Tier3ComplianceNotice => new()
    {
        Tier = 3,
        Name = "COMPLIANCE_NOTICE",
        Description = "Auto-triggered on unexplained non-response",
        SlaHours = 120,
        AutoTriggered = true,
        HumanGateRequired = false,
        Actions = new List<string> { "generate_compliance_notice", "log_for_audit" },
        Tone = "formal_record"
    };

    /// <summary>Tier 4: EXECUTIVE_NOTICE</summary>
    public static EscalationTierConfig Tier4ExecutiveNotice => new()
    {
        Tier = 4,
        Name = "EXECUTIVE_NOTICE",
        Description = "Auto-triggered on prolonged non-response",
        SlaHours = 168,
        AutoTriggered = true,
        HumanGateRequired = false,
        Actions = new List<string> { "generate_executive_brief", "notify_executive_channel" },
        Tone = "executive_factual"
    };

    /// <summary>Tier 5: REGULATORY_READINESS</summary>
    public static EscalationTierConfig Tier5RegulatoryReadiness => new()
    {
        Tier = 5,
        Name = "REGULATORY_READINESS",
        Description = "NOT auto - requires human_gate_required=true. Triggered on material_obstruction",
        SlaHours = 0, // No auto-SLA, manual only
        AutoTriggered = false,
        HumanGateRequired = true,
        RequiredActor = "bryan@korenet.cloud",
        Actions = new List<string> { "assemble_regulatory_pack", "freeze_replay_actions" },
        Tone = "regulatory_formal"
    };
}
