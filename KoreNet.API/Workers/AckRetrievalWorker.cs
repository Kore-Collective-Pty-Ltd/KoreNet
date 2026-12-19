using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Gates;
using Fabric.Data.Repositories;
using KoreNet.API.Messaging;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Workers;

/// <summary>
/// Active ACK Retrieval — the "actively seek missing confirmations" half of
/// the settlement-finality contract. The sentinel workers observe and
/// escalate; this worker goes and asks.
///
/// Each cycle it scans <c>settlement_transactions</c> for payments that are
/// non-terminal, carry a UETR, are older than the grace window, and have no
/// bank-originated confirmation on file. For each it:
///
///   1. Re-checks <see cref="IBankConfirmationLookup"/> — a confirmation that
///      arrived since the last cycle ends retrieval for that payment.
///   2. Polls the SWIFT gpi tracker for the UETR. The result is network-originated
///      evidence: it is submitted to the Payment Confirmation Fabric as an
///      <c>IndependentObserver</c>/<c>SwiftGpiStatus</c> observation, which can
///      advance the payment to NetworkConfirmed at most — never bank credit.
///   3. Records the attempt in the row's metadata (<c>ackRetrieval</c>) so
///      retries are durable and bounded; exhausted payments emit
///      ACK_RETRIEVAL_EXHAUSTED and stop polling (the sentinel SLA escalation
///      remains the terminal exception path).
///
/// Fail-closed: retrieval failures never mark anything settled; a gpi API
/// that is not configured fails per-item, is logged, and the cycle continues.
/// Nothing here fabricates evidence — observations carry real captured
/// timestamps and payload hashes.
/// </summary>
public sealed class AckRetrievalWorker : BackgroundService
{
    private const string SettlementEventsTopic = "settlement-events";
    private const string PaymentErrorsTopic = "korenet-payment-errors";

    private static readonly HashSet<string> TerminalStatuses = new(StringComparer.OrdinalIgnoreCase)
    {
        "SETTLED", "SETTLED_CONFIRMED", "FINAL_SETTLED", "INTERNAL_SETTLED",
        "FAILED", "REVERSED", "CANCELLED", "REJECTED", "RETURNED", "REFUNDED",
        "COMPLETED"
    };

    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<AckRetrievalWorker> _logger;

    public AckRetrievalWorker(
        IServiceScopeFactory scopeFactory,
        IConfiguration configuration,
        ILogger<AckRetrievalWorker> logger)
    {
        _scopeFactory = scopeFactory;
        _configuration = configuration;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var intervalSeconds = Math.Max(60,
            _configuration.GetValue("AckRetrieval:IntervalSeconds", 300));
        var batchLimit = Math.Clamp(
            _configuration.GetValue("AckRetrieval:BatchLimit", 50), 1, 500);
        var graceMinutes = Math.Max(1,
            _configuration.GetValue("AckRetrieval:GraceMinutes", 15));
        var maxAttempts = Math.Clamp(
            _configuration.GetValue("AckRetrieval:MaxAttempts", 10), 1, 100);

        _logger.LogInformation(
            "AckRetrievalWorker started. Poll interval={Interval}s, batch={Batch}, grace={Grace}m, maxAttempts={Max}.",
            intervalSeconds, batchLimit, graceMinutes, maxAttempts);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await RunCycleAsync(batchLimit, graceMinutes, maxAttempts, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unhandled error in AckRetrievalWorker cycle");
                await TryPublishAsync(_scopeFactory, PaymentErrorsTopic, new
                {
                    eventType = "ACK_RETRIEVAL_CYCLE_FAILED",
                    error = ex.Message,
                    occurredAt = DateTime.UtcNow
                }, stoppingToken);
            }

            await Task.Delay(TimeSpan.FromSeconds(intervalSeconds), stoppingToken);
        }

