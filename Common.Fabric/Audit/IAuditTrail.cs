using System.Threading.Tasks;

namespace Common.Fabric.Audit
{
    public interface IAuditTrail
    {
        Task LogAsync(string action, object data);
        Task LogAsync(AuditEntry entry);
        Task LogSecurityEventAsync(string eventType, string userId, object details);
        Task LogVaultOperationAsync(string vaultId, string operation, object details);
        Task LogComplianceEventAsync(string complianceType, object data);
    }
}
