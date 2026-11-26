using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.TransactionGate.Holds;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Services.Holds
{
    /// <summary>
    /// Resumes a cleared transfer by publishing a <c>transfer.hold.cleared</c>
    /// command event on the transfer events topic. The orchestration layer consumes
    /// the event and continues the transfer pipeline from the held stage.
    ///
    /// Event law fields are always populated (correlationId, causationId,
    /// timestampUtc, eventType). Idempotency: the message carries the stable
    /// holdId/transferId pair so consumers can dedupe repeats — the hold manager
    /// invokes this at most once per hold clearance (NO_DUPLICATE_TRANSFER_ON_RESUME).
    /// </summary>
    public sealed class ServiceBusTransferResumeHandler : ITransferResumeHandler
    {
        /// <summary>Service Bus topic carrying transfer lifecycle events.</summary>
        public const string TransferEventsTopic = "korenet-transfer-events";

        /// <summary>Event type emitted when a held transfer is cleared to resume.</summary>
        public const string TransferHoldClearedEventType = "transfer.hold.cleared";

        private readonly IServiceScopeFactory _scopeFactory;
        private readonly TransferHoldManagementOptions _options;
        private readonly ILogger<ServiceBusTransferResumeHandler> _logger;

        public ServiceBusTransferResumeHandler(
            IServiceScopeFactory scopeFactory,
            IOptions<TransferHoldManagementOptions> options,
            ILogger<ServiceBusTransferResumeHandler> logger)
        {
            _scopeFactory = scopeFactory;
            _options = options.Value;
            _logger = logger;
        }

        public async Task ResumeAsync(TransferHold hold, TransferFacts facts, CancellationToken cancellationToken = default)
        {
            using var scope = _scopeFactory.CreateScope();
            var publisher = scope.ServiceProvider.GetRequiredService<IEventPublishingService>();

            var envelope = new
            {
                eventType = TransferHoldClearedEventType,
                correlationId = facts.CorrelationId,
                causationId = hold.HoldId,
                timestampUtc = DateTimeOffset.UtcNow,
                policyId = _options.PolicyId,
                transfer = new
                {
                    transferId = hold.TransferId,
                    holdId = hold.HoldId,
                    holdType = hold.HoldType.ToString(),
                    destinationAccountId = facts.CurrentDestinationAccountId,
                    releaseApprovalId = facts.ProtectedHoldReleaseApprovalId
                }
            };

            var result = await publisher.PublishAsync(TransferEventsTopic, TransferHoldClearedEventType, envelope);
            if (!result.Success)
            {
                // The hold manager treats this as a failure: the hold is kept and the
                // error is routed — a resume signal must never be lost silently.
                throw new InvalidOperationException(
                    $"Failed to publish resume event for transfer {hold.TransferId}: {result.ErrorMessage}");
            }

            _logger.LogInformation(
                "Resume event published for transfer {TransferId} (hold {HoldId})",
                hold.TransferId, hold.HoldId);
        }
    }
}
