using System.Text.Json;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Messaging;
using KoreNet.API.Services.Wise;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Applies one durably-stored, signature-verified Wise webhook receipt. Runs
    /// off the request thread (see <see cref="WiseWebhookProcessingWorker"/>) and
    /// only ever publishes a normalized observation: it never moves funds, posts
    /// to the ledger, or marks anything FINAL/SPENDABLE.
    /// </summary>
    public class WiseWebhookService : IWiseWebhookService
    {
        private static readonly HashSet<string> SupportedEvents = new(StringComparer.OrdinalIgnoreCase)
        {
            "transfers#state-change", "balances#credit", "balances#debit",
        };

        private readonly IConfiguration _configuration;
        private readonly ILogger<WiseWebhookService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly IWiseWebhookReceiptStore _store;
        private readonly IWiseTransferCorrelationResolver _correlation;

        public WiseWebhookService(
            IConfiguration configuration,
            ILogger<WiseWebhookService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            IWiseWebhookReceiptStore store,
            IWiseTransferCorrelationResolver correlation)
        {
            _configuration = configuration;
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _store = store;
            _correlation = correlation;
        }

        public async Task<WiseWebhookOutcome> ProcessReceiptAsync(WiseWebhookReceipt receipt, CancellationToken ct = default)
        {
            var outcome = await DecideAsync(receipt, ct);

            if (outcome.Status == WiseWebhookReceiptStatus.Applied)
            {
                using var doc = JsonDocument.Parse(receipt.RawBody);
                var (amount, currency) = WiseWebhookEventParser.Money(doc.RootElement);
                var envelope = new WiseWebhookEnvelope(
                    EventId: receipt.DeliveryId ?? receipt.PayloadSha256,
                    EventType: receipt.EventType!,
                    Provider: "WISE",
                    ProfileId: receipt.ProfileId,
                    ResourceId: receipt.ResourceId,
                    CorrelationId: outcome.CorrelationId ?? $"wise_webhook_receipt:{receipt.Id}",
                    OccurredAt: receipt.OccurredAt,
                    ReceivedAt: receipt.ReceivedAt,
                    SignatureVerified: receipt.SignatureVerified,
                    PayloadSha256: receipt.PayloadSha256,
                    Amount: amount,
                    Currency: currency,
                    ProviderStatus: receipt.ProviderStatus,
                    TargetState: outcome.TargetState,
                    EvidenceRef: $"wise_webhook_receipt:{receipt.Id}");

                // Throws on failure so the worker releases the receipt for retry.
                await _messageBus.PublishAsync(TopicFor(receipt.EventType!), envelope, $"wise:{envelope.EventId}");
            }

            else
            {
                await _messageBus.PublishAsync(ExceptionTopic, new
                {
                    receiptId = receipt.Id,
                    provider = "WISE",
                    receipt.DeliveryId,
                    receipt.EventType,
                    receipt.PayloadSha256,
                    outcome.Status,
                    outcome.Reason,
                    correlationId = outcome.CorrelationId ?? $"wise_webhook_receipt:{receipt.Id}",
                    evidenceRef = $"wise_webhook_receipt:{receipt.Id}",
                    timestamp = DateTime.UtcNow,
                }, $"wise-exception:{receipt.Id:N}");
            }

            await _store.CompleteAsync(receipt.Id, outcome.Status, outcome.Reason, outcome.CorrelationId, outcome.TargetState, ct);
            await _auditTrail.LogAsync("WiseWebhookProcessed", new
            {
                receiptId = receipt.Id,
                receipt.EventType,
                receipt.PayloadSha256,
                outcome.Status,
                outcome.Reason,
                outcome.TargetState,
                outcome.CorrelationId,
                timestamp = DateTime.UtcNow,
            });

            return outcome;
        }

        private async Task<WiseWebhookOutcome> DecideAsync(WiseWebhookReceipt r, CancellationToken ct)
        {
            if (!r.SignatureVerified)
                return Quarantine("SIGNATURE_NOT_VERIFIED");
            if (!string.IsNullOrWhiteSpace(r.IngressReason))
                return Quarantine(r.IngressReason);
            if (string.IsNullOrWhiteSpace(r.EventType) || !SupportedEvents.Contains(r.EventType))
                return Quarantine("UNSUPPORTED_EVENT_TYPE");

            var expectedProfile = _configuration["WiseBusiness:ProfileId"];
            if (string.IsNullOrWhiteSpace(expectedProfile))
                return Quarantine("PROFILE_NOT_CONFIGURED");
            if (!string.Equals(r.ProfileId, expectedProfile.Trim(), StringComparison.Ordinal))
                return Quarantine("UNKNOWN_PROFILE");
            if (string.IsNullOrWhiteSpace(r.ResourceId) || string.IsNullOrWhiteSpace(r.ResourceType))
                return Quarantine("MISSING_RESOURCE");

            if (r.OccurredAt is { } occurred)
            {
                var latest = await _store.LatestAppliedOccurredAtAsync(r.ResourceType, r.ResourceId, ct);
                if (latest is { } l && occurred < l)
                    return new WiseWebhookOutcome(WiseWebhookReceiptStatus.HeldOutOfOrder, $"OLDER_THAN_APPLIED:{l:O}");
            }

            if (!r.EventType.Equals("transfers#state-change", StringComparison.OrdinalIgnoreCase))
                return new WiseWebhookOutcome(WiseWebhookReceiptStatus.Applied, "BALANCE_OBSERVATION");

            var correlationId = await _correlation.ResolveAsync(r.ResourceId, ct);
            if (correlationId is null)
                return Quarantine("UNKNOWN_TRANSFER");

            var target = WiseTransferStateMap.ToTargetState(r.ProviderStatus);
            if (target is null)
                return new WiseWebhookOutcome(WiseWebhookReceiptStatus.HeldForProviderQuery,
                    $"UNMAPPED_PROVIDER_STATUS:{r.ProviderStatus}", correlationId);

            return new WiseWebhookOutcome(WiseWebhookReceiptStatus.Applied, null, correlationId, target);
        }

        private WiseWebhookOutcome Quarantine(string reason)
        {
            _logger.LogWarning("Wise webhook receipt quarantined: {Reason}", reason);
            return new WiseWebhookOutcome(WiseWebhookReceiptStatus.Quarantined, reason);
        }

        public const string ExceptionTopic = "wise.webhook.exception";

        private static string TopicFor(string eventType) => eventType.ToLowerInvariant() switch
        {
            "transfers#state-change" => "wise.transfer.state_change",
            "balances#credit" => "wise.balance.credit",
            _ => "wise.balance.debit",
        };
    }

    public sealed record WiseWebhookOutcome(
        string Status,
        string? Reason,
        string? CorrelationId = null,
        string? TargetState = null);
}
