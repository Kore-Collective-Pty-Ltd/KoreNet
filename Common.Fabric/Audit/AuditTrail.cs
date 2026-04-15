using System;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;

namespace Common.Fabric.Audit
{
    public class AuditTrail : IAuditTrail
    {
        private readonly ILogger<AuditTrail> _logger;
        private readonly IEncryptionService _encryption;

        public AuditTrail(ILogger<AuditTrail> logger, IEncryptionService encryption)
        {
            _logger = logger;
            _encryption = encryption;
        }

        public Task LogAsync(AuditEntry entry)
        {
            return LogAsync(entry.Action, new
            {
                entry.Entity,
                entry.EntityId,
                entry.Details,
                entry.Timestamp
            });
        }

        public async Task LogAsync(string action, object data)
        {
            var auditEntry = new
            {
                Timestamp = DateTime.UtcNow,
                Action = action,
                Data = data,
                TraceId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };

            var serialized = JsonSerializer.Serialize(auditEntry);
            var encrypted = await _encryption.EncryptAsync(serialized);

            _logger.LogInformation("AUDIT: {EncryptedData}", encrypted);
        }

        public async Task LogSecurityEventAsync(string eventType, string userId, object details)
        {
            var securityEvent = new
            {
                EventType = eventType,
                UserId = userId,
                Details = details,
                Timestamp = DateTime.UtcNow,
                Severity = "HIGH"
            };

            await LogAsync("SECURITY_EVENT", securityEvent);
        }

        public async Task LogVaultOperationAsync(string vaultId, string operation, object details)
        {
            var vaultEvent = new
            {
                VaultId = vaultId,
                Operation = operation,
                Details = details,
                Timestamp = DateTime.UtcNow,
                ComplianceRequired = true
            };

            await LogAsync("VAULT_OPERATION", vaultEvent);
        }

        public async Task LogComplianceEventAsync(string complianceType, object data)
        {
            var complianceEvent = new
            {
                ComplianceType = complianceType,
                Data = data,
                Timestamp = DateTime.UtcNow,
                Immutable = true
            };

            await LogAsync("COMPLIANCE", complianceEvent);
        }
    }
}
