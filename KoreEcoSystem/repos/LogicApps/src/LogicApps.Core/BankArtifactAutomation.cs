using KoreNet.Common.Core.Extensions;
using Microsoft.Extensions.Logging;

namespace LogicApps.Core;

public sealed class BankArtifactAutomation
{
    private readonly ILogger<BankArtifactAutomation> _logger;
    public BankArtifactAutomation(ILogger<BankArtifactAutomation> logger) => _logger = logger;

    public BankArtifactRequest CreateRequest(string institutionId, string requestType, string[] requiredDocs)
    {
        return new BankArtifactRequest
        {
            RequestId = Guid.NewGuid().ToString("N"),
            InstitutionId = institutionId,
            RequestType = requestType,
            RequiredDocuments = requiredDocs,
            Status = "Created",
            CreatedAt = DateTimeOffset.UtcNow,
            SlaDeadline = DateTimeOffset.UtcNow.AddBusinessDays(5)
        };
    }
}

public sealed record BankArtifactRequest
{
    public required string RequestId { get; init; }
    public required string InstitutionId { get; init; }
    public required string RequestType { get; init; }
    public required IReadOnlyList<string> RequiredDocuments { get; init; }
    public required string Status { get; init; }
    public required DateTimeOffset CreatedAt { get; init; }
    public required DateTimeOffset SlaDeadline { get; init; }
}
