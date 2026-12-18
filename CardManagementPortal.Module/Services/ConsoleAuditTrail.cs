using System;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace CardManagementPortal.Module.Services
{
    public class ConsoleAuditTrail : IAuditTrail
    {
        private readonly ILogger<ConsoleAuditTrail> _logger;

        // Construction must stay dependency-free beyond ILogger: this type is registered
        // as the singleton IAuditTrail, and any dependency on IMessageBus deadlocks the
        // whole module — MessageBus itself depends on IAuditTrail, so the resolution
        // graph cycles (ConsoleAuditTrail -> IMessageBus -> MessageBus -> IAuditTrail)
        // and the first resolution parks every request thread forever. The pairing is
        // unworkable even when lazily resolved, because MessageBus audits every publish
        // through IAuditTrail, which would recurse without bound. Audit durability for
        // this module is the structured container log below, matching this class's name.
        public ConsoleAuditTrail(ILogger<ConsoleAuditTrail> logger)
        {
            _logger = logger;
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
                "Audit event. CorrelationId={CorrelationId} Topic={Topic} Category={Category} Action={Action} Envelope={Envelope}",
                envelope.correlationId,
                topic,
                category,
                action,
                JsonSerializer.Serialize(envelope));
            await Task.CompletedTask;
        }
    }
}
