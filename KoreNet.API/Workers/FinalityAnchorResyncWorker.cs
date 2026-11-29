using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using PaymentFinality.Module.Services;

namespace KoreNet.API.Workers;

/// <summary>
/// Finality Anchor Resync — the self-healing driver for the RTN two-ACK
/// contract.
///
/// Bank-truth ACKs land on the transfer ledger as fabric.kore_id_anchors rows
/// (ACK_POSTING_ACCEPTED / ACK_BENEFICIARY_CREDITED) while the finality row in
/// finality.payment_finality can be left parked when the live callback
/// projection fails or pre-dates the projection service. This worker sweeps
/// the anchor table, picks the strongest evidence per KoreId, and replays it
/// through <see cref="IRtnFinalityProjectionService"/> so anchored bank truth
/// always reaches the state machine eventually. A second sweep covers
/// TreasuryTransfers whose canonical ledger state outruns the finality row:
/// COMPLETED (provider-observed settlement) warrants INTERBANK_SETTLED,
/// DISPATCHED warrants INSTRUCTION_ACCEPTED, and missing rows are minted at
/// INITIATED from the canonical transfer fields.
///
/// Fail-closed: the worker never mints evidence. Every field on the projection
/// input is read back out of the anchor row the RTN callback itself wrote —
/// including nodeId/bankId/acceptanceReference/bankReference/upstreamDigest
/// held in the anchor metadata JSON. Rows whose finality state already
/// satisfies the anchored evidence are skipped (the projection service is
/// idempotent as well). Payments without bank credit evidence stay parked —
/// this worker only moves what real anchors warrant.
/// </summary>
public sealed class FinalityAnchorResyncWorker : BackgroundService
{
    private const string SettlementEventsTopic = "settlement-events";
    private const string PaymentErrorsTopic = "korenet-payment-errors";

    /// <summary>Safety bound on anchors loaded per sweep; a saturated read is logged.</summary>
    private const int AnchorReadLimit = 2000;

    /// <summary>Safety bound on transfers loaded per sweep.</summary>
    private const int TransferReadLimit = 1000;

    private static readonly string[] AckAnchorTypes =
    {
        "ACK_POSTING_ACCEPTED",
        "ACK_BENEFICIARY_CREDITED"
    };

    // Mirrors the strict linear chain on payment_finalities — kept local so the
    // skip-check needs no projection internals.
    private static readonly Dictionary<string, int> StateRank = new(StringComparer.Ordinal)
    {
        ["INITIATED"] = 0,
        ["INSTRUCTION_ACCEPTED"] = 1,
        ["INTERBANK_SETTLED"] = 2,
        ["NOSTRO_CONFIRMED"] = 3,
        ["TREASURY_BOOKED"] = 4,
        ["GL_POSTED"] = 5,
        ["SUBLEDGER_POSTED"] = 6,
        ["RECONCILED"] = 7,
        ["ECONOMICALLY_FINAL"] = 8,
    };

    private readonly IServiceScopeFactory _scopeFactory;
    private readonly KoreNet.API.Messaging.IEventPublisher _eventPublisher;
    private readonly IConfiguration _configuration;
    private readonly ILogger<FinalityAnchorResyncWorker> _logger;

    public FinalityAnchorResyncWorker(
        IServiceScopeFactory scopeFactory,
        KoreNet.API.Messaging.IEventPublisher eventPublisher,
        IConfiguration configuration,
        ILogger<FinalityAnchorResyncWorker> logger)
    {
        _scopeFactory = scopeFactory;
        _eventPublisher = eventPublisher;
        _configuration = configuration;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var intervalSeconds = Math.Max(15,
            _configuration.GetValue("Finality:AnchorResyncIntervalSeconds", 60));

        _logger.LogInformation(
            "FinalityAnchorResyncWorker started. Poll interval={Interval}s.",
            intervalSeconds);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await RunResyncCycleAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unhandled error in FinalityAnchorResyncWorker cycle");
                await TryPublishAsync(PaymentErrorsTopic, new
                {
                    eventType = "FINALITY_ANCHOR_RESYNC_CYCLE_FAILED",
                    error = ex.Message,
                    occurredAt = DateTime.UtcNow
                }, stoppingToken);
            }

