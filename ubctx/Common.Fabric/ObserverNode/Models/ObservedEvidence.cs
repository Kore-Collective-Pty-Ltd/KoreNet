// ObservedEvidence.cs
// Observer Node evidence tier — the immutable observation record.
// The observer NEVER creates evidence: it records observations of externally
// originated facts. Every record carries its asserting Source and a
// ProvenanceClass so an agent self-report can never masquerade as
// independent confirmation.

using System;
using System.Collections.Generic;
using System.Linq;

namespace Common.Fabric.ObserverNode.Models;

/// <summary>
/// The kind of external fact an observation records. Kinds are grouped so
/// corroboration can compare like with like: a statement line does not
/// corroborate a heartbeat, but a clearing status and a settlement status
/// describe the same outcome dimension.
/// </summary>
public enum EvidenceKind
{
    /// <summary>A line on a bank-issued statement (camt.053 / MT940/942).</summary>
    BankStatementLine,

    /// <summary>A payment status message (pacs.002 / MT199 status).</summary>
    PaymentStatusMessage,

    /// <summary>A clearing-system status (e.g. PASA/RTGS clearing outcome).</summary>
    ClearingStatus,

    /// <summary>A settlement-system status (finality, settlement, reversal).</summary>
    SettlementStatus,

    /// <summary>An attestation about an endpoint's identity or posture.</summary>
    EndpointAttestation,

    /// <summary>A liveness heartbeat from a node or rail endpoint.</summary>
    NodeHeartbeat,

    /// <summary>A snapshot of ledger state (balance, posting set, root).</summary>
    LedgerSnapshot,

    /// <summary>Acknowledgment that a message was received/accepted.</summary>
    MessageAcknowledgment,

    /// <summary>A rejection, return, or recall of a payment/message.</summary>
    RejectionOrReturn,
}

