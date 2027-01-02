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

                // 2) Durable, bounded retry state — append-only journal first,
                // legacy row metadata as fallback for pre-migration rows.
                var retrieval = await ReadRetrievalStateAsync(db, txn, ct);
                if (retrieval.Exhausted || retrieval.Attempts >= maxAttempts)
                {
                    if (!retrieval.Exhausted)
                    {
                        retrieval.Exhausted = true;
                        await AppendRetrievalEventAsync(db, txn, retrieval, ct);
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

                // 3) Active retrieval: ask the rail what it knows.
                attempted++;
                retrieval.LastAttemptAtUtc = DateTime.UtcNow;

                GpiStatusProbe? probe = null;
                var railQueried = false;
                if (!gpiUnavailable)
                {
                    try
                    {
                        var info = await gpi.TrackPaymentAsync(txn.Uetr!);
                        railQueried = true;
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

                await AppendRetrievalEventAsync(db, txn, retrieval, ct);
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
                };
            }
        }
        catch (JsonException) { /* malformed metadata — treat as fresh state */ }
        return new RetrievalState();
    }

    private static async Task AppendRetrievalEventAsync(
        FabricDbContext db, SettlementTransactionEntity txn, RetrievalState state, CancellationToken ct)
    {
        // Append-only stage journal: the retrieval state is durable evidence, but
        // writing it as an UPDATE on the shared settlement row serialised every
        // pod's cycle on the same hot row. An INSERT contends on nothing.
        var payload = JsonSerializer.Serialize(new
        {
            attempts = state.Attempts,
            lastAttemptAtUtc = state.LastAttemptAtUtc,
            lastGpiStatus = state.LastGpiStatus,
            lastPcfAccepted = state.LastPcfAccepted,
            lastError = state.LastError,
            exhausted = state.Exhausted,
        });
        await db.Database.ExecuteSqlInterpolatedAsync($"""
            INSERT INTO fabric.settlement_transaction_events
                (transaction_id, event_key, actor, payload)
            VALUES ({txn.Id}, {"ackRetrieval"}, {"ack-retrieval-worker"}, {payload})
            """, ct);
    }

    private static async Task<RetrievalState> ReadRetrievalStateAsync(
        FabricDbContext db, SettlementTransactionEntity txn, CancellationToken ct)
    {
        try
        {
            var payload = await db.Database
                .SqlQuery<string>($"""
                    SELECT TOP 1 payload AS [Value] FROM fabric.settlement_transaction_events
                    WHERE transaction_id = {txn.Id} AND event_key = {"ackRetrieval"}
                    ORDER BY recorded_at DESC
                    """)
                .FirstOrDefaultAsync(ct);
            if (!string.IsNullOrWhiteSpace(payload))
            {
                var el = JsonDocument.Parse(payload).RootElement;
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
                };
            }
        }
        catch (Exception)
        {
            // Journal unreadable (pre-migration DB or transient fault) — fall
            // through to the legacy row-metadata path; retrieval state is
            // bounded-state, never financial evidence.
        }
        return ReadRetrievalState(txn.Metadata);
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
    }
}
