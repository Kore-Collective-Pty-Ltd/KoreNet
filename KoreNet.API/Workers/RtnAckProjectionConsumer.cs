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

namespace KoreNet.API.Workers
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
            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await _bus.SubscribeAsync<RtnAckEvent>("rtn.ack.observed",
                        evt => OnAckAsync(evt, isRejection: false));
                    await _bus.SubscribeAsync<RtnAckEvent>("rtn.ack.rejected",
                        evt => OnAckAsync(evt, isRejection: true));
                    await _bus.SubscribeAsync<QgmTruthVerdictEvent>("qgm.banktruth.candidate",
                        evt => OnTruthVerdictAsync(evt, isCandidate: true));
                    await _bus.SubscribeAsync<QgmTruthVerdictEvent>("qgm.banktruth.contradicted",
                        evt => OnTruthVerdictAsync(evt, isCandidate: false));

                    _logger.LogInformation("RTN/QGM finality projection consumer subscribed");
                    await Task.Delay(Timeout.Infinite, stoppingToken);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    return;
                }
                catch (Exception ex)
                {
                    // Offline/degraded bus — retry rather than die silently.
                    _logger.LogError(ex, "RTN/QGM projection consumer subscription failed; retrying in 60s");
                    try { await Task.Delay(TimeSpan.FromSeconds(60), stoppingToken); }
                    catch (OperationCanceledException) { return; }
                }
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
