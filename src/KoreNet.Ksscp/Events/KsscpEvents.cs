namespace KoreNet.Ksscp.Events;

/// <summary>
/// Canonical KRPT event type names for the KSSCP domain (spec §48).
/// Names are uppercase per config/krpt/canonical-trigger-catalog.schema.json.
/// </summary>
public static class KrptEvents
{
    public const string ConstitutionPolicyValidated = "KRPT.CONSTITUTION.POLICY_VALIDATED";
    public const string ConstitutionPolicyRejected = "KRPT.CONSTITUTION.POLICY_REJECTED";
    public const string SovereigntyBoundaryValidated = "KRPT.SOVEREIGNTY.BOUNDARY_VALIDATED";
    public const string SovereigntyBoundaryViolation = "KRPT.SOVEREIGNTY.BOUNDARY_VIOLATION";

    public const string GovernanceMandateIssued = "KRPT.GOVERNANCE.MANDATE_ISSUED";
    public const string GovernanceMandateRevoked = "KRPT.GOVERNANCE.MANDATE_REVOKED";
    public const string GovernanceDelegationIssued = "KRPT.GOVERNANCE.DELEGATION_ISSUED";
    public const string GovernanceDelegationRevoked = "KRPT.GOVERNANCE.DELEGATION_REVOKED";

    public const string TrustHandshakeRequested = "KRPT.TRUST.HANDSHAKE_REQUESTED";
    public const string TrustHandshakeCompleted = "KRPT.TRUST.HANDSHAKE_COMPLETED";
    public const string TrustHandshakeFailed = "KRPT.TRUST.HANDSHAKE_FAILED";
    public const string TrustCertificateExpiring = "KRPT.TRUST.CERTIFICATE_EXPIRING";
    public const string TrustCertificateRevoked = "KRPT.TRUST.CERTIFICATE_REVOKED";
    public const string TrustWhitelistChanged = "KRPT.TRUST.WHITELIST_CHANGED";
    public const string TrustTenantPaired = "KRPT.TRUST.TENANT_PAIRED";
    public const string TrustNodePaired = "KRPT.TRUST.NODE_PAIRED";

    public const string CommsDispatched = "KRPT.COMMS.DISPATCHED";
    public const string CommsDelivered = "KRPT.COMMS.DELIVERED";
    public const string CommsConsumed = "KRPT.COMMS.CONSUMED";
    public const string CommsViewed = "KRPT.COMMS.VIEWED";
    public const string CommsAcknowledged = "KRPT.COMMS.ACKNOWLEDGED";
    public const string CommsFailed = "KRPT.COMMS.FAILED";

    public const string PaymentCreated = "KRPT.PAYMENT.CREATED";
    public const string PaymentAuthorized = "KRPT.PAYMENT.AUTHORIZED";
    public const string PaymentSourceFundsProven = "KRPT.PAYMENT.SOURCE_FUNDS_PROVEN";
    public const string PaymentSourceDebited = "KRPT.PAYMENT.SOURCE_DEBITED";
    public const string PaymentRailReleased = "KRPT.PAYMENT.RAIL_RELEASED";
    public const string PaymentTransportAcknowledged = "KRPT.PAYMENT.TRANSPORT_ACKNOWLEDGED";
    public const string PaymentDestinationReceived = "KRPT.PAYMENT.DESTINATION_RECEIVED";
    public const string PaymentBankAccepted = "KRPT.PAYMENT.BANK_ACCEPTED";
    public const string PaymentLedgerObserved = "KRPT.PAYMENT.LEDGER_OBSERVED";
    public const string PaymentCorePosted = "KRPT.PAYMENT.CORE_POSTED";
    public const string PaymentBeneficiaryCredited = "KRPT.PAYMENT.BENEFICIARY_CREDITED";
    public const string PaymentSettlementObserved = "KRPT.PAYMENT.SETTLEMENT_OBSERVED";
    public const string PaymentNostroConfirmed = "KRPT.PAYMENT.NOSTRO_CONFIRMED";
    public const string PaymentReconciled = "KRPT.PAYMENT.RECONCILED";
    public const string PaymentFinalityCandidate = "KRPT.PAYMENT.FINALITY_CANDIDATE";
    public const string PaymentFinal = "KRPT.PAYMENT.FINAL";
    public const string PaymentReversed = "KRPT.PAYMENT.REVERSED";

    public const string PaymentSuspenseDetected = "KRPT.PAYMENT.SUSPENSE_DETECTED";
    public const string PaymentNostroBreak = "KRPT.PAYMENT.NOSTRO_BREAK";
    public const string PaymentLedgerMismatch = "KRPT.PAYMENT.LEDGER_MISMATCH";
    public const string PaymentStatementMismatch = "KRPT.PAYMENT.STATEMENT_MISMATCH";
    public const string PaymentSettlementMismatch = "KRPT.PAYMENT.SETTLEMENT_MISMATCH";
    public const string PaymentTimeout = "KRPT.PAYMENT.TIMEOUT";
    public const string PaymentDuplicate = "KRPT.PAYMENT.DUPLICATE";
    public const string PaymentReturned = "KRPT.PAYMENT.RETURNED";
    public const string PaymentRecalled = "KRPT.PAYMENT.RECALLED";

    /// <summary>Finality evidence appended to the evidence graph.</summary>
    public const string TruthEvidenceAppended = "KRPT.TRUTH.EVIDENCE_APPENDED";
    /// <summary>A contradiction between evidence items was detected.</summary>
    public const string TruthContradictionDetected = "KRPT.TRUTH.CONTRADICTION_DETECTED";
    /// <summary>A finality certificate was issued.</summary>
    public const string TruthFinalityCertificateIssued = "KRPT.TRUTH.FINALITY_CERTIFICATE_ISSUED";
}

/// <summary>
/// A KSSCP event. Every guardrail decision, handshake result, registry mutation and
/// finality verdict emits one of these — nothing in the control plane is silent.
/// </summary>
public sealed record KsscpEvent
{
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public string? CausationId { get; init; }
    public required DateTimeOffset TimestampUtc { get; init; }
    public IReadOnlyDictionary<string, string> Attributes { get; init; } =
        new Dictionary<string, string>();
}

/// <summary>
/// Sink for KSSCP events. The host bridges this to Service Bus / EventBus and Teams
/// routing; tests use <see cref="InMemoryKsscpEventSink"/>. Construction of a KSSCP
/// engine without a sink is rejected — silent operation is not permitted.
/// </summary>
public interface IKsscpEventSink
{
    ValueTask EmitAsync(KsscpEvent evt, CancellationToken ct = default);
}

/// <summary>In-memory sink for tests and local diagnostics.</summary>
public sealed class InMemoryKsscpEventSink : IKsscpEventSink
{
    private readonly List<KsscpEvent> _events = new();
    private readonly object _gate = new();

    public IReadOnlyList<KsscpEvent> Events
    {
        get { lock (_gate) return _events.ToArray(); }
    }

    public ValueTask EmitAsync(KsscpEvent evt, CancellationToken ct = default)
    {
        lock (_gate) _events.Add(evt);
        return ValueTask.CompletedTask;
    }
}
