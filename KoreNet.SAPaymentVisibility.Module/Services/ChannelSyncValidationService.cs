using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.SAPaymentVisibility.Module.Data;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface IChannelSyncValidationService
{
    Task<ChannelSyncResult> ValidateAsync(string koreId, ChannelStateData channelData, CancellationToken ct = default);
    Task<List<ChannelSyncDivergence>> DetectDivergencesAsync(int maxAgeHours = 24, CancellationToken ct = default);
    Task<SAPaymentVisibilityEntry> MarkReconciledAsync(string koreId, CancellationToken ct = default);
}

public sealed class ChannelSyncValidationService : IChannelSyncValidationService
{
    private readonly SAPaymentVisibilityDbContext _db;
    private readonly ISAPaymentVisibilityStateService _stateService;
    private readonly IImmutableAuditLogger _auditLogger;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly ILogger<ChannelSyncValidationService> _logger;

    private static readonly Dictionary<string, SAPaymentState> RailStateMapping = new(StringComparer.OrdinalIgnoreCase)
    {
        ["INITIATED"] = SAPaymentState.INITIATED,
        ["SUBMITTED"] = SAPaymentState.SUBMITTED_TO_RAIL,
        ["ACKNOWLEDGED"] = SAPaymentState.ACKNOWLEDGED,
        ["CLEARING"] = SAPaymentState.CLEARING,
        ["SETTLED"] = SAPaymentState.SETTLED,
        ["POSTED"] = SAPaymentState.POSTED,
        ["COMPLETED"] = SAPaymentState.RECONCILED,
        ["RETURNED"] = SAPaymentState.RETURNED,
        ["REJECTED"] = SAPaymentState.RETURNED,
        ["FAILED"] = SAPaymentState.FAILED,
    };

    public ChannelSyncValidationService(
        SAPaymentVisibilityDbContext db,
        ISAPaymentVisibilityStateService stateService,
        IImmutableAuditLogger auditLogger,
        SAVisibilityTelemetry telemetry,
        ILogger<ChannelSyncValidationService> logger)
    {
        _db = db;
        _stateService = stateService;
        _auditLogger = auditLogger;
        _telemetry = telemetry;
        _logger = logger;
    }

    public async Task<ChannelSyncResult> ValidateAsync(
        string koreId,
        ChannelStateData channelData,
        CancellationToken ct = default)
    {
        _logger.LogInformation("Validating channel sync for KoreId {KoreId}", koreId);

        var entry = await _stateService.GetByKoreIdAsync(koreId, ct);
        if (entry == null)
        {
            throw new InvalidOperationException($"No visibility entry for KoreId {koreId}");
        }

        var result = new ChannelSyncResult { KoreId = koreId };

        var mappedRailState = MapRailState(channelData.RailState);
        result.InternalState = entry.State;
        result.RailState = channelData.RailState;
        result.MappedRailState = mappedRailState;

        result.StatesInSync = AreStatesCompatible(entry.State, mappedRailState);

        if (!string.IsNullOrEmpty(channelData.LedgerState))
        {
            result.LedgerState = channelData.LedgerState;
            result.LedgerInSync = IsLedgerStateCompatible(entry.State, channelData.LedgerState);
        }

        if (channelData.RailAmount.HasValue)
        {
            result.AmountMatch = Math.Abs(entry.Amount - channelData.RailAmount.Value) < 0.01m;
        }

        if (!string.IsNullOrEmpty(channelData.UllBroadcastState))
        {
            result.UllBroadcastConfirmed = channelData.UllBroadcastState.Equals("CONFIRMED", StringComparison.OrdinalIgnoreCase)
                                        || channelData.UllBroadcastState.Equals("BROADCASTED", StringComparison.OrdinalIgnoreCase);
        }

        result.IsFullySynced = result.StatesInSync
            && (result.LedgerInSync ?? true)
            && (result.AmountMatch ?? true)
            && (result.UllBroadcastConfirmed ?? true);

        entry.ChannelSynced = result.IsFullySynced;
        await _db.SaveChangesAsync(ct);

        if (!result.IsFullySynced)
        {
            var divergences = new List<string>();
            if (!result.StatesInSync)
                divergences.Add($"State divergence: internal={entry.State}, rail={channelData.RailState}(mapped={mappedRailState})");
            if (result.LedgerInSync == false)
                divergences.Add($"Ledger divergence: internal={entry.State}, ledger={channelData.LedgerState}");
            if (result.AmountMatch == false)
                divergences.Add($"Amount mismatch: internal={entry.Amount}, rail={channelData.RailAmount}");
            if (result.UllBroadcastConfirmed == false)
                divergences.Add($"ULL broadcast not confirmed: {channelData.UllBroadcastState}");

            result.Divergences = divergences;
            _telemetry.RecordChannelSyncDivergence(entry.Rail);
            _logger.LogWarning("Channel sync divergence for KoreId {KoreId}: {Divergences}", koreId, string.Join("; ", divergences));
        }
        else
        {
            _telemetry.RecordChannelSyncSuccess(entry.Rail);
        }

        await _auditLogger.LogAsync(koreId, "CHANNEL_SYNC_VALIDATION", new
        {
            result.IsFullySynced,
            result.StatesInSync,
            result.LedgerInSync,
            result.AmountMatch,
            result.UllBroadcastConfirmed,
            result.Divergences,
            internalState = entry.State.ToString(),
            railState = channelData.RailState,
            ledgerState = channelData.LedgerState
        }, ct);

        return result;
    }

