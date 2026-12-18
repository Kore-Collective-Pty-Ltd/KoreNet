using Microsoft.Extensions.Logging;

namespace RegulatorPacks.Core.Services;

/// <summary>Manages regulator pack section completion and verification.</summary>
public sealed class PackCompletionService
{
    private readonly ILogger<PackCompletionService> _logger;
    public PackCompletionService(ILogger<PackCompletionService> logger) => _logger = logger;

    public RegulatorPack CompleteSection(RegulatorPack pack, string sectionName, string evidence)
    {
        var updatedSections = pack.Sections.Select(s =>
            s.Name == sectionName ? s with { Status = "Completed" } : s
        ).ToList();

        var allComplete = updatedSections.All(s => s.Status == "Completed");
        _logger.LogInformation("Pack {PackId} section {Section} completed. AllDone={AllComplete}", pack.PackId, sectionName, allComplete);

        return pack with { Sections = updatedSections };
    }

    public PackVerificationResult Verify(RegulatorPack pack)
    {
        var incomplete = pack.Sections.Where(s => s.Status != "Completed").ToList();
        return new PackVerificationResult
        {
            PackId = pack.PackId,
            IsComplete = incomplete.Count == 0,
            CompletedSections = pack.Sections.Count(s => s.Status == "Completed"),
            TotalSections = pack.Sections.Count,
            IncompleteSections = incomplete.Select(s => s.Name).ToList()
        };
    }
}

public sealed record PackVerificationResult
{
    public required string PackId { get; init; }
    public bool IsComplete { get; init; }
    public int CompletedSections { get; init; }
    public int TotalSections { get; init; }
    public required IReadOnlyList<string> IncompleteSections { get; init; }
}
