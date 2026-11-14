using System;
using System.Collections.Generic;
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
    /// Live consumer for the unified settlement boundary: subscribes to the
    /// Service Bus topics emitted by the RTN acknowledgement watcher and the
    /// QGM bank-truth layer, and projects them into payment_finalities.
    /// Without this consumer the events are published and discarded.
    /// Fail-visible: projection errors are logged + audited, never swallowed.
    /// </summary>
    public sealed class RtnAckProjectionConsumer : BackgroundService
    {
        /// <summary>Service Bus subscription name owned by this consumer.</summary>
        public const string SubscriptionName = "korenet-api-rtn-projection";

        private readonly IMessageBus _bus;
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILogger<RtnAckProjectionConsumer> _logger;

        public RtnAckProjectionConsumer(
            IMessageBus bus,
            IServiceScopeFactory scopeFactory,
            ILogger<RtnAckProjectionConsumer> logger)
        {
            _bus = bus;
            _scopeFactory = scopeFactory;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            // Each topic gets its own subscription attempt so one missing entity
            // never starves the others, and retries never double-subscribe.
            var subscriptions = new Dictionary<string, Func<Task>>
            {
                ["rtn.ack.observed"] = () => _bus.SubscribeToTopicAsync<RtnAckEvent>(
                    "rtn.ack.observed", SubscriptionName, evt => OnAckAsync(evt, isRejection: false)),
                ["rtn.ack.rejected"] = () => _bus.SubscribeToTopicAsync<RtnAckEvent>(
                    "rtn.ack.rejected", SubscriptionName, evt => OnAckAsync(evt, isRejection: true)),
                ["qgm.banktruth.candidate"] = () => _bus.SubscribeToTopicAsync<QgmTruthVerdictEvent>(
                    "qgm.banktruth.candidate", SubscriptionName, evt => OnTruthVerdictAsync(evt, isCandidate: true)),
                ["qgm.banktruth.contradicted"] = () => _bus.SubscribeToTopicAsync<QgmTruthVerdictEvent>(
                    "qgm.banktruth.contradicted", SubscriptionName, evt => OnTruthVerdictAsync(evt, isCandidate: false)),
                ["rtn.ack.overdue"] = () => _bus.SubscribeToTopicAsync<RtnAckEvent>(
                    "rtn.ack.overdue", SubscriptionName, OnOverdueAsync),
            };
            var active = new HashSet<string>(StringComparer.Ordinal);

            while (!stoppingToken.IsCancellationRequested && active.Count < subscriptions.Count)
            {
                foreach (var (topic, subscribe) in subscriptions)
                {
                    if (active.Contains(topic))
                        continue;
                    try
                    {
                        await subscribe();
                        active.Add(topic);
                        _logger.LogInformation("RTN/QGM projection consumer subscribed to {Topic}", topic);
                    }
                    catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                    {
                        return;
                    }
                    catch (Exception ex)
                    {
                        // Offline/degraded bus or missing entity — retry rather
                        // than die silently; the gap stays visible in the logs.
                        _logger.LogError(ex, "RTN/QGM projection subscription to {Topic} failed; retrying in 60s", topic);
                    }
                }

                if (active.Count < subscriptions.Count)
                {
                    try { await Task.Delay(TimeSpan.FromSeconds(60), stoppingToken); }
                    catch (OperationCanceledException) { return; }
                }
            }

            try { await Task.Delay(Timeout.Infinite, stoppingToken); }
            catch (OperationCanceledException) { }
        }

        private async Task OnAckAsync(RtnAckEvent evt, bool isRejection)
        {
            using var scope = _scopeFactory.CreateScope();
            var projection = scope.ServiceProvider.GetRequiredService<IRtnFinalityProjectionService>();
            var audit = scope.ServiceProvider.GetRequiredService<IAuditTrail>();

            var input = new RtnFinalityProjectionInput
            {
                Uetr = evt.Uetr,
                InstructionId = evt.WatchedRef,
                ProviderReference = evt.AckReference ?? evt.AckRowKey,
                UpstreamDigest = evt.EvidenceHash,
                BankCode = evt.AckBankBic ?? evt.OutboundReceiverBic,
                NodeId = evt.Watcher,
                RtnClass = isRejection ? "REJECTION" : "POSTING_ACCEPTED",
                CorrelationId = evt.OutboundMessageId,
                ObservedAt = evt.ReceivedAt?.UtcDateTime ?? DateTime.UtcNow
            };

            try
            {
                if (isRejection)
                {
                    // Rejections anchor tracking + audit — never promoted.
                    await projection.EnsureTrackedAsync(input);
                }
                else
                {
                    await projection.ProjectPostingAcceptanceAsync(input);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RTN ack projection failed for {Ref} uetr {Uetr}", evt.WatchedRef, evt.Uetr);
                await audit.LogAsync("RtnAckProjectionFailed", new
                {
                    evt.WatchedRef,
                    evt.Uetr,
                    isRejection,
                    error = ex.Message
                });
            }
        }

        /// <summary>SLA breach on an outbound ref that never got an ack.
        /// Anchored at Tracked level with an ACK_OVERDUE class so the breach
        /// is queryable in the boundary — never promotes, never settles.</summary>
        private async Task OnOverdueAsync(RtnAckEvent evt)
        {
            using var scope = _scopeFactory.CreateScope();
            var projection = scope.ServiceProvider.GetRequiredService<IRtnFinalityProjectionService>();
            var audit = scope.ServiceProvider.GetRequiredService<IAuditTrail>();

            var input = new RtnFinalityProjectionInput
            {
                Uetr = evt.Uetr,
                InstructionId = evt.WatchedRef,
                ProviderReference = evt.OutboundMessageId,
                BankCode = evt.OutboundReceiverBic ?? evt.ReceiverBic,
                NodeId = evt.Watcher,
                RtnClass = "ACK_OVERDUE",
                CorrelationId = evt.OutboundMessageId,
                ObservedAt = evt.ObservedAt?.UtcDateTime ?? DateTime.UtcNow
            };

            try
            {
                await projection.EnsureTrackedAsync(input);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RTN overdue projection failed for {Ref} uetr {Uetr}", evt.WatchedRef, evt.Uetr);
                await audit.LogAsync("RtnOverdueProjectionFailed", new { evt.WatchedRef, evt.Uetr, error = ex.Message });
            }
        }

        private async Task OnTruthVerdictAsync(QgmTruthVerdictEvent evt, bool isCandidate)
        {
            using var scope = _scopeFactory.CreateScope();
            var projection = scope.ServiceProvider.GetRequiredService<IRtnFinalityProjectionService>();
            var audit = scope.ServiceProvider.GetRequiredService<IAuditTrail>();

            var input = new RtnFinalityProjectionInput
            {
                KoreId = evt.KoreId,
                RtnClass = isCandidate ? "QGM_BANKTRUTH_CANDIDATE" : "QGM_BANKTRUTH_CONTRADICTED",
                CorrelationId = evt.Source,
                ObservedAt = DateTime.UtcNow
            };

            try
            {
                if (isCandidate)
                {
                    // Full bank-truth candidate = all settlement conditions met
                    // and reconciled — deepest lawful walk.
                    await projection.ProjectBeneficiaryCreditAsync(input);
                }
                else
                {
                    // Contradicted truth anchors the row for exception handling;
                    // it is never promoted to settled.
                    await projection.EnsureTrackedAsync(input);
                    await audit.LogAsync("QgmTruthContradicted", new
                    {
                        evt.KoreId,
                        evt.Contradictions,
                        source = evt.Source
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "QGM truth projection failed for {KoreId}", evt.KoreId);
                await audit.LogAsync("QgmTruthProjectionFailed", new { evt.KoreId, error = ex.Message });
            }
        }

        private sealed class RtnAckEvent
        {
            [JsonPropertyName("watchedRef")] public string? WatchedRef { get; set; }
            [JsonPropertyName("outboundMessageId")] public string? OutboundMessageId { get; set; }
            [JsonPropertyName("uetr")] public string? Uetr { get; set; }
            [JsonPropertyName("outboundReceiverBic")] public string? OutboundReceiverBic { get; set; }
            [JsonPropertyName("ackSurface")] public string? AckSurface { get; set; }
            [JsonPropertyName("ackRowKey")] public string? AckRowKey { get; set; }
            [JsonPropertyName("ackBankBic")] public string? AckBankBic { get; set; }
            [JsonPropertyName("ackMessageType")] public string? AckMessageType { get; set; }
            [JsonPropertyName("ackReference")] public string? AckReference { get; set; }
            [JsonPropertyName("evidenceHash")] public string? EvidenceHash { get; set; }
            [JsonPropertyName("watcher")] public string? Watcher { get; set; }
            [JsonPropertyName("receivedAt")] public DateTimeOffset? ReceivedAt { get; set; }
            // overdue-event fields (rtn.ack.overdue payload)
            [JsonPropertyName("receiverBic")] public string? ReceiverBic { get; set; }
            [JsonPropertyName("sentAt")] public DateTimeOffset? SentAt { get; set; }
            [JsonPropertyName("slaHours")] public double? SlaHours { get; set; }
            [JsonPropertyName("observedAt")] public DateTimeOffset? ObservedAt { get; set; }
        }

        private sealed class QgmTruthVerdictEvent
        {
            [JsonPropertyName("koreId")] public string? KoreId { get; set; }
            [JsonPropertyName("isCandidate")] public bool IsCandidate { get; set; }
            [JsonPropertyName("missing")] public string[]? Missing { get; set; }
            [JsonPropertyName("contradictions")] public string[]? Contradictions { get; set; }
            [JsonPropertyName("source")] public string? Source { get; set; }
        }
    }
}