    public async Task<List<ChannelSyncDivergence>> DetectDivergencesAsync(int maxAgeHours = 24, CancellationToken ct = default)
    {
        var cutoff = DateTime.UtcNow.AddHours(-maxAgeHours);
        var divergences = new List<ChannelSyncDivergence>();

        var unsyncedEntries = await _db.VisibilityEntries
            .Where(e => e.ChannelSynced == false && e.UpdatedAt >= cutoff)
            .OrderByDescending(e => e.UpdatedAt)
            .ToListAsync(ct);

        foreach (var entry in unsyncedEntries)
        {
            divergences.Add(new ChannelSyncDivergence
            {
                KoreId = entry.KoreId,
                InternalState = entry.State,
                Rail = entry.Rail,
                DetectedAt = entry.UpdatedAt,
                Amount = entry.Amount,
                Currency = entry.Currency
            });
        }

        var staleEntries = await _db.VisibilityEntries
            .Where(e => e.State == SAPaymentState.ACKNOWLEDGED
                     && e.UpdatedAt < cutoff
                     && e.ChannelSynced != true)
            .ToListAsync(ct);

        foreach (var entry in staleEntries)
        {
            if (!divergences.Any(d => d.KoreId == entry.KoreId))
            {
                divergences.Add(new ChannelSyncDivergence
                {
                    KoreId = entry.KoreId,
                    InternalState = entry.State,
                    Rail = entry.Rail,
                    DetectedAt = entry.UpdatedAt,
                    Amount = entry.Amount,
                    Currency = entry.Currency,
                    IsStale = true
                });
            }
        }

        return divergences;
    }

    public async Task<SAPaymentVisibilityEntry> MarkReconciledAsync(string koreId, CancellationToken ct = default)
    {
        var entry = await _stateService.TransitionAsync(koreId, SAPaymentState.RECONCILED, "CHANNEL_SYNC_RECONCILED",
            new Dictionary<string, object>
            {
                ["reconciled_at"] = DateTime.UtcNow.ToString("O"),
                ["channel_synced"] = true
            }, ct);

        entry.ReconciledAt = DateTime.UtcNow;
        entry.ChannelSynced = true;
        await _db.SaveChangesAsync(ct);

        _telemetry.RecordPaymentReconciled(entry.Rail);

        await _auditLogger.LogAsync(koreId, "PAYMENT_RECONCILED", new
        {
            rail = entry.Rail.ToString(),
            amount = entry.Amount,
            currency = entry.Currency,
            reconciledAt = entry.ReconciledAt
        }, ct);

        return entry;
    }

    private static SAPaymentState? MapRailState(string railState)
    {
        if (string.IsNullOrEmpty(railState)) return null;
        return RailStateMapping.TryGetValue(railState.Trim(), out var state) ? state : null;
    }

    private static bool AreStatesCompatible(SAPaymentState internalState, SAPaymentState? railState)
    {
        if (!railState.HasValue) return false;

        if (internalState == railState.Value) return true;

        return (internalState, railState.Value) switch
        {
            (SAPaymentState.COMPLIANCE_HELD, SAPaymentState.ACKNOWLEDGED) => true,
            (SAPaymentState.COMPLIANCE_HELD, SAPaymentState.CLEARING) => true,
            (SAPaymentState.HOLD_RELEASED, SAPaymentState.CLEARING) => true,
            (SAPaymentState.HOLD_RELEASED, SAPaymentState.SETTLED) => true,
            (SAPaymentState.POSTED, SAPaymentState.RECONCILED) => true,
            (SAPaymentState.SUSPENDED, SAPaymentState.POSTED) => true,
            _ => false
        };
    }

    private static bool IsLedgerStateCompatible(SAPaymentState internalState, string ledgerState)
    {
        var normalizedLedger = ledgerState.Trim().ToUpperInvariant();
        return (internalState, normalizedLedger) switch
        {
            (SAPaymentState.INITIATED, "PENDING") => true,
            (SAPaymentState.SUBMITTED_TO_RAIL, "PENDING") => true,
            (SAPaymentState.ACKNOWLEDGED, "PENDING") => true,
            (SAPaymentState.CLEARING, "PENDING") => true,
            (SAPaymentState.SETTLED, "POSTED") => true,
            (SAPaymentState.SETTLED, "SETTLED") => true,
            (SAPaymentState.POSTED, "POSTED") => true,
            (SAPaymentState.POSTED, "SETTLED") => true,
            (SAPaymentState.RECONCILED, "POSTED") => true,
            (SAPaymentState.RECONCILED, "SETTLED") => true,
            (SAPaymentState.RECONCILED, "SYNCED") => true,
            (SAPaymentState.RECONCILED, "ANCHORED") => true,
            (SAPaymentState.RECONCILED, "VERIFIED") => true,
            (SAPaymentState.RETURNED, _) => true,
            (SAPaymentState.FAILED, _) => true,
            _ => false
        };
    }
}

public sealed class ChannelStateData
{
    public string RailState { get; set; } = string.Empty;
    public string? LedgerState { get; set; }
    public decimal? RailAmount { get; set; }
    public string? UllBroadcastState { get; set; }
}

public sealed class ChannelSyncResult
{
    public string KoreId { get; set; } = string.Empty;
    public bool IsFullySynced { get; set; }
    public bool StatesInSync { get; set; }
    public bool? LedgerInSync { get; set; }
    public bool? AmountMatch { get; set; }
    public bool? UllBroadcastConfirmed { get; set; }
    public SAPaymentState InternalState { get; set; }
    public string RailState { get; set; } = string.Empty;
    public SAPaymentState? MappedRailState { get; set; }
    public string? LedgerState { get; set; }
    public List<string> Divergences { get; set; } = new();
}

public sealed class ChannelSyncDivergence
{
    public string KoreId { get; set; } = string.Empty;
    public SAPaymentState InternalState { get; set; }
    public PasaRailType Rail { get; set; }
    public DateTime DetectedAt { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public bool IsStale { get; set; }
}
