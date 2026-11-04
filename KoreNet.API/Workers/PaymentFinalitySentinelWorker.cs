using KoreNet.API.Messaging;
using PaymentFinality.Module.Entities;
using PaymentFinality.Module.Services;

namespace KoreNet.API.Workers;

/// <summary>
/// Payment Finality Sentinel — the always-on driver for the post-settlement
/// monitoring plane.
///
/// The module services (<see cref="ISettlementSentinelService"/> /
/// <see cref="IPostingSentinelService"/>) are scoped services with no hosted
/// loop of their own — without this worker nothing ever calls
/// MonitorSettlementAsync/MonitorPostingAsync, so SLA breaches, sentinel
/// alerts, 6-tier escalations and Service Bus notifications never fire even
/// though the code is all registered. This worker supplies the missing
/// heartbeat:
///
///   1. Scan payments awaiting interbank settlement (INSTRUCTION_ACCEPTED,
///      not yet InterbankSettled) — monitor each; SLA breach → SentinelAlert +
///      IEscalationService + Service Bus notification (handled inside the
///      sentinel service).
///   2. Scan payments awaiting GL posting (TREASURY_BOOKED, not GLPosted) —
///      monitor each.
///   3. Scan payments awaiting sub-ledger posting (GL_POSTED, not
///      SubledgerPosted) — monitor each.
///
/// Rows enter the monitor set when the Universal Settlement rail (or the
/// finality API) mints a finality row and records instruction acceptance.
/// A breach emits a compact ops event on <c>settlement-events</c> so
/// dashboards/Teams bridges see the same signal the escalation service sent.
///
/// Fail-closed: a cycle-level failure is logged and published as an error
/// event; per-item failures never stop the sweep. The worker never fabricates
/// settlement/posting confirmation — it only observes state and escalates
/// missing evidence.
/// </summary>
public sealed class PaymentFinalitySentinelWorker : BackgroundService
{
    /// <summary>Topic where breach summaries and cycle failures are published.</summary>
    private const string SettlementEventsTopic = "settlement-events";
    private const string PaymentErrorsTopic = "korenet-payment-errors";

    private const int BatchLimit = 200;

    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IEventPublisher _eventPublisher;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PaymentFinalitySentinelWorker> _logger;

    public PaymentFinalitySentinelWorker(
        IServiceScopeFactory scopeFactory,
        IEventPublisher eventPublisher,
        IConfiguration configuration,
        ILogger<PaymentFinalitySentinelWorker> logger)
    {
        _scopeFactory = scopeFactory;
        _eventPublisher = eventPublisher;
        _configuration = configuration;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var intervalSeconds = Math.Max(15,
            _configuration.GetValue("Finality:SentinelIntervalSeconds", 60));

        _logger.LogInformation(
            "PaymentFinalitySentinelWorker started. Poll interval={Interval}s, batch={Batch}.",
            intervalSeconds, BatchLimit);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await RunSentinelCycleAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unhandled error in PaymentFinalitySentinelWorker cycle");
                await TryPublishAsync(PaymentErrorsTopic, new
                {
                    eventType = "FINALITY_SENTINEL_CYCLE_FAILED",
                    error = ex.Message,
                    occurredAt = DateTime.UtcNow
                }, stoppingToken);
            }

            await Task.Delay(TimeSpan.FromSeconds(intervalSeconds), stoppingToken);
        }

        _logger.LogInformation("PaymentFinalitySentinelWorker stopping.");
    }

    private async Task RunSentinelCycleAsync(CancellationToken ct)
    {
        // Async scope: FinalityNotificationService in the graph implements
        // IAsyncDisposable - synchronous Dispose() throws InvalidOperationException.
        await using var scope = _scopeFactory.CreateAsyncScope();
        var settlementSentinel = scope.ServiceProvider.GetRequiredService<ISettlementSentinelService>();
        var postingSentinel = scope.ServiceProvider.GetRequiredService<IPostingSentinelService>();

        var settlementBreaches = 0;
        var postingBreaches = 0;
        var monitored = 0;

        // 1) Interbank settlement window — INSTRUCTION_ACCEPTED, not yet settled.
        foreach (var payment in await settlementSentinel.GetAwaitingSettlementAsync(BatchLimit, ct))
        {
            monitored++;
            var result = await MonitorItemAsync(
                () => settlementSentinel.MonitorSettlementAsync(payment.KoreId, ct),
                payment.KoreId, "SETTLEMENT");
            if (result?.SlaBreached == true) settlementBreaches++;
        }

        // 2) GL posting window — TREASURY_BOOKED, not yet GL posted.
        foreach (var payment in await postingSentinel.GetAwaitingGLPostingAsync(BatchLimit, ct))
        {
            monitored++;
            var result = await MonitorItemAsync(
                () => postingSentinel.MonitorPostingAsync(payment.KoreId, ct),
                payment.KoreId, "GL_POSTING");
            if (result?.SlaBreached == true) postingBreaches++;
        }

        // 3) Sub-ledger posting window — GL_POSTED, not yet sub-ledger posted.
        foreach (var payment in await postingSentinel.GetAwaitingSubledgerPostingAsync(BatchLimit, ct))
        {
            monitored++;
            var result = await MonitorItemAsync(
                () => postingSentinel.MonitorPostingAsync(payment.KoreId, ct),
                payment.KoreId, "SUBLEDGER_POSTING");
            if (result?.SlaBreached == true) postingBreaches++;
        }

        if (monitored > 0 || settlementBreaches > 0 || postingBreaches > 0)
        {
            _logger.LogInformation(
                "Finality sentinel cycle complete: monitored={Monitored}, settlementBreaches={SB}, postingBreaches={PB}.",
                monitored, settlementBreaches, postingBreaches);
        }

        if (settlementBreaches + postingBreaches > 0)
        {
            await TryPublishAsync(SettlementEventsTopic, new
            {
                eventType = "FINALITY_SENTINEL_BREACH_SUMMARY",
                monitored,
                settlementBreaches,
                postingBreaches,
                severity = "HIGH",
                occurredAt = DateTime.UtcNow
            }, ct);
        }
    }

    private async Task<PaymentFinality.Module.Models.SentinelMonitorResult?> MonitorItemAsync(
        Func<Task<PaymentFinality.Module.Models.SentinelMonitorResult>> monitor,
        string koreId,
        string window)
    {
        try
        {
            return await monitor();
        }
        catch (Exception ex)
        {
            // A single item failure must not starve the rest of the sweep.
            _logger.LogError(ex, "Sentinel monitor failed for {KoreId} in {Window} window", koreId, window);
            return null;
        }
    }

    private async Task TryPublishAsync(string topic, object payload, CancellationToken ct)
    {
        try
        {
            await _eventPublisher.PublishAsync(topic, payload, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to publish sentinel event to {Topic}", topic);
        }
    }
}
