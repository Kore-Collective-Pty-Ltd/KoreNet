using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace RegulatorPacks.Core;

public sealed class RegulatorPackBuilder
{
    private readonly ILogger<RegulatorPackBuilder> _logger;
    public RegulatorPackBuilder(ILogger<RegulatorPackBuilder> logger) => _logger = logger;

    public RegulatorPack Build(string corridorId, string uetr)
    {
        return new RegulatorPack
        {
            PackId = Guid.NewGuid().ToString("N"),
            CorridorId = corridorId,
            Uetr = uetr,
            GeneratedAt = DateTimeOffset.UtcNow,
            Sections = new[]
            {
                new PackSection { Name = "UetrTimeline", Status = "Pending" },
                new PackSection { Name = "UVHistory", Status = "Pending" },
                new PackSection { Name = "ParitySnapshots", Status = "Pending" },
                new PackSection { Name = "SanctionsAMLFlags", Status = "Pending" },
                new PackSection { Name = "AuditProofs", Status = "Pending" },
                new PackSection { Name = "MerkleProofs", Status = "Pending" }
            }
        };
    }
}

public sealed record RegulatorPack
{
    public required string PackId { get; init; }
    public required string CorridorId { get; init; }
    public required string Uetr { get; init; }
    public DateTimeOffset GeneratedAt { get; init; }
    public required IReadOnlyList<PackSection> Sections { get; init; }
}

public sealed record PackSection
{
    public required string Name { get; init; }
    public required string Status { get; init; }
}
