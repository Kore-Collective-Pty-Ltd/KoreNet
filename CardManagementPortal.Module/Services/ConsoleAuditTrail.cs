using System;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;

namespace CardManagementPortal.Module.Services
{
    public class ConsoleAuditTrail : IAuditTrail
    {
        private readonly ILogger<ConsoleAuditTrail> _logger;
        private readonly IMessageBus _messageBus;

        public ConsoleAuditTrail(ILogger<ConsoleAuditTrail> logger, IMessageBus messageBus)
        {
            _logger = logger;
            _messageBus = messageBus;
        }

        public async Task LogAsync(string action, object data)
        {
            await PublishAsync("korenet-audit-events", "AUDIT", action, data);
        }

        public async Task LogAsync(AuditEntry entry)
        {
            if (entry == null)
            {
                throw new ArgumentNullException(nameof(entry));
            }
            await PublishAsync("korenet-audit-events", "AUDIT", entry.Action, entry);
        }

        public Task LogSecurityEventAsync(string eventType, string userId, object details)
        {
            return PublishAsync("sentinel-events", "SECURITY", eventType, new { userId, details });
        }

        public Task LogVaultOperationAsync(string vaultId, string operation, object details)
        {
            return PublishAsync("korenet-vault-events", "VAULT", operation, new { vaultId, details });
        }

        public Task LogComplianceEventAsync(string complianceType, object data)
        {
            return PublishAsync("korenet-compliance-events", "COMPLIANCE", complianceType, data);
        }

        private async Task PublishAsync(string topic, string category, string action, object data)
        {
            if (string.IsNullOrWhiteSpace(action)) throw new ArgumentException("Action is required.", nameof(action));
            ArgumentNullException.ThrowIfNull(data);

            var envelope = new
            {
                correlationId = Guid.NewGuid().ToString(),
                causationId = (string?)null,
                koreId = $"audit-{Guid.NewGuid():N}",
                predecessorKoreId = "card-management-portal",
                timestampUtc = DateTimeOffset.UtcNow,
                eventType = $"korenet.cardportal.{category.ToLowerInvariant()}.{action.ToLowerInvariant()}",
                source = "CardManagementPortal.Module",
                category,
                action,
                data
            };

            _logger.LogInformation(
                "Audit event publishing. CorrelationId={CorrelationId} Topic={Topic} Category={Category} Action={Action}",
                envelope.correlationId,
                topic,
                category,
                action);
            await _messageBus.PublishAsync(topic, envelope);
        }
    }
}
