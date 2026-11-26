using System.Text.Json.Serialization;

namespace ControlPlaneEvents.Models;

/// <summary>
/// Canonical control-plane event published to the Event Hub fan-out stream and
/// to the authoritative Service Bus topic for every state-changing operation.
/// All fields are mandatory except <see cref="Payload"/> (may be null for audit-only events).
/// </summary>
public sealed record ControlPlaneEvent
{
    /// <summary>Globally unique event ID (UUID v4).</summary>
    [JsonPropertyName("event_id")]
    public string EventId { get; init; } = Guid.NewGuid().ToString("D");

    /// <summary>Correlation ID linking this event to a SovereignEnvelope or parent event.</summary>
    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    /// <summary>Event or command that directly caused this event.</summary>
    [JsonPropertyName("causation_id")]
    public string? CausationId { get; init; }

    /// <summary>Tenant boundary within which this event is valid.</summary>
    [JsonPropertyName("tenant_id")]
    public string? TenantId { get; init; }

    /// <summary>Stable key used by consumers to deduplicate delivery.</summary>
    [JsonPropertyName("idempotency_key")]
    public string? IdempotencyKey { get; init; }

    /// <summary>Schema version for deterministic consumer validation.</summary>
    [JsonPropertyName("schema_version")]
    public int SchemaVersion { get; init; } = 1;

    /// <summary>Event type — see <see cref="ControlPlaneEventTypes"/> for canonical names.</summary>
    [JsonPropertyName("event_type")]
    public required string EventType { get; init; }

    /// <summary>Severity: CRITICAL | HIGH | MEDIUM | LOW | INFO.</summary>
    [JsonPropertyName("severity")]
    public string Severity { get; init; } = "INFO";

    /// <summary>Source service that emitted this event (e.g. "Sentinel", "KorePraetor").</summary>
    [JsonPropertyName("source")]
    public required string Source { get; init; }

    /// <summary>UTC timestamp of event emission.</summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; init; } = DateTimeOffset.UtcNow;

    /// <summary>Optional structured payload — non-sensitive claims only.</summary>
    [JsonPropertyName("payload")]
    public object? Payload { get; init; }

    /// <summary>Evidence references from Sentinel / LICK / OmniView.</summary>
    [JsonPropertyName("evidence_refs")]
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];

    /// <summary>Policy version used to reach the decision.</summary>
    [JsonPropertyName("policy_version")]
    public string? PolicyVersion { get; init; }

    /// <summary>Reference to the authorization evaluated for this decision.</summary>
    [JsonPropertyName("authorization_reference")]
    public string? AuthorizationReference { get; init; }

    /// <summary>Service Bus topic this event should route to.</summary>
    [JsonPropertyName("topic")]
    public required string Topic { get; init; }
}

/// <summary>Canonical event type names — extend here, never as magic strings in call sites.</summary>
public static class ControlPlaneEventTypes
{
    // Sentinel
    public const string HaltIssued = "HALT_ISSUED";
    public const string DriftBreach = "DRIFT_BREACH";
    public const string EnvelopeMissing = "ENVELOPE_MISSING";
    public const string EnvelopeInvalid = "ENVELOPE_INVALID";
    public const string LickRefusedToSign = "LICK_REFUSED_TO_SIGN";
    public const string TriageOscillation = "TRIAGE_OSCILLATION";
    public const string SettlementDispatchFailure = "SETTLEMENT_DISPATCH_FAILURE";
    public const string AckTimeout = "ACK_TIMEOUT";

    // Praetor
    public const string DuressSignalReceived = "DURESS_SIGNAL_RECEIVED";
    public const string AuthorityEnvelopeValidated = "AUTHORITY_ENVELOPE_VALIDATED";
    public const string AuthorityEnvelopeRejected = "AUTHORITY_ENVELOPE_REJECTED";

    // Aegis
    public const string LiquidityStressReceived = "LIQUIDITY_STRESS_RECEIVED";
    public const string TriagePlanEmitted = "TRIAGE_PLAN_EMITTED";
    public const string AegisPlanApproved = "AEGIS_PLAN_APPROVED";

    // Diplomat
    public const string SovereignRequestReceived = "SOVEREIGN_REQUEST_RECEIVED";
    public const string SovereignDecisionIssued = "SOVEREIGN_DECISION_ISSUED";

    // Veritas
    public const string VnoProofEmitted = "VNO_PROOF_EMITTED";
    public const string DivergenceProofEmitted = "DIVERGENCE_PROOF_EMITTED";

    // Orchestrator
    public const string OrchestratorStepBoundary = "ORCHESTRATOR_STEP_BOUNDARY";
    public const string OmegaControlPlaneDecision = "OMEGA_CONTROL_PLANE_DECISION";
    public const string ReconciliationRequested = "RECONCILIATION_REQUESTED";

    // Settlement
    public const string SettlementDispatched = "SETTLEMENT_DISPATCHED";
    public const string SettlementAcknowledged = "SETTLEMENT_ACKNOWLEDGED";
    public const string SettlementFinality = "SETTLEMENT_FINALITY";
    public const string ReconciliationRequested = "RECONCILIATION_REQUESTED";
}

/// <summary>Service Bus topic routing table.</summary>
public static class ControlPlaneTopics
{
    public const string Payment = "korenet-payment-errors";
    public const string Settlement = "korenet-settlement-errors";
    public const string Compliance = "korenet-compliance-errors";
    public const string Infrastructure = "korenet-infrastructure-errors";
    public const string Vault = "korenet-vault-errors";
    public const string ControlPlane = "korenet-control-plane-events";

    public static string ForEventType(string eventType) => eventType switch
    {
        ControlPlaneEventTypes.HaltIssued
            or ControlPlaneEventTypes.DriftBreach
            or ControlPlaneEventTypes.EnvelopeMissing
            or ControlPlaneEventTypes.EnvelopeInvalid
            or ControlPlaneEventTypes.LickRefusedToSign
            or ControlPlaneEventTypes.TriageOscillation => Infrastructure,

        ControlPlaneEventTypes.SettlementDispatchFailure
            or ControlPlaneEventTypes.AckTimeout
            or ControlPlaneEventTypes.SettlementDispatched
            or ControlPlaneEventTypes.SettlementAcknowledged
            or ControlPlaneEventTypes.SettlementFinality
            or ControlPlaneEventTypes.ReconciliationRequested => Settlement,

        _ => ControlPlane
    };
}
