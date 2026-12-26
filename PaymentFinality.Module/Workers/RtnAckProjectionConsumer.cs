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

        private static string Correlation(RtnFinalityProjectionInput input)
            => Array.Find(new[] { input.CorrelationId, input.KoreId, input.InstructionId, input.Uetr },
                value => !string.IsNullOrWhiteSpace(value)) ?? Guid.NewGuid().ToString("D");

        private static async Task RecordProjectionOutcomeAsync(IAuditTrail audit,
            RtnFinalityProjectionInput input, RtnFinalityProjectionResult result)
        {
            if (!result.EntityFound)
                throw new InvalidOperationException("Correlated finality record is not available; retry the observation.");
            if (string.IsNullOrWhiteSpace(result.BlockReason)) return;
            var correlationId = Correlation(input);
            await audit.LogAsync("RtnProjectionObservedWithoutPromotion", new
                {
                    eventType = "RtnProjectionObservedWithoutPromotion",
                    correlationId,
                    causationId = Array.Find(new[] { input.InstructionId, input.KoreId }, value => !string.IsNullOrWhiteSpace(value)) ?? correlationId,
                    timestampUtc = DateTime.UtcNow,
                    koreId = result.KoreId ?? input.KoreId,
                    input.InstructionId,
                    input.UpstreamDigest,
                    input.ProviderReference,
                    input.RtnClass,
                    input.ObservedAt,
                    result.FinalState,
                    promoted = false,
                    reasonCode = "PROJECTION_NOT_ADVANCED"
                });
        }

        private async Task ReportProjectionFailureAsync(IAuditTrail audit, string eventType,
            RtnFinalityProjectionInput input, Exception error)
        {
            var correlationId = Correlation(input);
            var failure = new
            {
                eventType,
                correlationId,
                causationId = Array.Find(new[] { input.InstructionId, input.KoreId }, value => !string.IsNullOrWhiteSpace(value)) ?? correlationId,
                timestampUtc = DateTime.UtcNow,
                category = "settlement",
                source = nameof(RtnAckProjectionConsumer),
                input.KoreId,
                input.InstructionId,
                input.Uetr,
                input.RtnClass,
                errorType = error.GetType().Name,
                outcome = "PROCESSING_FAILED_RETRY_REQUIRED"
            };
            _logger.LogError("RTN projection failure {EventType}; correlationId={CorrelationId}; errorType={ErrorType}",
                eventType, correlationId, failure.errorType);
            try
            {
                await audit.LogAsync(eventType, failure);
            }
            catch (Exception auditError)
            {
                _logger.LogError("RTN projection failure audit unavailable; correlationId={CorrelationId}; errorType={ErrorType}",
                    correlationId, auditError.GetType().Name);
            }
            try
            {
                var messageId = "rtn-projection-failed:" + Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                    System.Text.Encoding.UTF8.GetBytes($"{eventType}|{correlationId}|{input.KoreId}|{input.InstructionId}|{input.Uetr}|{input.RtnClass}|{input.ProviderReference}|{input.UpstreamDigest}")));
                if (!await _bus.TryPublishAsync("korenet-settlement-errors", failure, messageId))
                    _logger.LogError("RTN projection error notification skipped; correlationId={CorrelationId}", correlationId);
            }
            catch (Exception deliveryError)
            {
                _logger.LogError("RTN projection error notification unavailable; correlationId={CorrelationId}; errorType={ErrorType}",
                    correlationId, deliveryError.GetType().Name);
            }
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
                RtnFinalityProjectionResult result;
                if (isRejection)
                {
                    // Rejections anchor tracking + audit — never promoted.
                    result = await projection.EnsureTrackedAsync(input);
                }
                else
                {
                    result = await projection.ProjectPostingAcceptanceAsync(input);
                }
                await RecordProjectionOutcomeAsync(audit, input, result);
            }
            catch (Exception ex)
            {
                await ReportProjectionFailureAsync(audit, "RtnAckProjectionFailed", input, ex);
                throw new InvalidOperationException("RTN projection failed; broker redelivery is required.", ex);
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
                var result = await projection.EnsureTrackedAsync(input);
                await RecordProjectionOutcomeAsync(audit, input, result);
            }
            catch (Exception ex)
            {
                await ReportProjectionFailureAsync(audit, "RtnOverdueProjectionFailed", input, ex);
                throw new InvalidOperationException("RTN projection failed; broker redelivery is required.", ex);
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
                CorrelationId = string.IsNullOrWhiteSpace(evt.CorrelationId) ? evt.KoreId : evt.CorrelationId,
                ObservedAt = DateTime.UtcNow
            };

            try
            {
                // A QGM candidate is derived from the same RTN callback that
                // already ran its own projection — re-walking credit from it
                // would be internal self-confirmation, not independent
                // evidence, and the verdict carries no amount, issuer or
                // digest. Both outcomes anchor tracking + audit only.
                var result = await projection.EnsureTrackedAsync(input);
                await RecordProjectionOutcomeAsync(audit, input, result);
                await audit.LogAsync(isCandidate ? "QgmTruthCandidateObserved" : "QgmTruthContradicted", new
                {
                    evt.KoreId,
                    evt.Missing,
                    evt.Contradictions,
                    source = evt.Source,
                    promoted = false
                });
            }
            catch (Exception ex)
            {
                await ReportProjectionFailureAsync(audit, "QgmTruthProjectionFailed", input, ex);
                throw new InvalidOperationException("RTN projection failed; broker redelivery is required.", ex);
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
            [JsonPropertyName("correlationId")] public string? CorrelationId { get; set; }
            [JsonPropertyName("koreId")] public string? KoreId { get; set; }
            [JsonPropertyName("isCandidate")] public bool IsCandidate { get; set; }
            [JsonPropertyName("missing")] public string[]? Missing { get; set; }
            [JsonPropertyName("contradictions")] public string[]? Contradictions { get; set; }
            [JsonPropertyName("source")] public string? Source { get; set; }
        }
    }
}
