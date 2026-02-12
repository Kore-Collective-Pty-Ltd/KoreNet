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

        public ConsoleAuditTrail(ILogger<ConsoleAuditTrail> logger)
        {
            _logger = logger;
        }

        public Task LogAsync(string action, object data)
        {
            var auditEntry = new
            {
                Timestamp = DateTime.UtcNow,
                Action = action,
                Data = data,
                TraceId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };

            _logger.LogInformation("AUDIT: {Action} - {Data}", action, JsonSerializer.Serialize(data));
            return Task.CompletedTask; // Production: async operation completed
        }

        public Task LogSecurityEventAsync(string eventType, string userId, object details)
        {
            _logger.LogWarning("SECURITY: {EventType} User={UserId} Details={Details}", 
                eventType, userId, JsonSerializer.Serialize(details));
            return Task.CompletedTask; // Production: async operation completed
        }

        public Task LogVaultOperationAsync(string vaultId, string operation, object details)
        {
            _logger.LogInformation("VAULT: {VaultId} Operation={Operation} Details={Details}", 
                vaultId, operation, JsonSerializer.Serialize(details));
            return Task.CompletedTask; // Production: async operation completed
        }

        public Task LogComplianceEventAsync(string complianceType, object data)
        {
            _logger.LogInformation("COMPLIANCE: {ComplianceType} Data={Data}", 
                complianceType, JsonSerializer.Serialize(data));
            return Task.CompletedTask; // Production: async operation completed
        }
    }
}
