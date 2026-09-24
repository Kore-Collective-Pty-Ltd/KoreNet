using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.SAPaymentVisibility.Module.Configuration;
using KoreNet.SAPaymentVisibility.Module.Data;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface ISamosReconciliationService
{
    Task<SamosReconciliationRecord> ReconcileSettlementAsync(string koreId, string samosReference, decimal amount, DateOnly settlementDate, CancellationToken ct = default);
    Task<List<SamosReconciliationRecord>> GetUnmatchedRecordsAsync(int maxAgeHours = 72, CancellationToken ct = default);
    Task<SamosReconciliationRecord> MatchWithSarbReportAsync(long reconciliationId, string sarbReportReference, CancellationToken ct = default);
    Task RunBatchReconciliationAsync(DateOnly settlementDate, CancellationToken ct = default);
}

public sealed class SamosReconciliationService : ISamosReconciliationService
{
    private readonly SAPaymentVisibilityDbContext _db;
    private readonly ISAPaymentVisibilityStateService _stateService;
    private readonly IImmutableAuditLogger _auditLogger;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly SAPaymentVisibilityConfig _config;
    private readonly ILogger<SamosReconciliationService> _logger;

    public SamosReconciliationService(
        SAPaymentVisibilityDbContext db,
        ISAPaymentVisibilityStateService stateService,
        IImmutableAuditLogger auditLogger,
        SAVisibilityTelemetry telemetry,
        IOptions<SAPaymentVisibilityConfig> config,
        ILogger<SamosReconciliationService> logger)
    {
        _db = db;
        _stateService = stateService;
        _auditLogger = auditLogger;
        _telemetry = telemetry;
        _config = config.Value;
        _logger = logger;
    }

    public async Task<SamosReconciliationRecord> ReconcileSettlementAsync(
        string koreId,
        string samosReference,
        decimal amount,
        DateOnly settlementDate,
        CancellationToken ct = default)
    {
        _logger.LogInformation("Starting SAMOS reconciliation for KoreId {KoreId}, SAMOS ref {SamosRef}", koreId, samosReference);

        var entry = await _stateService.GetByKoreIdAsync(koreId, ct);
        if (entry == null)
        {
            _logger.LogWarning("No visibility entry found for KoreId {KoreId} during SAMOS reconciliation", koreId);
            throw new InvalidOperationException($"No visibility entry for KoreId {koreId}");
        }

        var amountDiscrepancy = Math.Abs(entry.Amount - amount);
        var isMatched = amountDiscrepancy <= _config.Reconciliation.AmountToleranceZAR;

        var record = new SamosReconciliationRecord
        {
            KoreId = koreId,
            SamosReference = samosReference,
            Amount = amount,
            Currency = entry.Currency,
            SettlementDate = settlementDate,
            Matched = isMatched,
            AmountDiscrepancy = amountDiscrepancy > 0 ? amountDiscrepancy : null,
            ReconciledAt = isMatched ? DateTime.UtcNow : null
        };

        _db.SamosReconciliations.Add(record);

        entry.SamosReference = samosReference;
        entry.SettlementConfirmedAt = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        if (isMatched)
        {
            await _stateService.TransitionAsync(koreId, SAPaymentState.SETTLED, "SAMOS_SETTLEMENT_CONFIRMED",
                new Dictionary<string, object>
                {
                    ["samos_reference"] = samosReference,
                    ["amount"] = amount,
                    ["settlement_date"] = settlementDate.ToString("yyyy-MM-dd")
                }, ct);

            _telemetry.RecordSamosReconciliation(true);
            _logger.LogInformation("SAMOS settlement reconciled for KoreId {KoreId}: matched with ref {SamosRef}", koreId, samosReference);
        }
        else
        {
            _telemetry.RecordSamosReconciliation(false);
            _telemetry.RecordAmountDiscrepancy(amountDiscrepancy);
            _logger.LogWarning("SAMOS amount discrepancy for KoreId {KoreId}: expected {Expected}, got {Actual}, diff {Diff}",
                koreId, entry.Amount, amount, amountDiscrepancy);
        }

        await _auditLogger.LogAsync(koreId, "SAMOS_RECONCILIATION", new
        {
            samosReference,
            amount,
            expectedAmount = entry.Amount,
            amountDiscrepancy,
            matched = isMatched,
            settlementDate = settlementDate.ToString("yyyy-MM-dd")
        }, ct);

        return record;
    }

    public async Task<List<SamosReconciliationRecord>> GetUnmatchedRecordsAsync(int maxAgeHours = 72, CancellationToken ct = default)
    {
        var cutoff = DateTime.UtcNow.AddHours(-maxAgeHours);
        return await _db.SamosReconciliations
            .Where(r => !r.Matched && r.CreatedAt >= cutoff)
            .OrderByDescending(r => r.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<SamosReconciliationRecord> MatchWithSarbReportAsync(
        long reconciliationId,
        string sarbReportReference,
        CancellationToken ct = default)
    {
        var record = await _db.SamosReconciliations.FindAsync(new object[] { reconciliationId }, ct)
            ?? throw new InvalidOperationException($"Reconciliation record {reconciliationId} not found");

        record.SarbDailyReportReference = sarbReportReference;
        record.Matched = true;
        record.ReconciledAt = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        await _auditLogger.LogAsync(record.KoreId, "SARB_REPORT_MATCHED", new
        {
            reconciliationId,
            sarbReportReference,
            samosReference = record.SamosReference
        }, ct);

        _telemetry.RecordSarbReportMatch();
        _logger.LogInformation("SARB daily report matched for reconciliation {RecId}: SARB ref {SarbRef}", reconciliationId, sarbReportReference);

        return record;
    }

    public async Task RunBatchReconciliationAsync(DateOnly settlementDate, CancellationToken ct = default)
    {
        _logger.LogInformation("Starting batch SAMOS reconciliation for date {Date}", settlementDate);

        var pendingEntries = await _db.VisibilityEntries
            .Where(e => e.Rail == PasaRailType.SAMOS
                     && e.ValueDate == settlementDate
                     && (e.State == SAPaymentState.CLEARING || e.State == SAPaymentState.ACKNOWLEDGED))
            .ToListAsync(ct);

        _logger.LogInformation("Found {Count} pending SAMOS entries for {Date}", pendingEntries.Count, settlementDate);

        foreach (var entry in pendingEntries)
        {
            ct.ThrowIfCancellationRequested();

            if (string.IsNullOrEmpty(entry.SamosReference))
            {
                _telemetry.RecordMissingSamosReference();
                _logger.LogWarning("KoreId {KoreId} has no SAMOS reference for reconciliation", entry.KoreId);
                continue;
            }

            var existingRecon = await _db.SamosReconciliations
                .FirstOrDefaultAsync(r => r.KoreId == entry.KoreId && r.SamosReference == entry.SamosReference, ct);

            if (existingRecon != null && existingRecon.Matched)
            {
                _logger.LogDebug("KoreId {KoreId} already reconciled", entry.KoreId);
                continue;
            }

            if (existingRecon == null)
            {
                await ReconcileSettlementAsync(entry.KoreId, entry.SamosReference, entry.Amount, settlementDate, ct);
            }
        }

        _logger.LogInformation("Batch SAMOS reconciliation completed for {Date}", settlementDate);
    }
}
