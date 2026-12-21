using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.SettlementTruth;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Gates;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Workers;

/// <summary>
/// Periodically closes the structural settlement-reconciliation gap.
///
/// Rows become eligible only when they have the same settlement evidence shape
/// required by the manual KIP-resync reconcile path in GfoForcedOperationsController:
/// a settled status, a settlement reference, and a settled-at timestamp. GL posting
/// is additionally required because reconciled_at means the GL/message/ACK chain is closed.
///
/// Ledger verification deliberately reuses <see cref="IKipResyncOrchestrator.ReconcileGlMessagesAcksAsync" />
/// rather than inventing a second definition of reconciliation. If verification cannot be
/// confirmed, the row is left untouched and logged for review. Database failures abort the
/// cycle without writes beyond the row currently being saved and are retried on the next cycle.
/// </summary>
public sealed class SettlementReconciliationWorker : BackgroundService
{
    private const int MaxBatchSize = 500;
    private const int CandidateOverfetchFactor = 3;

    // Same settled-status family used by SettlementQueryService. The evidence checks
    // below are the stricter part of the GFO KIP-resync semantics.
    private static readonly string[] SettledStatuses =
        { "SETTLED", "POSTED", "COMPLETED", "SETTLED_CONFIRMED", "FINAL_SETTLED" };

    private static readonly string[] SyntheticPaymentPrefixes =
        { "SETTLEMENT_LOCK", "KORE-PROBE", "SETTLE-TEST", "TEST-", "KIPR-TEST" };

    private readonly IServiceScopeFactory _scopeFactory;
    private readonly SettlementReconciliationOptions _options;
    private readonly ILogger<SettlementReconciliationWorker> _logger;

    public SettlementReconciliationWorker(
        IServiceScopeFactory scopeFactory,
        IOptions<SettlementReconciliationOptions> options,
        ILogger<SettlementReconciliationWorker> logger)
    {
        _scopeFactory = scopeFactory;
        _options = options.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_options.Enabled)
        {
            _logger.LogInformation("SettlementReconciliationWorker is disabled via configuration.");
            return;
        }

