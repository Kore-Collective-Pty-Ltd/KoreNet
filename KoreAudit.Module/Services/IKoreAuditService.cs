namespace KoreAudit.Module.Services;

public interface IKoreAuditService
{
    Task<AuditResult> AuditTokenAsync(string token, string complianceProfile, Dictionary<string, string>? meta);
}

public record AuditResult(string AuditId, string Status, string Signature);
