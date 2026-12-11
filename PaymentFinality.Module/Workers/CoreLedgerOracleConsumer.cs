using System;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using PaymentFinality.Module.Services;

namespace PaymentFinality.Module.Workers
{
    /// <summary>
    /// The oracle pickup for the core-ledger write path (owner instruction 2026-12-03):
    /// universal-settlement consumes every TRN envelope broadcast on the
    /// core-ledger-entries topic. Each message is a dispatch trigger — never execution
    /// evidence. The consumer anchors the posting in the finality boundary
    /// (CORE_LEDGER_POSTED class) and audits the pickup with the bank-filter fields so
    /// per-bank dispatchers can act on debtorBank/creditorBank. Fail-visible: errors are
    /// logged + audited, never swallowed.
    /// </summary>
    public sealed class CoreLedgerOracleConsumer : BackgroundService
    {
        /// <summary>Service Bus subscription owned by the oracle (universal-settlement).</summary>
        public const string SubscriptionName = "universal-settlement-oracle";
        public const string TopicName = "core-ledger-entries";

        private readonly IMessageBus _bus;
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILogger<CoreLedgerOracleConsumer> _logger;

        public CoreLedgerOracleConsumer(
            IMessageBus bus,
            IServiceScopeFactory scopeFactory,
            ILogger<CoreLedgerOracleConsumer> logger)
        {
            _bus = bus;
            _scopeFactory = scopeFactory;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await _bus.SubscribeToTopicAsync<CoreLedgerEntryEvent>(
                        TopicName, SubscriptionName, OnEntryAsync);
                    _logger.LogInformation("ORACLE: subscribed to {Topic} as {Subscription} — core-ledger dispatch triggers live", TopicName, SubscriptionName);
                    break;
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    return;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "ORACLE: subscription to {Topic} failed; retrying in 60s — core-ledger writes are NOT being picked up meanwhile", TopicName);
                    try { await Task.Delay(TimeSpan.FromSeconds(60), stoppingToken); }
                    catch (OperationCanceledException) { return; }
                }
            }

            try { await Task.Delay(Timeout.Infinite, stoppingToken); }
            catch (OperationCanceledException) { }
        }

        private async Task OnEntryAsync(CoreLedgerEntryEvent evt)
        {
            using var scope = _scopeFactory.CreateScope();
            var projection = scope.ServiceProvider.GetRequiredService<IRtnFinalityProjectionService>();
            var audit = scope.ServiceProvider.GetRequiredService<IAuditTrail>();

            _logger.LogInformation(
                "ORACLE: picked up core-ledger TRN {Trn} — {Amount} {Currency} debtorBank={DebtorBank} creditorBank={CreditorBank} rail={Rail}",
                evt.Trn, evt.Amount, evt.Currency, evt.DebtorBank, evt.CreditorBank, evt.Rail);

            try
            {
                // Anchor in the finality boundary as a dispatch trigger — this is NOT
                // settlement evidence and must never promote a row on its own.
                await projection.EnsureTrackedAsync(new RtnFinalityProjectionInput
                {
                    KoreId = evt.KoreId ?? evt.Trn,
                    InstructionId = evt.TransactionId,
                    ProviderReference = evt.SettlementRef,
                    BankCode = evt.CreditorBank,
                    Amount = evt.Amount,
                    Currency = evt.Currency,
                    NodeId = "universal-settlement-oracle",
                    RtnClass = "CORE_LEDGER_POSTED",
                    CorrelationId = evt.CorrelationId ?? evt.TransactionId,
                    ObservedAt = evt.PostedAt?.UtcDateTime ?? DateTime.UtcNow
                });

                await audit.LogAsync("OracleCoreLedgerPickup", new
                {
                    trn = evt.Trn,
                    evt.KoreId,
                    evt.TransactionId,
                    evt.Amount,
                    evt.Currency,
                    evt.DebtorBank,
                    evt.CreditorBank,
                    evt.Rail,
                    evt.SettlementRef,
                    evt.OrchestrationId,
                    dispatchTrigger = true
                });

                // Hand the dispatch trigger to the bank-side proxy: the proxy at the
                // debtor bank consumes rail-events on its own subscription, filters on
                // bankId, forwards inward and emits the RTN evidence on acceptance.
                // The sending bank is the debtor — it is the side that must execute.
                if (!string.IsNullOrWhiteSpace(evt.DebtorBank))
                {
                    var instruction = new
                    {
                        eventType = "PAYMENT_INSTRUCTION",
                        bankId = evt.DebtorBank,
                        trn = evt.Trn,
                        koreId = evt.KoreId,
                        instructionId = evt.TransactionId,
                        correlationId = evt.CorrelationId ?? evt.TransactionId,
                        amount = evt.Amount,
                        currency = evt.Currency,
                        debtorBank = evt.DebtorBank,
                        creditorBank = evt.CreditorBank,
                        rail = evt.Rail,
                        settlementRef = evt.SettlementRef,
                        source = "universal-settlement-oracle",
                        orchestrationId = evt.OrchestrationId
                    };
                    await _bus.PublishAsync("rail-events", instruction, $"{evt.Trn}-dispatch");
                    await audit.LogAsync("OracleDispatchPublished", new
                    {
                        trn = evt.Trn,
                        bankId = evt.DebtorBank,
                        topic = "rail-events"
                    });
                    _logger.LogInformation(
                        "ORACLE: dispatch instruction for TRN {Trn} published to rail-events for bank {Bank}",
                        evt.Trn, evt.DebtorBank);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ORACLE: pickup processing failed for TRN {Trn}", evt.Trn);
                await audit.LogAsync("OracleCoreLedgerPickupFailed", new { trn = evt.Trn, evt.TransactionId, error = ex.Message });
            }
        }

        private sealed class CoreLedgerEntryEvent
        {
            [JsonPropertyName("eventType")] public string? EventType { get; set; }
            [JsonPropertyName("trn")] public string? Trn { get; set; }
            [JsonPropertyName("koreId")] public string? KoreId { get; set; }
            [JsonPropertyName("orchestrationId")] public string? OrchestrationId { get; set; }
            [JsonPropertyName("transactionId")] public string? TransactionId { get; set; }
            [JsonPropertyName("correlationId")] public string? CorrelationId { get; set; }
            [JsonPropertyName("amount")] public decimal Amount { get; set; }
            [JsonPropertyName("currency")] public string? Currency { get; set; }
            [JsonPropertyName("debtorBank")] public string? DebtorBank { get; set; }
            [JsonPropertyName("creditorBank")] public string? CreditorBank { get; set; }
            [JsonPropertyName("rail")] public string? Rail { get; set; }
            [JsonPropertyName("settlementRef")] public string? SettlementRef { get; set; }
            [JsonPropertyName("lickSignature")] public string? LickSignature { get; set; }
            [JsonPropertyName("postedAt")] public DateTimeOffset? PostedAt { get; set; }
        }
    }
}
