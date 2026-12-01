using System.Collections.Concurrent;
using KoreNet.Qgm.Domain;

namespace KoreNet.Qgm.Truth;

/// <summary>
/// Spec §24–§26 — the virtual/logical bank truth layer. It composes per-ledger
/// views (core GL, customer, payment hub, settlement, nostro, statement, suspense,
/// treasury, custody, external rail evidence) into one queryable truth surface.
/// It is VIRTUAL: assertions carry provenance (hash, source, signature), never a
/// merged ledger and never raw customer records.
/// </summary>
public interface IBankTruthRoot
{
    Task RecordAssertionAsync(BankTruthAssertion assertion, CancellationToken ct = default);
    Task<IReadOnlyList<BankTruthAssertion>> AssertionsForAsync(string koreId, CancellationToken ct = default);
    Task<IReadOnlyList<BankTruthAssertion>> ViewForAsync(string koreId, BankTruthView view, CancellationToken ct = default);
    /// <summary>Spec §26 — evaluate the strongest bank-truth rule for a KoreID.</summary>
    Task<BankTruthCandidateResult> EvaluateTruthCandidateAsync(string koreId, CancellationToken ct = default);
}

public sealed class BankTruthRoot : IBankTruthRoot
{
    private readonly ConcurrentDictionary<string, ConcurrentBag<BankTruthAssertion>> _assertions = new();

    /// <summary>
    /// Optional event sink — (topic, payload) → publish. When present, assertion
    /// and verdict events are emitted (<c>qgm.banktruth.assertion</c>,
    /// <c>qgm.banktruth.candidate</c>, <c>qgm.banktruth.contradicted</c>,
    /// <c>qgm.banktruth.evaluated</c>) so the unified settlement boundary can
    /// consume them live. Kept dependency-free so hosts with or without a
    /// message bus can wire it.
    /// </summary>
    private readonly Func<string, object, Task>? _eventSink;

    public BankTruthRoot(Func<string, object, Task>? eventSink = null) => _eventSink = eventSink;

    private async Task EmitAsync(string topic, object payload)
    {
        if (_eventSink == null)
            return;
        try
        {
            await _eventSink(topic, payload);
        }
        catch
        {
            // Event publication must never break truth recording / evaluation.
        }
    }

    public async Task RecordAssertionAsync(BankTruthAssertion assertion, CancellationToken ct = default)
    {
        _assertions.GetOrAdd(assertion.KoreId, _ => new ConcurrentBag<BankTruthAssertion>()).Add(assertion);
        if (_eventSink != null)
        {
            await EmitAsync("qgm.banktruth.assertion", new
            {
                assertion.AssertionId,
                assertion.KoreId,
                view = assertion.View.ToString(),
                assertion.State,
                assertion.EvidenceHash,
                assertion.SourceSystem,
                assertion.SourceReference,
                observedAt = assertion.ObservedAt
            });
        }
    }

    public Task<IReadOnlyList<BankTruthAssertion>> AssertionsForAsync(string koreId, CancellationToken ct = default)
        => Task.FromResult<IReadOnlyList<BankTruthAssertion>>(
            _assertions.TryGetValue(koreId, out var bag) ? bag.ToArray() : Array.Empty<BankTruthAssertion>());

    public Task<IReadOnlyList<BankTruthAssertion>> ViewForAsync(string koreId, BankTruthView view, CancellationToken ct = default)
        => Task.FromResult<IReadOnlyList<BankTruthAssertion>>(
            _assertions.TryGetValue(koreId, out var bag)
                ? bag.Where(a => a.View == view).ToArray() : Array.Empty<BankTruthAssertion>());

    public async Task<BankTruthCandidateResult> EvaluateTruthCandidateAsync(string koreId, CancellationToken ct = default)
    {
        var assertions = await AssertionsForAsync(koreId, ct);
        var missing = new List<string>();
        var contradictions = new List<string>();

        bool Has(BankTruthView view, string state) =>
            assertions.Any(a => a.View == view
                && string.Equals(a.State, state, StringComparison.OrdinalIgnoreCase));

        // CORE POSTING
        if (!Has(BankTruthView.CoreLedger, "POSTED") && !Has(BankTruthView.Common, "POSTED"))
            missing.Add("core-posting");
        // BENEFICIARY CREDIT
        if (!Has(BankTruthView.CustomerAccount, "CREDITED")
            && !Has(BankTruthView.PaymentLifecycle, "BENEFICIARY_CREDITED"))
            missing.Add("beneficiary-credit");
        // SETTLEMENT MOVEMENT
        if (!Has(BankTruthView.Settlement, "SETTLED") && !Has(BankTruthView.ExternalRailEvidence, "SETTLED"))
            missing.Add("settlement-movement");
        // NOSTRO CONFIRMATION
        if (!Has(BankTruthView.Nostro, "MATCHED") && !Has(BankTruthView.Nostro, "CONFIRMED"))
            missing.Add("nostro-confirmation");
        // STATEMENT CONFIRMATION
        if (!Has(BankTruthView.Statement, "CONFIRMED") && !Has(BankTruthView.Statement, "POSTED"))
            missing.Add("statement-confirmation");

        // NO SUSPENSE
        if (assertions.Any(a => a.View == BankTruthView.Suspense
            && a.State.Equals("IN_SUSPENSE", StringComparison.OrdinalIgnoreCase)))
            contradictions.Add("in-suspense");
        // NO REVERSAL
        if (assertions.Any(a => a.State.Equals("REVERSED", StringComparison.OrdinalIgnoreCase)))
            contradictions.Add("reversed");
        // ZERO UNEXPLAINED RECONCILIATION BREAK: any NOT_POSTED vs POSTED pair on
        // the same view family is an unexplained break.
        var posted = assertions.Where(a => a.State.Equals("POSTED", StringComparison.OrdinalIgnoreCase)).ToArray();
        var notPosted = assertions.Where(a => a.State.Equals("NOT_POSTED", StringComparison.OrdinalIgnoreCase)).ToArray();
        if (posted.Length > 0 && notPosted.Length > 0)
            contradictions.Add("reconciliation-break:posted-vs-not-posted");

        var result = new BankTruthCandidateResult
        {
            IsCandidate = missing.Count == 0 && contradictions.Count == 0,
            MissingConditions = missing,
            Contradictions = contradictions
        };

        if (_eventSink != null)
        {
            await EmitAsync(
                result.IsCandidate ? "qgm.banktruth.candidate" : "qgm.banktruth.evaluated",
                new
                {
                    koreId,
                    isCandidate = result.IsCandidate,
                    missing = result.MissingConditions,
                    contradictions = result.Contradictions,
                    assertionCount = assertions.Count,
                    evaluatedAt = DateTimeOffset.UtcNow
                });

            if (contradictions.Count > 0)
            {
                await EmitAsync("qgm.banktruth.contradicted", new
                {
                    koreId,
                    contradictions,
                    evaluatedAt = DateTimeOffset.UtcNow
                });
            }
        }

        return result;
    }
}
