using Microsoft.Extensions.Logging;

namespace LogicApps.Core.Services;

/// <summary>Ingests bank artifact responses and updates request status.</summary>
public sealed class ResponseIngestionService
{
    private readonly ILogger<ResponseIngestionService> _logger;
    public ResponseIngestionService(ILogger<ResponseIngestionService> logger) => _logger = logger;

    public IngestionResult Ingest(string requestId, string documentType, byte[] documentContent, string submittedBy)
    {
        if (documentContent.Length == 0)
            throw new ArgumentException("Document content must not be empty.", nameof(documentContent));

        var hash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(documentContent)).ToLowerInvariant();
        _logger.LogInformation("Ingested document for request {RequestId}: type={DocumentType}, size={Size}, hash={Hash}",
            requestId, documentType, documentContent.Length, hash);

        return new IngestionResult
        {
            RequestId = requestId,
            DocumentType = documentType,
            DocumentHash = hash,
            DocumentSize = documentContent.Length,
            SubmittedBy = submittedBy,
            Status = "Ingested",
            IngestedAt = DateTimeOffset.UtcNow
        };
    }
}

public sealed record IngestionResult
{
    public required string RequestId { get; init; }
    public required string DocumentType { get; init; }
    public required string DocumentHash { get; init; }
    public int DocumentSize { get; init; }
    public required string SubmittedBy { get; init; }
    public required string Status { get; init; }
    public DateTimeOffset IngestedAt { get; init; }
}