        var interval = TimeSpan.FromMinutes(Math.Max(1, _options.IntervalMinutes));
        _logger.LogInformation(
            "SettlementReconciliationWorker started. Interval={IntervalMinutes}m, grace={GraceMinutes}m, batch={BatchSize}.",
            Math.Max(1, _options.IntervalMinutes), Math.Max(1, _options.GraceMinutes), EffectiveBatchSize);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                var summary = await RunCycleAsync(stoppingToken);
                if (summary.Examined > 0)
                {
                    _logger.LogInformation(
                        "SettlementReconciliationWorker cycle complete. examined={Examined}, reconciled={Reconciled}, review={ReviewRequired}, concurrencySkips={ConcurrencySkips}.",
                        summary.Examined, summary.Reconciled, summary.ReviewRequired, summary.ConcurrencySkips);
                }
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                // Fail closed: DB/query/save failures do not produce partial-cycle retries in a tight loop.
                // The next scheduled cycle re-reads the still-unreconciled rows.
                _logger.LogError(ex, "SettlementReconciliationWorker cycle failed; will retry next cycle.");
            }

            try
            {
                await Task.Delay(interval, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
        }

        _logger.LogInformation("SettlementReconciliationWorker stopping.");
    }

    internal async Task<SettlementReconciliationCycleResult> RunCycleAsync(CancellationToken ct)
    {
        var batchSize = EffectiveBatchSize;
        var cutoff = DateTime.UtcNow.AddMinutes(-Math.Max(1, _options.GraceMinutes));
        var summary = new SettlementReconciliationCycleResult();

        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var kipResync = scope.ServiceProvider.GetRequiredService<IKipResyncOrchestrator>();
        var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();

        // Latch-bound per cycle: reconciliation marks settlement_transactions rows
        // reconciled through change tracking, and a write that cannot consult the
        // latch cannot be stopped.
        await AutonomyLatch.RequireAutonomyAsync(db, "settlement_reconciliation_cycle", ct);

        // The test/probe predicates are in the database query as well as the in-memory
        // sentinel filter. SQL Server is normally case-insensitive; the second pass makes
        // the exclusion explicit even if a differently-cased row reaches this worker.
        var candidates = await db.SettlementTransactions
            .Where(t => t.GlPosted
                        && t.ReconciledAt == null
                        && t.SettledAt != null
                        && t.SettledAt <= cutoff
                        && t.SettlementReference != null
                        && t.SettlementReference != ""
                        && t.Status != "SETTLEMENT_LOCK"
                        && SettledStatuses.Contains(t.Status.ToUpper())
                        && !t.PaymentId.StartsWith("SETTLEMENT_LOCK")
                        && !t.PaymentId.StartsWith("KORE-PROBE")
                        && !t.PaymentId.StartsWith("SETTLE-TEST")
                        && !t.PaymentId.StartsWith("TEST-")
                        && !t.PaymentId.StartsWith("KIPR-TEST"))
            .OrderBy(t => t.SettledAt)
            .Take(batchSize * CandidateOverfetchFactor)
            .ToListAsync(ct);

        var eligible = candidates
            .Where(IsOperationalReconciliationCandidate)
            .Take(batchSize)
            .ToList();

        summary.Examined = eligible.Count;
        if (eligible.Count == 0)
        {
            return summary;
        }

        foreach (var row in eligible)
        {
            ct.ThrowIfCancellationRequested();

            ReconciliationResult? verification;
            using var verificationTimeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
            verificationTimeout.CancelAfter(TimeSpan.FromSeconds(Math.Max(5, _options.VerificationTimeoutSeconds)));
            try
            {
                verification = await kipResync.ReconcileGlMessagesAcksAsync(row.PaymentId, verificationTimeout.Token);
            }
            catch (OperationCanceledException) when (!ct.IsCancellationRequested)
            {
                summary.ReviewRequired++;
                _logger.LogWarning(
                    "Settlement reconciliation review required for {PaymentId}: ledger verification timed out after {TimeoutSeconds}s.",
                    row.PaymentId, Math.Max(5, _options.VerificationTimeoutSeconds));
                continue;
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                summary.ReviewRequired++;
                _logger.LogWarning(ex,
                    "Settlement reconciliation review required for {PaymentId}: ledger verification could not be completed.",
                    row.PaymentId);
                continue;
            }

            if (verification?.Success != true)
            {
                summary.ReviewRequired++;
                var failedChecks = verification?.Checks?
                    .Where(pair => !pair.Value.Passed)
                    .Select(pair => pair.Key)
                    .ToArray() ?? Array.Empty<string>();

                _logger.LogWarning(
                    "Settlement reconciliation review required for {PaymentId}: ledger verification failed. failedChecks={FailedChecks}, error={Error}",
                    row.PaymentId, string.Join(',', failedChecks), verification?.ErrorMessage ?? "no reconciliation result");
                continue;
            }

            row.ReconciledAt = verification.CompletedAt ?? DateTime.UtcNow;

            try
            {
                await db.SaveChangesAsync(ct);
                summary.Reconciled++;

                _logger.LogInformation(
                    "Settlement transaction {PaymentId} marked reconciled at {ReconciledAt:O}.",
                    row.PaymentId, row.ReconciledAt);
                await TryAuditAsync(auditTrail, "SETTLEMENT_RECONCILIATION_WORKER.RECONCILED", new
                {
                    row.PaymentId,
                    row.Uetr,
                    row.SettlementReference,
                    reconciledAt = row.ReconciledAt,
                    reconciliationCompletedAt = verification.CompletedAt,
                    checks = verification.Checks?.Keys.ToArray() ?? Array.Empty<string>()
                }, ct);
            }
            catch (DbUpdateConcurrencyException ex)
            {
                // Another replica or an operator reconciled the row after this batch was read.
                // That is a safe idempotency outcome, not a verification or database failure.
                summary.ConcurrencySkips++;
                db.Entry(row).State = EntityState.Detached;
                _logger.LogInformation(ex,
                    "Settlement transaction {PaymentId} was concurrently updated; leaving the authoritative row untouched.",
                    row.PaymentId);
            }
        }

        return summary;
    }

    private int EffectiveBatchSize => Math.Clamp(_options.BatchSize, 1, MaxBatchSize);

    internal static bool IsOperationalReconciliationCandidate(SettlementTransactionEntity row)
    {
        if (string.Equals(row.Status, "SETTLEMENT_LOCK", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        if (string.IsNullOrWhiteSpace(row.PaymentId) ||
            SyntheticPaymentPrefixes.Any(prefix => row.PaymentId.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)))
        {
            return false;
        }

        return row.GlPosted
               && row.ReconciledAt is null
               && row.SettledAt is not null
               && !string.IsNullOrWhiteSpace(row.SettlementReference)
               && SettledStatuses.Contains(row.Status.ToUpperInvariant());
    }

    private async Task TryAuditAsync(IAuditTrail auditTrail, string action, object data, CancellationToken ct)
    {
        try
        {
            await auditTrail.LogAsync(action, data);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "SettlementReconciliationWorker audit write failed for action {Action}.", action);
        }
    }
}

public sealed class SettlementReconciliationOptions
{
    public const string SectionName = "SettlementReconciliation";

    public bool Enabled { get; set; } = true;
    public int IntervalMinutes { get; set; } = 15;
    public int GraceMinutes { get; set; } = 60;
    public int BatchSize { get; set; } = 100;
    public int VerificationTimeoutSeconds { get; set; } = 30;
}

internal sealed class SettlementReconciliationCycleResult
{
    public int Examined { get; set; }
    public int Reconciled { get; set; }
    public int ReviewRequired { get; set; }
    public int ConcurrencySkips { get; set; }
}