/// <summary>
/// An immutable record of something an observer node saw. The record carries
/// provenance — who asserts the fact (<see cref="Source"/>), which
/// <see cref="ProvenanceClass"/> that assertion belongs to, and a hash of the
/// payload — but never the payload artifact itself (see <see cref="RawRef"/>).
/// </summary>
/// <remarks>
/// Independence rule: records sharing a <see cref="ProvenanceClass"/> or an
/// <see cref="ObserverId"/> can never corroborate each other. A KoreNet-hosted
/// agent, observer and ledger worker all reading the same internal record are
/// one origin, not three confirmations.
/// </remarks>
/// <param name="ObservationId">Unique id of this observation (idempotency key).</param>
/// <param name="ObserverId">
/// <see cref="ObserverIdentity.ObserverId"/> of the observer that recorded it.
/// </param>
/// <param name="SubjectRef">
/// The subject under observation — UETR, transaction id, posting ref,
/// statement ref. All corroboration is per-subject.
/// </param>
/// <param name="Kind">The kind of fact observed.</param>
/// <param name="Source">
/// The party that asserts the fact — the actual asserting party (bank BIC,
/// clearing system, node id), not the observer relaying it.
/// </param>
/// <param name="ProvenanceClass">Provenance classification of this record.</param>
/// <param name="PayloadHash">SHA-256 hex digest of the observed payload.</param>
/// <param name="CapturedAtUtc">When the fact was captured at source (UTC).</param>
/// <param name="ReceivedAtUtc">When the observer received/recorded it (UTC).</param>
/// <param name="Channel">
/// The channel the fact arrived on — e.g. "swift-mt", "iso20022-pacs",
/// "bank-api", "sftp-statement", "internal-bus".
/// </param>
/// <param name="RawRef">
/// Pointer to the stored raw artifact (object store key, seal ref). The
/// artifact itself is never carried on the record.
/// </param>
public sealed record ObservedEvidence(
    string ObservationId,
    string ObserverId,
    string SubjectRef,
    EvidenceKind Kind,
    string Source,
    ProvenanceClass ProvenanceClass,
    string PayloadHash,
    DateTimeOffset CapturedAtUtc,
    DateTimeOffset ReceivedAtUtc,
    string Channel,
    string RawRef)
{
    /// <summary>
    /// Normative facts asserted by this record, keyed by a stable fact name
    /// (e.g. "status" → "settled", "amount" → "1500.00", "currency" → "ZAR").
    /// Corroboration compares these to detect conflicts; the extraction of
    /// which keys are comparable is delegated to the corroboration service.
    /// </summary>
    public IReadOnlyDictionary<string, string> Facts { get; init; } =
        new Dictionary<string, string>(StringComparer.Ordinal);

    /// <summary>
    /// Whether two kinds describe the same dimension of a subject and may be
    /// compared. Same kind is always compatible; otherwise kinds must fall in
    /// the same comparison group.
    /// </summary>
    public static bool AreKindsCompatible(EvidenceKind a, EvidenceKind b) =>
        a == b || ComparisonGroup(a) == ComparisonGroup(b);

    /// <summary>
    /// The comparison group a kind belongs to — status facts, ledger facts and
    /// endpoint facts are each internally comparable; a statement line never
    /// corroborates a heartbeat. Exposed for callers that need to bucket
    /// observations by comparability (e.g. latest-claim-per-origin analysis).
    /// </summary>
    public static int KindComparisonGroup(EvidenceKind kind) => ComparisonGroup(kind);

    /// <summary>
    /// Comparison groups: status facts, ledger facts and endpoint facts are
    /// each internally comparable; a statement line never corroborates a
    /// heartbeat.
    /// </summary>
    private static int ComparisonGroup(EvidenceKind kind) => kind switch
    {
        EvidenceKind.PaymentStatusMessage or EvidenceKind.ClearingStatus
            or EvidenceKind.SettlementStatus or EvidenceKind.MessageAcknowledgment
            or EvidenceKind.RejectionOrReturn => 1,
        EvidenceKind.BankStatementLine or EvidenceKind.LedgerSnapshot => 2,
        EvidenceKind.EndpointAttestation or EvidenceKind.NodeHeartbeat => 3,
        _ => 0,
    };

    /// <summary>
    /// Whether this record corroborates <paramref name="other"/>. True only
    /// when both records describe the same subject on compatible kinds AND
    /// come from independent origins — a different <see cref="ProvenanceClass"/>
    /// AND a different <see cref="ObserverId"/>. Same-origin records can never
    /// corroborate each other, and an <see cref="ProvenanceClass.AgentSelfReport"/>
    /// record can never corroborate anything: a self-report asserts the
    /// reporter's own action, so it is never independent confirmation of
    /// another origin's claim.
    /// </summary>
    public bool Corroborates(ObservedEvidence other)
    {
        ArgumentNullException.ThrowIfNull(other);
        if (ProvenanceClass == ProvenanceClass.AgentSelfReport
            || other.ProvenanceClass == ProvenanceClass.AgentSelfReport)
        {
            return false;
        }
        return string.Equals(SubjectRef, other.SubjectRef, StringComparison.Ordinal)
            && AreKindsCompatible(Kind, other.Kind)
            && ProvenanceClass != other.ProvenanceClass
            && !string.Equals(ObserverId, other.ObserverId, StringComparison.Ordinal);
    }

    /// <summary>
    /// Validates the record's required fields and hash shape. Stores reject
    /// invalid records (fail-closed) so the evidence tier never holds
    /// unattributable observations.
    /// </summary>
    /// <returns>Validation errors; empty when the record is valid.</returns>
    public IReadOnlyList<string> Validate()
    {
        var errors = new List<string>();
        if (string.IsNullOrWhiteSpace(ObservationId))
            errors.Add("ObservationId is required.");
        if (string.IsNullOrWhiteSpace(ObserverId))
            errors.Add("ObserverId is required.");
        if (string.IsNullOrWhiteSpace(SubjectRef))
            errors.Add("SubjectRef is required.");
        if (string.IsNullOrWhiteSpace(Source))
            errors.Add("Source is required — the asserting party must be named.");
        if (!IsSha256Hex(PayloadHash))
            errors.Add("PayloadHash must be a 64-character SHA-256 hex digest.");
        if (string.IsNullOrWhiteSpace(Channel))
            errors.Add("Channel is required.");
        if (string.IsNullOrWhiteSpace(RawRef))
            errors.Add("RawRef is required — observations must point at a stored artifact.");
        return errors;
    }

    private static bool IsSha256Hex(string? value) =>
        !string.IsNullOrEmpty(value) && value.Length == 64
        && value.All(c => char.IsAsciiHexDigit(c));

    /// <summary>
    /// Structural equality of the record's meaningful fields, including the
    /// <see cref="Facts"/> map (record equality alone would compare the
    /// dictionary by reference). Used by append-only stores to detect a
    /// conflicting re-append under the same <see cref="ObservationId"/>.
    /// </summary>
    public bool ContentEquals(ObservedEvidence other)
    {
        ArgumentNullException.ThrowIfNull(other);
        if (!(string.Equals(ObservationId, other.ObservationId, StringComparison.Ordinal)
            && string.Equals(ObserverId, other.ObserverId, StringComparison.Ordinal)
            && string.Equals(SubjectRef, other.SubjectRef, StringComparison.Ordinal)
            && Kind == other.Kind
            && string.Equals(Source, other.Source, StringComparison.Ordinal)
            && ProvenanceClass == other.ProvenanceClass
            && string.Equals(PayloadHash, other.PayloadHash, StringComparison.OrdinalIgnoreCase)
            && CapturedAtUtc == other.CapturedAtUtc
            && ReceivedAtUtc == other.ReceivedAtUtc
            && string.Equals(Channel, other.Channel, StringComparison.Ordinal)
            && string.Equals(RawRef, other.RawRef, StringComparison.Ordinal)
            && Facts.Count == other.Facts.Count))
        {
            return false;
        }

        return Facts.All(kv =>
            other.Facts.TryGetValue(kv.Key, out var v)
            && string.Equals(kv.Value, v, StringComparison.Ordinal));
    }
}

/// <summary>
/// Filter for querying the observed-evidence store. All supplied fields are
/// ANDed; null fields match everything. Time-range filters apply to
/// <see cref="ObservedEvidence.CapturedAtUtc"/>.
/// </summary>
public sealed record ObservationQuery(
    string? SubjectRef = null,
    string? ObserverId = null,
    EvidenceKind? Kind = null,
    ProvenanceClass? ProvenanceClass = null,
    DateTimeOffset? FromCapturedUtc = null,
    DateTimeOffset? ToCapturedUtc = null);
