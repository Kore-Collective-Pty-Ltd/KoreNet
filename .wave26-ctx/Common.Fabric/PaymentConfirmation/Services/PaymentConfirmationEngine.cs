using System.Collections.Concurrent;
using Common.Fabric.ObserverNode.Models;
using Common.Fabric.PaymentConfirmation.Interfaces;
using Common.Fabric.PaymentConfirmation.Models;

namespace Common.Fabric.PaymentConfirmation.Services;

/// <summary>
/// Maps a free-text rail identifier to a rail profile. Unknown rails resolve
/// to null — the engine fails closed on them.
/// </summary>
public sealed class RailFinalityEvaluator : IFinalityEvaluator
{
    private static readonly Dictionary<string, PaymentRail> Aliases =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["swift"] = PaymentRail.Swift, ["swift-mt"] = PaymentRail.Swift,
            ["swift-gpi"] = PaymentRail.Swift, ["fin"] = PaymentRail.Swift,
            ["pacs"] = PaymentRail.Iso20022Pacs, ["iso20022"] = PaymentRail.Iso20022Pacs,
            ["iso20022-pacs"] = PaymentRail.Iso20022Pacs, ["camt"] = PaymentRail.Iso20022Pacs,
            ["rtgs"] = PaymentRail.Rtgs, ["sarb-rtgs"] = PaymentRail.Rtgs,
            ["sam"] = PaymentRail.Rtgs, ["fedwire"] = PaymentRail.Rtgs,
            ["ach"] = PaymentRail.Ach,
            ["sepa-instant"] = PaymentRail.SepaInstant, ["sepa-inst"] = PaymentRail.SepaInstant,
            ["sct-inst"] = PaymentRail.SepaInstant, ["tips"] = PaymentRail.SepaInstant,
            ["internal"] = PaymentRail.Internal, ["korenet-internal"] = PaymentRail.Internal,
        };

    public RailFinalityProfile? Resolve(string? railIdentifier) =>
        railIdentifier is not null && Aliases.TryGetValue(railIdentifier, out var rail)
            ? RailFinalityProfiles.All[rail]
            : null;
}

/// <summary>
/// Thread-safe in-memory store, keyed by a deterministic correlation key.
/// Records are immutable; dedupes submissions on ObservationId.
/// </summary>
public sealed class InMemoryPaymentEvidenceStore : IPaymentEvidenceStore
{
    private readonly ConcurrentDictionary<string, PaymentConfirmationRecord> _records = new();
    private readonly ConcurrentDictionary<string, HashSet<string>> _observationIds = new();
    private readonly object _idLock = new();

    internal static string KeyOf(PaymentReference r) =>
        r.Uetr?.ToUpperInvariant()
        ?? $"{(r.RailIdentifier ?? "").ToUpperInvariant()}:{r.EndToEndId}";

    public Task<PaymentConfirmationRecord?> GetAsync(PaymentReference reference, CancellationToken ct = default) =>
        Task.FromResult(_records.TryGetValue(KeyOf(reference), out var r) ? r : null);

    public Task<bool> SaveAsync(PaymentConfirmationRecord record, string observationId, CancellationToken ct = default)
    {
        var key = KeyOf(record.Reference);
        var ids = _observationIds.GetOrAdd(key, _ => new HashSet<string>(StringComparer.Ordinal));
        lock (_idLock)
        {
            if (!ids.Add(observationId)) return Task.FromResult(false);
            _records[key] = record;
            return Task.FromResult(true);
        }
    }
}

/// <summary>
/// §20 evidence-driven finality engine.
///
/// INVARIANT: no payment is ever marked final, bank-accepted, credited or
/// beneficiary-available without external evidence of the class that state
/// requires. KoreNet-internal records and agent self-reports advance
/// nothing. Each accepted observation advances the chain by at most one
/// state — the chain never skips. A rejection/return marks the payment
/// terminally failed and blocks further advancement.
/// </summary>
public sealed class PaymentConfirmationEngine : IPaymentConfirmationEngine
{
    private readonly IPaymentEvidenceStore _store;
    private readonly IFinalityEvaluator _evaluator;
    private readonly TimeProvider _clock;
    private readonly SemaphoreSlim _gate = new(1, 1);

    public PaymentConfirmationEngine(
        IPaymentEvidenceStore store,
        IFinalityEvaluator evaluator,
        TimeProvider? clock = null)
    {
        _store = store;
        _evaluator = evaluator;
        _clock = clock ?? TimeProvider.System;
    }

