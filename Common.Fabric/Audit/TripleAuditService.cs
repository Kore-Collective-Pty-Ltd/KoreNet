using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Audit
{
    public class TripleAuditService : ITripleAuditService
    {
        private readonly ILogger<TripleAuditService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;

        public TripleAuditService(
            ILogger<TripleAuditService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
        }

        public async Task LogToAllChannelsAsync(
            string action,
            string transactionId,
            object data,
            string lickSignature,
            long lickTimestamp,
            CancellationToken ct = default)
        {
            var korePulseTask = LogKorePulseAsync(action, transactionId, data, lickSignature, lickTimestamp, ct);
            var krptTask = LogKrptAsync(action, transactionId, data, lickSignature, lickTimestamp, ct);
            var universalSettlementTask = LogUniversalSettlementAsync(action, transactionId, data, lickSignature, lickTimestamp, ct);

            await Task.WhenAll(korePulseTask, krptTask, universalSettlementTask);
        }

        public async Task LogKorePulseAsync(
            string action,
            string transactionId,
            object data,
            string lickSignature,
            long lickTimestamp,
            CancellationToken ct = default)
        {
            var entry = new
            {
                Channel = "KorePulse",
                Action = action,
                TransactionId = transactionId,
                Data = data,
                LickSignature = lickSignature,
                LickTimestamp = lickTimestamp,
                Timestamp = DateTime.UtcNow,
                Immutable = true
            };

            await _messageBus.PublishAsync("korenet.audit.korepulse", entry);

            _logger.LogInformation(
                "TRIPLE_AUDIT [KorePulse] Action={Action} TxnId={TransactionId} LickTs={LickTimestamp}",
                action, transactionId, lickTimestamp);
        }

        public async Task LogKrptAsync(
            string action,
            string transactionId,
            object data,
            string lickSignature,
            long lickTimestamp,
            CancellationToken ct = default)
        {
            var entry = new
            {
                Channel = "KRPT",
                Action = action,
                TransactionId = transactionId,
                Data = data,
                LickSignature = lickSignature,
                LickTimestamp = lickTimestamp,
                Timestamp = DateTime.UtcNow,
                Immutable = true
            };

            await _messageBus.PublishAsync("korenet.audit.krpt", entry);

            _logger.LogInformation(
                "TRIPLE_AUDIT [KRPT] Action={Action} TxnId={TransactionId} LickTs={LickTimestamp}",
                action, transactionId, lickTimestamp);
        }

        public async Task LogUniversalSettlementAsync(
            string action,
            string transactionId,
            object data,
            string lickSignature,
            long lickTimestamp,
            CancellationToken ct = default)
        {
            var entry = new
            {
                Channel = "UniversalSettlement",
                Action = action,
                TransactionId = transactionId,
                Data = data,
                LickSignature = lickSignature,
                LickTimestamp = lickTimestamp,
                Timestamp = DateTime.UtcNow,
                Immutable = true
            };

            await _auditTrail.LogAsync($"UNIVERSAL_SETTLEMENT_AUDIT: {action}", entry);
            await _messageBus.PublishAsync("korenet.audit.universal-settlement", entry);

            _logger.LogInformation(
                "TRIPLE_AUDIT [UniversalSettlement] Action={Action} TxnId={TransactionId} LickTs={LickTimestamp}",
                action, transactionId, lickTimestamp);
        }
    }
}