        _logger.LogInformation("AckRetrievalWorker stopping.");
    }

    private async Task RunCycleAsync(
        int batchLimit, int graceMinutes, int maxAttempts, CancellationToken ct)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var sp = scope.ServiceProvider;
        var db = sp.GetRequiredService<FabricDbContext>();
        var confirmations = sp.GetRequiredService<IBankConfirmationLookup>();
        var gpi = sp.GetRequiredService<ISwiftGpiTrackerService>();
        var httpFactory = sp.GetRequiredService<IHttpClientFactory>();
        var config = sp.GetRequiredService<IConfiguration>();

        var pcfUrl = config["AckRetrieval:PcfEvidenceUrl"];
        var cutoff = DateTime.UtcNow.AddMinutes(-graceMinutes);

        // Latch-bound per cycle: this worker writes settlement_transactions rows
        // through change tracking (ackRetrieval metadata), and a write that cannot
        // consult the latch cannot be stopped.
        try
        {
            await AutonomyLatch.RequireAutonomyAsync(db, "ack_retrieval_cycle", ct);
        }
        catch (AutonomyHaltedException halted)
        {
            _logger.LogWarning(
                "AckRetrieval paused: autonomy latch is {State}. No retrieval state written.",
                halted.State);
            return;
        }

        var awaiting = await db.SettlementTransactions
            .Where(t => t.Uetr != null && t.Uetr != ""
                && t.CreatedAt < cutoff
                && !TerminalStatuses.Contains(t.Status))
            .OrderBy(t => t.CreatedAt)
            .Take(batchLimit)
            .ToListAsync(ct);

        if (awaiting.Count == 0) return;

        var attempted = 0;
        var confirmed = 0;
        var retrieved = 0;
        var exhausted = 0;
        var gpiUnavailable = false;

        foreach (var txn in awaiting)
        {
            ct.ThrowIfCancellationRequested();

            try
            {
                // 1) Evidence may have arrived since the last cycle. The
                // confirmation must match the instructed amount and currency —
                // a confirmation captured for a different amount does not end
                // retrieval for this payment.
                if (await confirmations.HasConfirmationAsync(txn.Uetr, txn.Amount, txn.Currency, ct))
                {
                    confirmed++;
                    continue;
                }

                // Same-bank book transfers never appear on SWIFT gpi: both legs
                // book inside one institution, so no network message exists to
                // retrieve. Per the owner-approved rule (2026-12-06) their
                // confirmation is the internal ledger posting, evaluated by the
                // reconciler — burn no external retrieval budget here.
                var senderBic = txn.SenderBic?.Trim().ToUpperInvariant();
                var beneficiaryBic = txn.BeneficiaryBic?.Trim().ToUpperInvariant();
                if (!string.IsNullOrEmpty(senderBic) && senderBic == beneficiaryBic)
                {
                    continue;
                }

                // 2) Durable, bounded retry state in row metadata. Exhaustion is
                // only meaningful when the rail was genuinely asked and did not
                // answer. In the defective era attempts were burned without the
                // tracker ever being reached, so an exhausted row with no recorded
                // rail status was never genuinely investigated: void the state
                // exactly once and re-open retrieval with a fresh budget.
                var retrieval = ReadRetrievalState(txn.Metadata);
                if (retrieval.Exhausted &&
                    retrieval.LastGpiStatus is null &&
                    retrieval.ReopenedCount == 0)
                {
                    retrieval.Exhausted = false;
                    retrieval.Attempts = 0;
                    retrieval.LastError = null;
                    retrieval.ReopenedCount++;
                    WriteRetrievalState(txn, retrieval);
                    await db.SaveChangesAsync(ct);
                    _logger.LogWarning(
                        "Re-opening ack retrieval for uetr={Uetr}: prior exhaustion recorded no rail status, so the payment was never genuinely investigated",
                        txn.Uetr);
                }
                if (retrieval.Exhausted || retrieval.Attempts >= maxAttempts)
                {
                    if (!retrieval.Exhausted)
                    {
                        retrieval.Exhausted = true;
                        WriteRetrievalState(txn, retrieval);
                        await db.SaveChangesAsync(ct);
                        exhausted++;
                        await TryPublishAsync(_scopeFactory, SettlementEventsTopic, new
                        {
                            eventType = "ACK_RETRIEVAL_EXHAUSTED",
                            uetr = txn.Uetr,
                            paymentId = txn.PaymentId,
                            attempts = retrieval.Attempts,
                            severity = "HIGH",
                            occurredAt = DateTime.UtcNow
                        }, ct);
                    }
                    continue;
                }

                // 3) Active retrieval: ask the rail what it knows. The attempt
                // budget is consumed only when the tracker was genuinely asked —
                // a configuration outage (missing key, unreachable tracker) must
                // not burn retries, because exhaustion caused by our own wiring
                // defect would permanently abandon payments the rail may have
                // already answered.
                attempted++;
<<<<<<< origin/main
                retrieval.LastAttemptAtUtc = DateTime.UtcNow;
=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

                GpiStatusProbe? probe = null;
                var railQueried = false;
                if (!gpiUnavailable)
                {
                    try
                    {
                        var info = await gpi.TrackPaymentAsync(txn.Uetr!);
<<<<<<< origin/main
                        railQueried = true;
=======
                        retrieval.Attempts++;
                        retrieval.LastAttemptAtUtc = DateTime.UtcNow;
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                        if (info is not null && !string.IsNullOrWhiteSpace(info.Status))
                        {
                            probe = new GpiStatusProbe(
                                info.Status,
                                info.LastUpdated == default ? DateTime.UtcNow : DateTime.SpecifyKind(info.LastUpdated, DateTimeKind.Utc));
                        }
                    }
                    catch (Exception ex)
                    {
                        // Missing API key / unreachable tracker — fail the item,
                        // keep the cycle alive. Flag avoids log spam per cycle.
                        // Infra failures do not consume the bounded attempt budget:
                        // only a completed rail query counts as an attempt.
                        gpiUnavailable = true;
                        retrieval.LastError = $"gpi tracker unavailable: {ex.Message}";
                        _logger.LogWarning(ex,
                            "gpi tracker unavailable for UETR {Uetr}; skipping remaining probes this cycle",
                            txn.Uetr);
                    }
                }

                if (railQueried)
                {
                    retrieval.Attempts++;
                }

                if (probe is not null)
                {
                    retrieval.LastGpiStatus = probe.Status;
                    retrieved++;

                    // Network-originated evidence → PCF. The engine decides
                    // whether it advances anything; we never interpret it.
                    if (!string.IsNullOrWhiteSpace(pcfUrl))
                    {
                        retrieval.LastPcfAccepted = await SubmitToPcfAsync(
                            httpFactory, pcfUrl, txn, probe, ct);
                    }
                }

                WriteRetrievalState(txn, retrieval);
                await db.SaveChangesAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Ack retrieval failed for settlement {SettlementId} uetr={Uetr}",
                    txn.Id, txn.Uetr);
            }
        }

        if (attempted > 0 || confirmed > 0)
        {
            _logger.LogInformation(
                "Ack retrieval cycle: awaiting={Awaiting}, attempted={Attempted}, " +
                "bankConfirmed={Confirmed}, gpiStatuses={Retrieved}, exhausted={Exhausted}.",
                awaiting.Count, attempted, confirmed, retrieved, exhausted);

            await TryPublishAsync(_scopeFactory, SettlementEventsTopic, new
            {
                eventType = "ACK_RETRIEVAL_CYCLE",
                awaiting = awaiting.Count,
                attempted,
                bankConfirmed = confirmed,
                gpiStatusesRetrieved = retrieved,
                exhausted,
                occurredAt = DateTime.UtcNow
            }, ct);
        }
    }

    private async Task<bool> SubmitToPcfAsync(
        IHttpClientFactory httpFactory, string pcfUrl,
        SettlementTransactionEntity txn, GpiStatusProbe probe, CancellationToken ct)
    {
        try
        {
            var client = httpFactory.CreateClient();
            var observationId = $"gpi-{txn.Uetr}-{probe.Status}-{probe.ObservedAtUtc.Ticks}";
            var payloadHash = Convert.ToHexString(
                SHA256.HashData(Encoding.UTF8.GetBytes(
                    $"{txn.Uetr}|{probe.Status}|{probe.ObservedAtUtc:O}"))).ToLowerInvariant();

            var body = new
            {
                reference = new
                {
                    uetr = txn.Uetr,
                    railIdentifier = "swift"
                },
                evidenceType = "SwiftGpiStatus",
                observation = new
                {
                    observationId,
                    observerId = "ack-retrieval-worker",
                    subjectRef = txn.Uetr,
                    kind = "PaymentStatusMessage",
                    source = "swift-gpi-tracker",
                    provenanceClass = "IndependentObserver",
                    payloadHash,
                    capturedAtUtc = probe.ObservedAtUtc,
                    receivedAtUtc = DateTime.UtcNow,
                    channel = "gpi-api",
                    rawRef = probe.Status
                }
            };

            var response = await client.PostAsJsonAsync(
                $"{pcfUrl.TrimEnd('/')}/payments/evidence", body, ct);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "PCF evidence submission failed for UETR {Uetr}", txn.Uetr);
            return false;
        }
    }

    private static RetrievalState ReadRetrievalState(string? metadataJson)
    {
        if (string.IsNullOrWhiteSpace(metadataJson))
            return new RetrievalState();
        try
        {
            using var doc = JsonDocument.Parse(metadataJson);
            if (doc.RootElement.TryGetProperty("ackRetrieval", out var el))
            {
                return new RetrievalState
                {
                    Attempts = el.TryGetProperty("attempts", out var a) ? a.GetInt32() : 0,
                    LastAttemptAtUtc = el.TryGetProperty("lastAttemptAtUtc", out var t)
                        && t.TryGetDateTime(out var dt) ? dt : null,
                    LastGpiStatus = el.TryGetProperty("lastGpiStatus", out var s)
                        ? s.GetString() : null,
                    LastPcfAccepted = el.TryGetProperty("lastPcfAccepted", out var p)
                        && p.ValueKind is JsonValueKind.True,
                    LastError = el.TryGetProperty("lastError", out var e)
                        ? e.GetString() : null,
                    Exhausted = el.TryGetProperty("exhausted", out var x)
                        && x.ValueKind is JsonValueKind.True,
                    ReopenedCount = el.TryGetProperty("reopenedCount", out var r)
                        ? r.GetInt32() : 0,
                };
            }
        }
        catch (JsonException) { /* malformed metadata — treat as fresh state */ }
        return new RetrievalState();
    }

    private static void WriteRetrievalState(SettlementTransactionEntity txn, RetrievalState state)
    {
        JsonElement? existing = null;
        if (!string.IsNullOrWhiteSpace(txn.Metadata))
        {
            try { existing = JsonDocument.Parse(txn.Metadata).RootElement.Clone(); }
            catch (JsonException) { /* keep non-JSON metadata untouched below */ }
        }

        var merged = new Dictionary<string, JsonElement>();
        if (existing is { ValueKind: JsonValueKind.Object } root)
        {
            foreach (var prop in root.EnumerateObject())
                merged[prop.Name] = prop.Value.Clone();
        }

        merged["ackRetrieval"] = JsonSerializer.SerializeToElement(new
        {
            attempts = state.Attempts,
            lastAttemptAtUtc = state.LastAttemptAtUtc,
            lastGpiStatus = state.LastGpiStatus,
            lastPcfAccepted = state.LastPcfAccepted,
            lastError = state.LastError,
            exhausted = state.Exhausted,
            reopenedCount = state.ReopenedCount,
        });

        txn.Metadata = JsonSerializer.Serialize(merged);
    }

    private static async Task TryPublishAsync(
        IServiceScopeFactory scopeFactory, string topic, object payload, CancellationToken ct)
    {
        try
        {
            await using var scope = scopeFactory.CreateAsyncScope();
            var publisher = scope.ServiceProvider.GetRequiredService<IEventPublisher>();
            await publisher.PublishAsync(topic, payload, ct);
        }
        catch (Exception ex)
        {
            // Publishing must never kill the worker.
            var logger = scopeFactory.CreateScope().ServiceProvider
                .GetRequiredService<ILogger<AckRetrievalWorker>>();
            logger.LogError(ex, "Failed to publish ack-retrieval event to {Topic}", topic);
        }
    }

    private sealed record GpiStatusProbe(string Status, DateTime ObservedAtUtc);

    private sealed class RetrievalState
    {
        public int Attempts { get; set; }
        public DateTime? LastAttemptAtUtc { get; set; }
        public string? LastGpiStatus { get; set; }
        public bool LastPcfAccepted { get; set; }
        public string? LastError { get; set; }
        public bool Exhausted { get; set; }
        public int ReopenedCount { get; set; }
    }
}