    public async Task<RecordEvidenceResult> RecordEvidenceAsync(
        PaymentEvidenceSubmission submission, CancellationToken ct = default)
    {
        var (reference, type, observation) = submission;

        if (reference is null || !reference.IsValid)
            return RecordEvidenceResult.Reject("INVALID_REFERENCE");
        if (observation is null)
            return RecordEvidenceResult.Reject("MISSING_OBSERVATION");
        if (!SubjectMatches(reference, observation))
            return RecordEvidenceResult.Reject("SUBJECT_MISMATCH");
        if (!IsUtc(observation.CapturedAtUtc) || !IsUtc(observation.ReceivedAtUtc))
            return RecordEvidenceResult.Reject("NON_UTC_TIMESTAMPS");

        var profile = _evaluator.Resolve(reference.RailIdentifier);
        if (profile is null)
            return RecordEvidenceResult.Reject("UNKNOWN_RAIL");
        if (!profile.Accepts(type))
            return RecordEvidenceResult.Reject("EVIDENCE_TYPE_NOT_ON_RAIL");

        await _gate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            var current = await _store.GetAsync(reference, ct).ConfigureAwait(false)
                          ?? PaymentConfirmationRecord.Initial(reference, _clock.GetUtcNow());

            if (current.IsTerminal)
                return RecordEvidenceResult.Reject("PAYMENT_TERMINAL", current);

            if (current.ObservationIds.Contains(observation.ObservationId))
                return RecordEvidenceResult.Ok(current); // idempotent no-op

            var now = _clock.GetUtcNow();
            var ids = AppendId(current.ObservationIds, observation.ObservationId);
            var recorded = AppendRecorded(current.Recorded, new RecordedEvidenceRef(
                observation.ObservationId, type,
                FinalityStates.IsExternalClass(observation.ProvenanceClass)));

            // Rejection/return terminates the chain regardless of position.
            if (IsRejectionOrReturn(type, observation))
            {
                var terminal = current with
                {
                    Terminal = PaymentTerminalOutcome.RejectedOrReturned,
                    ObservationIds = ids,
                    Recorded = recorded,
                    UpdatedAtUtc = now,
                };
                await _store.SaveAsync(terminal, observation.ObservationId, ct).ConfigureAwait(false);
                return RecordEvidenceResult.Ok(terminal);
            }

            var next = (FinalityState)(current.CurrentState.Ordinal() + 1);
            if (next > profile.Ceiling
                || !FinalityStates.EvidenceSatisfies(next, type, observation.ProvenanceClass))
            {
                // Evidence recorded but cannot advance: either insufficient
                // provenance or state beyond this rail's ceiling.
                var stalled = current with
                {
                    ObservationIds = ids,
                    Recorded = recorded,
                    UpdatedAtUtc = now,
                };
                await _store.SaveAsync(stalled, observation.ObservationId, ct).ConfigureAwait(false);
                return RecordEvidenceResult.Ok(stalled);
            }

            var advancement = new FinalityAdvancement(
                current.CurrentState, next, type,
                observation.RawRef ?? observation.ObservationId,
                observation.Source, observation.CapturedAtUtc);

            var advanced = current with
            {
                CurrentState = next,
                Advancements = [.. current.Advancements, advancement],
                ObservationIds = ids,
                Recorded = recorded,
                UpdatedAtUtc = now,
            };
            await _store.SaveAsync(advanced, observation.ObservationId, ct).ConfigureAwait(false);
            return RecordEvidenceResult.Ok(advanced);
        }
        finally
        {
            _gate.Release();
        }
    }

    public Task<PaymentConfirmationRecord?> GetAsync(PaymentReference reference, CancellationToken ct = default) =>
        _store.GetAsync(reference, ct);

    private static bool SubjectMatches(PaymentReference r, ObservedEvidence o) =>
        (r.Uetr is not null && string.Equals(o.SubjectRef, r.Uetr, StringComparison.OrdinalIgnoreCase))
        || (r.Uetr is null && r.EndToEndId is not null
            && string.Equals(o.SubjectRef, r.EndToEndId, StringComparison.Ordinal));

    private static bool IsRejectionOrReturn(PaymentEvidenceType t, ObservedEvidence o) =>
        RailFinalityProfiles.IsRejection(t) || o.Kind == EvidenceKind.RejectionOrReturn;

    private static bool IsUtc(DateTimeOffset ts) => ts.Offset == TimeSpan.Zero;

    private static string[] AppendId(IReadOnlyList<string> ids, string id)
    {
        var next = new string[ids.Count + 1];
        for (var i = 0; i < ids.Count; i++) next[i] = ids[i];
        next[^1] = id;
        return next;
    }

    private static RecordedEvidenceRef[] AppendRecorded(
        IReadOnlyList<RecordedEvidenceRef> recorded, RecordedEvidenceRef entry)
    {
        var next = new RecordedEvidenceRef[recorded.Count + 1];
        for (var i = 0; i < recorded.Count; i++) next[i] = recorded[i];
        next[^1] = entry;
        return next;
    }
}
