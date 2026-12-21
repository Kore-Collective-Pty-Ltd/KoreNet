using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

/// <summary>
/// Audit service interface for logging and tracking all system events.
/// </summary>
public interface IAuditService
{
    Task LogEventAsync(AuditRecord record);
    Task<List<AuditRecord>> GetAuditTrailAsync(Guid entryId);
    Task<List<AuditRecord>> QueryAuditRecordsAsync(AuditQueryRequest request);
}

/// <summary>
/// Signing service interface for LICK signature operations.
/// </summary>
public interface ISigningService
{
    Task<string> SignAsync(string data);
    Task<bool> VerifyAsync(string data, string signature);
    Task<string> SignWithKeyAsync(string data, string keyId);
    Task<bool> VerifyWithKeyAsync(string data, string signature, string keyId);
}

/// <summary>
/// Audit query request.
/// </summary>
public class AuditQueryRequest
{
    public Guid? EntryId { get; set; }
    public string? KoreId { get; set; }
    public string? ActorId { get; set; }
    public List<AuditEventType>? EventTypes { get; set; }
    public DateTime? FromTimestamp { get; set; }
    public DateTime? ToTimestamp { get; set; }
    public int Limit { get; set; } = 100;
    public int Offset { get; set; } = 0;
}
