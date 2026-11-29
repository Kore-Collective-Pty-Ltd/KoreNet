using KoreNet.Ksscp.Events;

namespace KoreNet.Qgm.Events;

/// <summary>
/// Canonical KRPT event type names for the QGM Infinity domain (spec §60–§61).
/// Names are uppercase per config/krpt/canonical-trigger-catalog.schema.json and
/// registered in the QGM domain of config/krpt/canonical-trigger-catalog.json.
/// Events are emitted through the shared <see cref="IKsscpEventSink"/> pipeline so
/// hosts bridge QGM events to EventBus/Service Bus/Teams exactly like KSSCP events.
/// Every emission carries correlationId/timestampUtc; all handlers are required to
/// be idempotent.
/// </summary>
public static class QgmKrptEvents
{
    public const string KoreIdCreated = "KRPT.KOREID.CREATED";
    public const string KoreIdFacetRegistered = "KRPT.KOREID.FACET_REGISTERED";
    public const string KoreIdFacetRevoked = "KRPT.KOREID.FACET_REVOKED";

    public const string PassportAccessRequested = "KRPT.PASSPORT.ACCESS_REQUESTED";
    public const string PassportAccessGranted = "KRPT.PASSPORT.ACCESS_GRANTED";
    public const string PassportAccessDenied = "KRPT.PASSPORT.ACCESS_DENIED";
    public const string PassportDisclosurePerformed = "KRPT.PASSPORT.DISCLOSURE_PERFORMED";

    public const string GenesisCreated = "KRPT.GENESIS_RECORD.CREATED";
    public const string GenesisTransformationRecorded = "KRPT.GENESIS_RECORD.TRANSFORMATION_RECORDED";

    public const string EntanglementCreated = "KRPT.ENTANGLEMENT.CREATED";
    public const string EntanglementObserved = "KRPT.ENTANGLEMENT.OBSERVED";
    public const string EntanglementChanged = "KRPT.ENTANGLEMENT.CHANGED";
    public const string EntanglementRevoked = "KRPT.ENTANGLEMENT.REVOKED";
    public const string EntanglementAnomaly = "KRPT.ENTANGLEMENT.ANOMALY";

    public const string PresenceDetected = "KRPT.PRESENCE.DETECTED";
    public const string PresenceChanged = "KRPT.PRESENCE.CHANGED";
    public const string PresenceLost = "KRPT.PRESENCE.LOST";

    public const string ObservationStarted = "KRPT.OBSERVATION.STARTED";
    public const string ObservationCompleted = "KRPT.OBSERVATION.COMPLETED";
    public const string ObservationContradicted = "KRPT.OBSERVATION.CONTRADICTED";

    public const string AwarenessContextChanged = "KRPT.AWARENESS.CONTEXT_CHANGED";

    public const string UnificationStarted = "KRPT.UNIFICATION.STARTED";
    public const string UnificationCompleted = "KRPT.UNIFICATION.COMPLETED";

    public const string ConvergenceConverged = "KRPT.CONVERGENCE.CONVERGED";
    public const string ConvergencePartial = "KRPT.CONVERGENCE.PARTIAL";
    public const string ConvergenceDivergent = "KRPT.CONVERGENCE.DIVERGENT";
    public const string ConvergenceContradicted = "KRPT.CONVERGENCE.CONTRADICTED";
    public const string ConvergenceStale = "KRPT.CONVERGENCE.STALE";
    public const string ConvergenceReobserve = "KRPT.CONVERGENCE.REOBSERVE";
    public const string ConvergenceReattest = "KRPT.CONVERGENCE.REATTEST";

    public const string CognitionPatternDetected = "KRPT.COGNITION.PATTERN_DETECTED";
    public const string CognitionAnomalyDetected = "KRPT.COGNITION.ANOMALY_DETECTED";
    public const string CognitionEvidenceGapDetected = "KRPT.COGNITION.EVIDENCE_GAP_DETECTED";
    public const string CognitionRouteRecommendation = "KRPT.COGNITION.ROUTE_RECOMMENDATION";
    public const string CognitionPolicyRecommendation = "KRPT.COGNITION.POLICY_RECOMMENDATION";
}
