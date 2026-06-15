using KoreNet.Bankserv.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Bankserv.SA.Core.Entities;

public sealed class BankservFile : BaseEntity
{
    public DateTime ReceivedAt { get; private set; } = DateTime.UtcNow;
    public string Checksum { get; private set; } = string.Empty;
    public BankservFileType FileType { get; private set; }
    public BankservFileStatus ProcessedStatus { get; private set; }
    public string FileName { get; private set; } = string.Empty;
    public long FileSizeBytes { get; private set; }
    public string EvidenceJson { get; private set; } = "{}";

    private BankservFile() { }

    public static BankservFile Create(
        Guid tenantId, string fileName, string checksum,
        BankservFileType fileType, long fileSizeBytes,
        string evidenceJson, string actor = "system")
    {
        var file = new BankservFile
        {
            FileName = fileName,
            Checksum = checksum,
            FileType = fileType,
            FileSizeBytes = fileSizeBytes,
            ProcessedStatus = BankservFileStatus.Received,
            EvidenceJson = evidenceJson
        };
        file.SetTenant(tenantId);
        file.SetAudit(actor);
        return file;
    }

    public void MarkValidated(string actor) { ProcessedStatus = BankservFileStatus.Validated; SetAudit(actor); }
    public void MarkProcessing(string actor) { ProcessedStatus = BankservFileStatus.Processing; SetAudit(actor); }
    public void MarkProcessed(string actor) { ProcessedStatus = BankservFileStatus.Processed; SetAudit(actor); }
    public void MarkFailed(string actor) { ProcessedStatus = BankservFileStatus.Failed; SetAudit(actor); }
    public void MarkDuplicate(string actor) { ProcessedStatus = BankservFileStatus.Duplicate; SetAudit(actor); }
}
