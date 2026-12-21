using System.Security.Cryptography;
using System.Text;
using System.Xml;
using System.Xml.Linq;
using Azure;
using Azure.Storage.Blobs;
using Azure.Storage.Blobs.Models;
using KoreNet.API.Models;

namespace KoreNet.API.Services.StandardBank;

public interface IStandardBankAckEvidenceIntake
{
    Task<BankAckIntakeResult> RecordAsync(StandardBankIso20022InboundAckRequest ack, string family, CancellationToken ct);
}

public sealed record BankAckIntakeResult(string Hash, string EvidenceRef);

/// <summary>Retains authenticated ISO status XML before any ledger or PCF projection.</summary>
public sealed class StandardBankAckEvidenceIntake : IStandardBankAckEvidenceIntake
{
    private const string Container = "standard-bank-ack-evidence";
    private readonly IConfiguration _config;

    public StandardBankAckEvidenceIntake(IConfiguration config) => _config = config;

    public async Task<BankAckIntakeResult> RecordAsync(
        StandardBankIso20022InboundAckRequest ack, string family, CancellationToken ct)
    {
        if (!Guid.TryParse(ack.Uetr, out var uetr) || string.IsNullOrWhiteSpace(ack.Iso20022Xml))
            throw new ArgumentException("A UUID UETR and original XML are required");
        if (Encoding.UTF8.GetByteCount(ack.Iso20022Xml) > 1024 * 1024)
            throw new ArgumentException("ACK XML exceeds the evidence size limit");
        ValidateXml(ack, family, uetr);

        var connection = _config["StandardBankAckEvidence:ConnectionString"];
        if (string.IsNullOrWhiteSpace(connection) || connection.StartsWith("${") || connection.StartsWith("#{"))
            throw new InvalidOperationException("Restricted Standard Bank ACK evidence storage is not configured");

        var bytes = Encoding.UTF8.GetBytes(ack.Iso20022Xml);
        var hash = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        var uetrHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(uetr.ToString("D")))).ToLowerInvariant();
        var name = $"{uetrHash}/{family}/{hash}.xml";
        var container = new BlobServiceClient(connection).GetBlobContainerClient(Container);
        await container.CreateIfNotExistsAsync(PublicAccessType.None, cancellationToken: ct);
        var properties = await container.GetPropertiesAsync(cancellationToken: ct);
        if (properties.Value.PublicAccess != PublicAccessType.None)
            throw new InvalidOperationException("ACK evidence container permits public access");
        var blob = container.GetBlobClient(name);
        try
        {
            using var stream = new MemoryStream(bytes, writable: false);
            await blob.UploadAsync(stream, new BlobUploadOptions
            {
                HttpHeaders = new BlobHttpHeaders { ContentType = "application/xml" },
                Conditions = new BlobRequestConditions { IfNoneMatch = ETag.All }
            }, ct);
        }
        catch (RequestFailedException ex) when (ex.Status is 409 or 412)
        {
            // A replay uses the same content-addressed key; never overwrite the first artifact.
            if (!await blob.ExistsAsync(ct)) throw;
        }
        return new BankAckIntakeResult(hash, $"{Container}/{name}");
    }

    internal static void ValidateXml(StandardBankIso20022InboundAckRequest ack, string family, Guid uetr)
    {
        using var reader = XmlReader.Create(new StringReader(ack.Iso20022Xml!), new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1024 * 1024
        });
        var doc = XDocument.Load(reader);
        var expected = family switch
        {
            "pain.002" => "CstmrPmtStsRpt",
            "pacs.002" => "FIToFIPmtStsRpt",
            _ => throw new ArgumentException("Unsupported ACK family")
        };
        if (doc.Root?.Name.LocalName != "Document" ||
            doc.Root.Elements().FirstOrDefault()?.Name.LocalName != expected)
            throw new ArgumentException("XML is not the declared ISO 20022 status message");

        var references = doc.Descendants().Where(x => x.Name.LocalName is "OrgnlUETR" or "UETR")
            .Select(x => x.Value).ToArray();
        if (references.Length == 0 || references.Any(x => !Guid.TryParse(x, out var parsed) || parsed != uetr))
            throw new ArgumentException("ACK XML UETR does not match the requested payment");

        // GrpSts is optional in pacs.002, so validate against the union of status
        // elements actually present: every asserted JSON status must appear in the
        // original XML, and the XML must carry at least one status at all.
        var xmlStatuses = doc.Descendants().Where(x => x.Name.LocalName is "GrpSts" or "TxSts")
            .Select(x => x.Value.Trim()).ToArray();
        if (xmlStatuses.Length == 0)
            throw new ArgumentException("ACK XML carries no status element");
        foreach (var field in new[] { ack.GroupStatus, ack.TransactionStatus })
        {
            if (string.IsNullOrWhiteSpace(field)) continue;
            if (!xmlStatuses.Any(x => string.Equals(x, field.Trim(), StringComparison.OrdinalIgnoreCase)))
                throw new ArgumentException("ACK status does not match the original XML");
        }
    }
}