            await Task.Delay(TimeSpan.FromSeconds(intervalSeconds), stoppingToken);
        }

        _logger.LogInformation("FinalityAnchorResyncWorker stopping.");
    }

    private async Task RunResyncCycleAsync(CancellationToken ct)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var fabric = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var finalityDb = scope.ServiceProvider
            .GetRequiredService<FabricDbContext>();
        var projection = scope.ServiceProvider
            .GetRequiredService<IRtnFinalityProjectionService>();

        var anchors = await fabric.KoreIdAnchors.AsNoTracking()
            .Where(a => a.AnchorStatus == "ACTIVE" && AckAnchorTypes.Contains(a.AnchorType))
            .OrderBy(a => a.CreatedAt)
            .Take(AnchorReadLimit)
            .Select(a => new AnchorRow(
                a.KoreId, a.Uetr, a.SettlementReference, a.SourceTransactionId,
                a.Amount, a.Currency, a.AnchorType, a.Metadata, a.CreatedAt))
            .ToListAsync(ct);

        if (anchors.Count == 0) return;
        if (anchors.Count == AnchorReadLimit)
        {
            _logger.LogWarning(
                "Finality anchor resync read saturated at {Limit} rows; backlog continues next cycle.",
                AnchorReadLimit);
        }

        // Strongest evidence per KoreId wins: a credit anchor outranks posting
        // anchors; within a class the earliest observation is the truthful one.
        var strongest = new Dictionary<string, AnchorRow>(StringComparer.OrdinalIgnoreCase);
        foreach (var anchor in anchors)
        {
            if (string.IsNullOrWhiteSpace(anchor.KoreId)) continue;
            var key = anchor.KoreId.Trim();
            if (!strongest.TryGetValue(key, out var current)
                || (anchor.IsCredit && !current.IsCredit)
                || (anchor.IsCredit == current.IsCredit && anchor.CreatedAt < current.CreatedAt))
            {
                strongest[key] = anchor;
            }
        }

        var koreIds = strongest.Keys.ToList();
        var states = await finalityDb.PaymentFinalities.AsNoTracking()
            .Where(p => koreIds.Contains(p.KoreId))
            .Select(p => new { p.KoreId, p.CurrentState })
            .ToListAsync(ct);
        var stateByKoreId = states.ToDictionary(s => s.KoreId, s => s.CurrentState, StringComparer.OrdinalIgnoreCase);

        var projected = 0;
        var skipped = 0;
        var unmatched = 0;
        var blocked = 0;
        var transitions = new List<string>();

        foreach (var (koreId, anchor) in strongest)
        {
            var warrantedRank = anchor.IsCredit
                ? StateRank["ECONOMICALLY_FINAL"]
                : StateRank["INTERBANK_SETTLED"];
            if (stateByKoreId.TryGetValue(koreId, out var current)
                && Rank(current) >= warrantedRank)
            {
                skipped++;
                continue;
            }

            // Terminal rows are the honest record of non-settlement — never
            // resurrected by resync, no matter what the anchor warrants.
            if (current is not null && PaymentFinalityStates.IsTerminalState(current))
            {
                skipped++;
                continue;
            }

            var input = BuildInput(anchor);
            try
            {
                var result = anchor.IsCredit
                    ? await projection.ProjectBeneficiaryCreditAsync(input, ct)
                    : await projection.ProjectPostingAcceptanceAsync(input, ct);

                if (!result.EntityFound)
                {
                    unmatched++;
                    continue;
                }
                if (!result.Projected)
                {
                    blocked++;
                    continue;
                }
                projected++;
                transitions.AddRange(result.Transitions.Select(t => $"{koreId}:{t}"));
            }
            catch (Exception ex)
            {
                // One bad anchor must not starve the sweep.
                _logger.LogError(ex,
                    "Finality anchor resync failed for KoreId={KoreId} anchor={AnchorType}",
                    koreId, anchor.AnchorType);
                blocked++;
            }
        }

        if (projected > 0 || unmatched > 0 || blocked > 0)
        {
            _logger.LogInformation(
                "Finality anchor resync cycle: anchors={Anchors}, koreIds={KoreIds}, projected={Projected}, " +
                "alreadySatisfied={Skipped}, unmatched={Unmatched}, blocked={Blocked}.",
                anchors.Count, strongest.Count, projected, skipped, unmatched, blocked);
        }

        // Sweep 2 — transfers whose canonical ledger state outruns the finality
        // row. COMPLETED is provider-observed settlement truth (relayed through
        // the legacy status callback): it warrants the chain up to
        // INTERBANK_SETTLED, labeled PROVIDER_STATUS_COMPLETED — never credit.
        // DISPATCHED warrants instruction-accepted only. FAILED/DLQ rows are
        // left alone — nothing here resurrects dead transfers.
        var transfers = await fabric.TreasuryTransfers.AsNoTracking()
            .Where(t => t.Status == "COMPLETED" || t.Status == "DISPATCHED")
            .OrderBy(t => t.CreatedAt)
            .Take(TransferReadLimit)
            .Select(t => new TransferRow(
                t.TransferId, t.FromVaultId, t.ToRecipientCode, t.Amount, t.Currency,
                t.Status, t.Provider, t.Method, t.Uetr, t.ProviderReference,
                t.Metadata, t.DestinationDetails, t.CreatedAt, t.CompletedAt))
            .ToListAsync(ct);

        var transferKoreIds = transfers
            .Select(t => TransferKoreId(t))
            .ToList();
        var transferUetrs = transfers
            .Select(t => ParseGuid(t.Uetr))
            .Where(g => g.HasValue).Select(g => (Guid?)g!.Value).ToList();
        var candidateStates = await finalityDb.PaymentFinalities.AsNoTracking()
            .Where(p => transferKoreIds.Contains(p.KoreId) || transferUetrs.Contains(p.UETR))
            .Select(p => new { p.KoreId, p.UETR, p.CurrentState })
            .ToListAsync(ct);
        var stateByUetr = candidateStates
            .Where(s => s.UETR.HasValue)
            .GroupBy(s => s.UETR!.Value).ToDictionary(g => g.Key, g => g.First().CurrentState);
        var stateByTransferKoreId = candidateStates
            .GroupBy(s => s.KoreId).ToDictionary(g => g.Key, g => g.First().CurrentState);

        var transfersProcessed = 0;
        foreach (var t in transfers)
        {
            var warrantedRank = t.Status == "COMPLETED"
                ? StateRank["INTERBANK_SETTLED"]
                : StateRank["INSTRUCTION_ACCEPTED"];

            var uetr = ParseGuid(t.Uetr);
            var koreId = TransferKoreId(t);
            string? current = null;
            if (uetr.HasValue && stateByUetr.TryGetValue(uetr.Value, out var byUetr)) current = byUetr;
            else if (stateByTransferKoreId.TryGetValue(koreId, out var byKore)) current = byKore;
            if (Rank(current) >= warrantedRank)
            {
                skipped++;
                continue;
            }

            // Terminal rows are never resurrected — the canonical transfer state
            // cannot outrun a payment that was honestly recorded as non-settled.
            if (current is not null && PaymentFinalityStates.IsTerminalState(current))
            {
                skipped++;
                continue;
            }

            var input = BuildTransferInput(t, koreId);
            try
            {
                var result = t.Status == "COMPLETED"
                    ? await projection.ProjectPostingAcceptanceAsync(input, ct)
                    : await projection.ProjectInstructionAcceptedAsync(input, ct);
                if (result.Projected)
                {
                    transfersProcessed++;
                    transitions.AddRange(result.Transitions.Select(tr => $"{result.KoreId}:{tr}"));
                }
                else
                {
                    blocked++;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Finality transfer resync failed for transfer {TransferId} koreId={KoreId}",
                    t.TransferId, koreId);
                blocked++;
            }
        }

        if (transfersProcessed > 0)
        {
            _logger.LogInformation(
                "Finality transfer resync cycle: transfers={Transfers}, projected={Projected}, blocked={Blocked}.",
                transfers.Count, transfersProcessed, blocked);
        }

        if (projected > 0 || transfersProcessed > 0)
        {
            await TryPublishAsync(SettlementEventsTopic, new
            {
                eventType = "FINALITY_ANCHOR_RESYNC",
                projected,
                transfersProjected = transfersProcessed,
                alreadySatisfied = skipped,
                unmatched,
                blocked,
                transitions,
                occurredAt = DateTime.UtcNow
            }, ct);
        }
    }

    /// <summary>Same derivation the rail provider uses to key the finality row.</summary>
    private static string TransferKoreId(TransferRow t) =>
        ReadJson(t.Metadata, "koreId") ?? RtnFinalityProjectionService.ReferenceKoreId(t.TransferId);

    private static RtnFinalityProjectionInput BuildTransferInput(TransferRow t, string koreId)
    {
        var destination = ParseDestination(t.DestinationDetails);
        return new RtnFinalityProjectionInput
        {
            KoreId = koreId,
            Uetr = t.Uetr,
            InstructionId = t.TransferId,
            TransferId = t.TransferId,
            ProviderReference = t.ProviderReference,
            BankCode = t.Provider,
            NodeId = "provider-status",
            Amount = t.Amount,
            Currency = t.Currency,
            RtnClass = t.Status == "COMPLETED" ? "PROVIDER_STATUS_COMPLETED" : "PROVIDER_STATUS_DISPATCHED",
            CorrelationId = $"transfer-resync-{t.TransferId}",
            ObservedAt = t.CompletedAt ?? t.CreatedAt,
            Rail = ReadJson(t.Metadata, "rail"),
            SourceVaultId = t.FromVaultId,
            SenderInstitution = "KORENET",
            ReceiverInstitution = destination.Bic ?? t.Provider,
            BeneficiaryName = destination.Name,
            BeneficiaryAccount = destination.Account
        };
    }

    private static Guid? ParseGuid(string? raw) =>
        !string.IsNullOrWhiteSpace(raw) && Guid.TryParse(raw.Replace("-", string.Empty), out var g)
            ? g
            : Guid.TryParse(raw ?? string.Empty, out var g2) ? g2 : null;

    private static (string? Name, string? Account, string? Bic) ParseDestination(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return (null, null, null);
        try
        {
            using var doc = JsonDocument.Parse(json);
            var r = doc.RootElement;
            return (Get(r, "name") ?? Get(r, "beneficiaryName"),
                    Get(r, "account") ?? Get(r, "accountNumber") ?? Get(r, "iban"),
                    Get(r, "bic") ?? Get(r, "swift"));
        }
        catch (JsonException)
        {
            return (null, null, null);
        }
    }

    private static string? ReadJson(string? json, string name)
    {
        if (string.IsNullOrWhiteSpace(json)) return null;
        try
        {
            using var doc = JsonDocument.Parse(json);
            return Get(doc.RootElement, name);
        }
        catch (JsonException)
        {
            return null;
        }
    }

    /// <summary>
    /// Rebuilds the projection input from the anchor row. nodeId / bankId /
    /// acceptanceReference / bankReference / upstreamDigest were captured by
    /// the RTN callback into the anchor metadata JSON — replayed verbatim,
    /// never minted.
    /// </summary>
    private static RtnFinalityProjectionInput BuildInput(AnchorRow anchor)
    {
        var meta = ParseMetadata(anchor.Metadata);
        return new RtnFinalityProjectionInput
        {
            KoreId = anchor.KoreId,
            Uetr = anchor.Uetr,
            InstructionId = anchor.SourceTransactionId,
            TransferId = anchor.SettlementReference,
            ProviderReference = meta.AcceptanceReference ?? meta.BankReference,
            UpstreamDigest = meta.UpstreamDigest,
            BankCode = meta.BankId,
            NodeId = meta.NodeId,
            Amount = anchor.Amount,
            Currency = anchor.Currency,
            RtnClass = anchor.IsCredit ? "CREDIT_EVIDENCE" : "POSTING_ACCEPTED",
            CorrelationId = $"anchor-resync-{anchor.KoreId}",
            ObservedAt = anchor.CreatedAt
        };
    }

    private static AnchorMetadata ParseMetadata(string? json)
    {
        var meta = new AnchorMetadata();
        if (string.IsNullOrWhiteSpace(json)) return meta;
        try
        {
            using var doc = JsonDocument.Parse(json);
            var root = doc.RootElement;
            meta.NodeId = Get(root, "nodeId");
            meta.BankId = Get(root, "bankId");
            meta.AcceptanceReference = Get(root, "acceptanceReference");
            meta.BankReference = Get(root, "bankReference");
            meta.UpstreamDigest = Get(root, "upstreamDigest");
        }
        catch (JsonException)
        {
            // Unparseable metadata is not fatal — the scalar columns still
            // carry KoreId/UETR/amount/currency for correlation.
        }
        return meta;
    }

    private static string? Get(JsonElement root, string name) =>
        root.TryGetProperty(name, out var el) && el.ValueKind == JsonValueKind.String
            ? el.GetString()
            : null;

    private static int Rank(string? state) =>
        state is not null && StateRank.TryGetValue(state, out var rank) ? rank : -1;

    private async Task TryPublishAsync(string topic, object payload, CancellationToken ct)
    {
        try
        {
            await _eventPublisher.PublishAsync(topic, payload, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to publish anchor resync event to {Topic}", topic);
        }
    }

    private sealed record AnchorRow(
        string KoreId, string? Uetr, string? SettlementReference, string? SourceTransactionId,
        decimal? Amount, string? Currency, string AnchorType, string? Metadata, DateTime CreatedAt)
    {
        public bool IsCredit => AnchorType == "ACK_BENEFICIARY_CREDITED";
    }

    private sealed record TransferRow(
        string TransferId, string FromVaultId, string ToRecipientCode, decimal Amount,
        string Currency, string Status, string? Provider, string? Method, string? Uetr,
        string? ProviderReference, string? Metadata, string? DestinationDetails,
        DateTime CreatedAt, DateTime? CompletedAt);

    private sealed class AnchorMetadata
    {
        public string? NodeId { get; set; }
        public string? BankId { get; set; }
        public string? AcceptanceReference { get; set; }
        public string? BankReference { get; set; }
        public string? UpstreamDigest { get; set; }
    }
}
