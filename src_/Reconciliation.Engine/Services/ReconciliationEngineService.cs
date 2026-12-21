using KoreNet.Common.Eventing;
using KoreNet.Reconciliation.Engine.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Reconciliation.Engine.Services;

/// <summary>
/// Ingests ledger entries, performs deterministic matching, and raises typed
/// ReconciliationException events for every mismatch.  No silent errors.
/// </summary>
public sealed class ReconciliationEngineService
{
    private readonly IReconciliationRepository _repo;
    private readonly IEventPublisher _publisher;
    private readonly ILogger<ReconciliationEngineService> _log;

    public ReconciliationEngineService(
        IReconciliationRepository repo,
        IEventPublisher publisher,
        ILogger<ReconciliationEngineService> log)
    {
        _repo      = repo;
        _publisher = publisher;
        _log       = log;
    }

    // ---- Ingest ----

    public async Task<LedgerEntry> IngestAsync(
        IngestLedgerEntryRequest req, CancellationToken ct = default)
    {
        var entry = new LedgerEntry
        {
            Id               = $"LE-{Guid.NewGuid():N}",
            Type             = req.Type,
            Asset            = req.Asset,
            Net              = req.Net,
            Amount           = req.Amount,
            ExternalRef      = req.ExternalRef,
            TxIntentId       = req.TxIntentId,
            RouteDecisionId  = req.RouteDecisionId,
            SettlementId     = req.SettlementId,
            CorrelationId    = req.CorrelationId,
            EntryTimestamp   = req.EntryTimestamp
        };
        await _repo.SaveEntryAsync(entry, ct);
        _log.LogInformation("Ingested ledger entry {Id} type={Type} asset={Asset} amount={Amount}",
            entry.Id, entry.Type, entry.Asset, entry.Amount);

        // Immediately try to match
        await TryMatchAsync(entry, ct);
        return entry;
    }

    // ---- Matching ----

    private async Task TryMatchAsync(LedgerEntry entry, CancellationToken ct)
    {
        if (entry.SettlementId is null && entry.TxIntentId is null)
            return; // No anchor to match against

        // Find a counter-party entry (opposite type, same anchor, same asset/net)
        var candidates = await _repo.FindCandidatesAsync(
            entry.Asset, entry.Net, entry.TxIntentId, entry.SettlementId, ct);

        var counter = candidates.FirstOrDefault(c =>
            c.Id != entry.Id &&
            c.MatchStatus == MatchStatus.Unmatched &&
            c.Amount == entry.Amount); // exact amount match

        if (counter is not null)
        {
            entry.MatchStatus     = MatchStatus.Matched;
            entry.MatchedToId     = counter.Id;
            counter.MatchStatus   = MatchStatus.Matched;
            counter.MatchedToId   = entry.Id;
            await _repo.SaveEntryAsync(entry, ct);
            await _repo.SaveEntryAsync(counter, ct);

            var env = EventEnvelope.Create(
                "reconciliation.match.confirmed",
                new { entry.Id, CounterId = counter.Id, entry.Asset, entry.Amount },
                correlationId: entry.CorrelationId);
            await _publisher.PublishAsync(env, ServiceBusTopics.SettlementErrors, ct);
            _log.LogInformation("Matched {A} <-> {B}", entry.Id, counter.Id);
            return;
        }

        // Partial mismatch: same anchor but wrong amount
        var partialMatch = candidates.FirstOrDefault(c =>
            c.Id != entry.Id && c.MatchStatus == MatchStatus.Unmatched && c.Amount != entry.Amount);

        if (partialMatch is not null)
        {
            var discrepancy = Math.Abs(entry.Amount - partialMatch.Amount);
            await RaiseExceptionAsync(
                "AMOUNT_MISMATCH",
                $"Amount mismatch {entry.Amount} vs {partialMatch.Amount} (diff={discrepancy})",
                entry.Id, partialMatch.Id, discrepancy, entry.CorrelationId, ct);
        }
    }

    private async Task RaiseExceptionAsync(
        string exType, string desc,
        string? entryId, string? counterEntryId,
        decimal? discrepancy, string? correlationId,
        CancellationToken ct)
    {
        var ex = new ReconciliationException
        {
            Id             = $"REXC-{Guid.NewGuid():N}",
            ExceptionType  = exType,
            Description    = desc,
            EntryId        = entryId,
            CounterEntryId = counterEntryId,
            Discrepancy    = discrepancy,
            CorrelationId  = correlationId
        };
        await _repo.SaveExceptionAsync(ex, ct);

        // Publish error event — never silent
        var err = new ErrorEvent
        {
            ErrorCode     = ErrorCodes.ReconMismatch,
            Message       = desc,
            Component     = "Reconciliation.Engine",
            Severity      = ErrorSeverity.Error,
            CorrelationId = correlationId,
            Metadata      = new Dictionary<string, string>
            {
                ["exceptionId"]    = ex.Id,
                ["exceptionType"]  = exType,
                ["discrepancy"]    = (discrepancy ?? 0).ToString("F8")
            }
        };
        await _publisher.PublishErrorAsync(err, ServiceBusTopics.SettlementErrors, ct);

        _log.LogError("Reconciliation exception {Id}: {Type} — {Desc}", ex.Id, exType, desc);
    }

    // ---- Batch sweep for stale unmatched entries ----

    public async Task SweepUnmatchedAsync(TimeSpan maxAge, CancellationToken ct = default)
    {
        var stale = await _repo.FindStaleUnmatchedAsync(maxAge, ct);
        foreach (var entry in stale)
        {
            await RaiseExceptionAsync(
                "UNMATCHED_ENTRY",
                $"Entry {entry.Id} unmatched after {maxAge.TotalHours}h",
                entry.Id, null, null, entry.CorrelationId, ct);
        }
    }
}
