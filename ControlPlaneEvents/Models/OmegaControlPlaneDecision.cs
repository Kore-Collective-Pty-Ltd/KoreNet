using System.Text.Json.Serialization;

namespace ControlPlaneEvents.Models;

public enum OmegaControlPlaneNode
{
    KoreNet,
    Omega,
    Krpt,
    LogicApps,
    Sentinel,
    Frontliners,
    SettlementTruth,
    Reconciliation,
    Audit,
    Governance
}

public enum OmegaControlPlaneNodeStatus
{
    Verified,
    Blocked,
    NotReached
}

public sealed record OmegaControlPlaneNodeReceipt(
    [property: JsonPropertyName("node")] OmegaControlPlaneNode Node,
    [property: JsonPropertyName("status")] OmegaControlPlaneNodeStatus Status,
    [property: JsonPropertyName("evidence_refs")] IReadOnlyList<string> EvidenceRefs);

public sealed record OmegaControlPlaneDecision(
    [property: JsonPropertyName("command_id")] string CommandId,
    [property: JsonPropertyName("actor_id")] string ActorId,
    [property: JsonPropertyName("accepted")] bool Accepted,
    [property: JsonPropertyName("decision")] string Decision,
    [property: JsonPropertyName("decision_reason")] string DecisionReason,
    [property: JsonPropertyName("payload_hash")] string PayloadHash,
    [property: JsonPropertyName("audit_id")] string AuditId,
    [property: JsonPropertyName("truth_state")] string TruthState,
    [property: JsonPropertyName("failed_stage")] string? FailedStage,
    [property: JsonPropertyName("nodes")] IReadOnlyList<OmegaControlPlaneNodeReceipt> Nodes);