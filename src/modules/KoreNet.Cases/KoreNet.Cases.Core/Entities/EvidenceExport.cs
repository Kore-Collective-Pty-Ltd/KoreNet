using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Cases.Core.Entities;

public sealed class EvidenceExport : AppendOnlyEntity
{
    public Guid CaseId { get; private set; }
    public string StorageUri { get; private set; } = string.Empty;
    public string Checksum { get; private set; } = string.Empty;
    public long FileSizeBytes { get; private set; }
    public string ContentType { get; private set; } = "application/zip";

    private EvidenceExport() { }

    public static EvidenceExport Create(
        Guid tenantId, Guid caseId, string storageUri,
        string checksum, long fileSizeBytes, string contentType = "application/zip",
        string actor = "system")
    {
        var export = new EvidenceExport
        {
            CaseId = caseId,
            StorageUri = storageUri,
            Checksum = checksum,
            FileSizeBytes = fileSizeBytes,
            ContentType = contentType
        };
        export.SetTenant(tenantId);
        export.SetCreatedBy(actor);
        return export;
    }
}
